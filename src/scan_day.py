"""Summarise every large vessel seen in one DMA AIS day file."""
import sys
import zipfile
from pathlib import Path

import pandas as pd

COLS = ["MMSI", "Name", "Ship type", "Length", "Width", "Draught",
        "Destination", "Latitude", "Longitude"]
MIN_LENGTH = 200  # metres; keeps Aframax and above, drops small coasters
OUT_DIR = Path(__file__).resolve().parents[1] / "data" / "interim"


def scan(zip_path):
    z = zipfile.ZipFile(zip_path)
    name = z.namelist()[0]
    parts = []
    for chunk in pd.read_csv(z.open(name), usecols=COLS, chunksize=1_000_000,
                             low_memory=False):
        big = chunk[chunk["Length"] >= MIN_LENGTH]
        if not big.empty:
            parts.append(big)
    rows = pd.concat(parts)

    vessels = (
        rows.groupby("MMSI")
        .agg(
            name=("Name", lambda s: s.dropna().mode().iat[0] if s.notna().any() else None),
            ship_type=("Ship type", lambda s: s.mode().iat[0]),
            length=("Length", "max"),
            width=("Width", "max"),
            draught_max=("Draught", "max"),
            destinations=("Destination", lambda s: " | ".join(sorted(s.dropna().astype(str).unique()))[:80]),
            lon_min=("Longitude", "min"),
            lon_max=("Longitude", "max"),
            pings=("MMSI", "size"),
        )
        .reset_index()
        .sort_values("length", ascending=False)
    )
    return vessels


def main():
    zip_path = Path(sys.argv[1])
    vessels = scan(zip_path)
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out = OUT_DIR / f"vessels_{zip_path.stem.replace('aisdk-', '')}.csv"
    vessels.to_csv(out, index=False)

    pd.set_option("display.width", 200)
    print(vessels["ship_type"].value_counts().to_string())
    print(f"\n{len(vessels)} vessels >= {MIN_LENGTH} m -> {out}\n")
    print(vessels.head(40)[["MMSI", "name", "ship_type", "length", "width",
                            "draught_max", "destinations"]].to_string(index=False))


if __name__ == "__main__":
    main()