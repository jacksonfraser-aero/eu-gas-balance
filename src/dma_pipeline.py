"""Download DMA AIS day files, keep large vessels, downsample, save parquet.

Resumable: days with an existing output file are skipped.
Source: Danish Maritime Authority historical AIS.
"""
import argparse
import re
import shutil
import sys
import time
import zipfile
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
BUCKET = "http://aisdata.ais.dk.s3.eu-central-1.amazonaws.com/"
INDEX = ROOT / "data" / "raw" / "dma_index.csv"
TMP = ROOT / "data" / "tmp"
POS = ROOT / "data" / "interim" / "positions"
VES = ROOT / "data" / "interim" / "vessels"

MIN_LENGTH = 200      # metres
RESAMPLE = "10min"    # one position per vessel per bucket
MIN_FREE_GB = 5
COLS = ["MMSI", "Name", "Ship type", "Length", "Width", "Draught", "Destination",
        "Latitude", "Longitude", "SOG", "COG", "Navigational status"]
TEXT = ["Name", "Ship type", "Destination", "Navigational status"]


def day_index():
    idx = pd.read_csv(INDEX)
    days = idx["key"].str.extract(r"aisdk-(\d{4}-\d{2}-\d{2})\.zip$")[0]
    idx = idx.assign(day=days).dropna(subset=["day"])
    return dict(zip(idx["day"], zip(idx["key"], idx["bytes"])))


def download(url, dest, expected_bytes):
    if dest.exists() and dest.stat().st_size == expected_bytes:
        return
    for attempt in range(3):
        try:
            with requests.get(url, stream=True, timeout=60) as r:
                r.raise_for_status()
                with open(dest, "wb") as f:
                    for block in r.iter_content(1 << 20):
                        f.write(block)
            if dest.stat().st_size == expected_bytes:
                return
            raise IOError(f"size {dest.stat().st_size} != {expected_bytes}")
        except Exception as e:
            print(f"  download attempt {attempt + 1} failed: {e!r}", flush=True)
            time.sleep(15 * (attempt + 1))
    raise RuntimeError(f"giving up on {url}")


def process(day, key, nbytes):
    out_pos = POS / f"{day}.parquet"
    if out_pos.exists():
        return "skip"

    free_gb = shutil.disk_usage(ROOT).free / 1e9
    if free_gb < MIN_FREE_GB:
        sys.exit(f"Stopping: only {free_gb:.1f} GB free")

    zip_path = TMP / Path(key).name
    try:
        download(BUCKET + key, zip_path, nbytes)
        z = zipfile.ZipFile(zip_path)
        name = z.namelist()[0]
        header = pd.read_csv(z.open(name), nrows=0).columns
        tcol = next(c for c in header if "Timestamp" in c)

        parts = []
        for chunk in pd.read_csv(z.open(name), usecols=[tcol] + COLS,
                                 chunksize=1_000_000, low_memory=False):
            big = chunk[chunk["Length"] >= MIN_LENGTH]
            if not big.empty:
                parts.append(big)
        df = pd.concat(parts).rename(columns={tcol: "ts"})
        df["ts"] = pd.to_datetime(df["ts"], format="%d/%m/%Y %H:%M:%S")
        for c in TEXT:
            df[c] = df[c].astype("string")

        vessels = (
            df.groupby("MMSI")
            .agg(name=("Name", lambda s: s.dropna().mode().iat[0] if s.notna().any() else pd.NA),
                 ship_type=("Ship type", lambda s: s.dropna().mode().iat[0] if s.notna().any() else pd.NA),
                 length=("Length", "max"), width=("Width", "max"),
                 draught_max=("Draught", "max"),
                 destinations=("Destination", lambda s: " | ".join(sorted(s.dropna().unique()))[:120]),
                 pings=("MMSI", "size"))
            .reset_index()
            .assign(day=day)
        )

        df["bucket"] = df["ts"].dt.floor(RESAMPLE)
        df = (df.sort_values("ts")
                .drop_duplicates(["MMSI", "bucket"], keep="last")
                .drop(columns="bucket"))

        vessels.to_csv(VES / f"{day}.csv", index=False)
        df.to_parquet(out_pos, index=False)  # written last, so it marks the day as done
        return f"{len(vessels)} vessels, {len(df)} rows"
    finally:
        zip_path.unlink(missing_ok=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--start", required=True)
    p.add_argument("--end", required=True)
    args = p.parse_args()

    for d in (TMP, POS, VES):
        d.mkdir(parents=True, exist_ok=True)

    index = day_index()
    days = [d for d in pd.date_range(args.start, args.end).strftime("%Y-%m-%d") if d in index]
    print(f"{len(days)} days available in range", flush=True)

    t0 = time.time()
    for i, day in enumerate(days, 1):
        key, nbytes = index[day]
        try:
            result = process(day, key, nbytes)
        except Exception as e:
            result = f"FAILED: {e!r}"
        elapsed = (time.time() - t0) / 60
        print(f"[{i}/{len(days)}] {day}: {result}  ({elapsed:.0f} min elapsed)", flush=True)


if __name__ == "__main__":
    main()