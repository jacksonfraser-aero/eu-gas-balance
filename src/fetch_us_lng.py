import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests

from fetch_eia import TWH_PER_BCF

API = "https://api.eia.gov/v2/natural-gas/move/expc/data/"
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "eia" / "lng_exports_monthly.csv"
OUT = ROOT / "data" / "processed" / "us_lng_exports_monthly.csv"
START = "2010-01"
SERIES = "N9133US2"
UNIT = "MMCF"
MAX_AGE_MONTHS = 6
MAX_BCF_PER_DAY = 30
PAGE = 5000
MMCF_PER_BCF = 1000
COLUMNS = ["month", "exports_mmcf", "exports_bcf", "bcf_per_day", "twh_per_day"]

def params(start=START):
    return {"frequency": "monthly", "data[]": "value", "facets[series][]": SERIES, "start": start,
            "sort[0][column]": "period", "sort[0][direction]": "asc", "offset": 0, "length": PAGE}

def get(params, key):
    for wait in (5, 20, 60, 0):
        retry = True
        try:
            r = requests.get(API, params={**params, "api_key": key}, timeout=120)
            err = f"HTTP {r.status_code}"
            if r.status_code == 200:
                return r.json()
            retry = r.status_code == 429 or r.status_code >= 500
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            err = type(e).__name__
        except requests.exceptions.RequestException as e:
            err = type(e).__name__
            retry = False
        if not retry:
            raise RuntimeError(f"EIA LNG exports: request failed ({err})")
        if wait:
            print(f"  EIA LNG exports: {err}, retrying in {wait}s", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"EIA LNG exports: gave up ({err})")

def fetch(key, start=START):
    j = get(params(start), key)["response"]
    rows, total = j["data"], int(j["total"])
    if not rows or len(rows) != total:
        raise RuntimeError(f"EIA LNG exports: got {len(rows)} rows, API reported {total}")
    return rows

def process(raw):
    found = set(zip(raw["series"], raw["units"]))
    if found != {(SERIES, UNIT)}:
        raise ValueError(f"unexpected series or unit: {sorted(found, key=str)}")
    df = pd.DataFrame({"month": pd.to_datetime(raw["period"], format="%Y-%m"),
                       "exports_mmcf": pd.to_numeric(raw["value"], errors="coerce")})
    df["exports_bcf"] = df["exports_mmcf"] / MMCF_PER_BCF
    df["bcf_per_day"] = df["exports_bcf"] / df["month"].dt.days_in_month
    df["twh_per_day"] = df["bcf_per_day"] * TWH_PER_BCF
    return df.sort_values("month").reset_index(drop=True)[COLUMNS]

def validate(df, start=START, today=None):
    months = df["month"].dt.to_period("M")
    if months.duplicated().any():
        raise ValueError(f"duplicate months: {sorted(set(months[months.duplicated()].astype(str)))}")
    missing = months[df["exports_mmcf"].isna()]
    if len(missing):
        raise ValueError(f"missing values: {list(missing.astype(str))}")
    first, last = months.min(), months.max()
    gaps = pd.period_range(first, last, freq="M").difference(pd.PeriodIndex(months))
    if len(gaps):
        raise ValueError(f"missing months: {list(gaps.astype(str))[:10]}")
    if first != pd.Period(start, "M"):
        raise ValueError(f"wrong first month: {first}, expected {start}")
    if today is not None:
        now = pd.Timestamp(today)
        age = (now.year - last.year) * 12 + now.month - last.month
        if age > MAX_AGE_MONTHS:
            raise ValueError(f"stale: latest month {last} is more than {MAX_AGE_MONTHS} months before {now.date()}")
    bad = df[~df["bcf_per_day"].between(0, MAX_BCF_PER_DAY)]
    if len(bad):
        raise ValueError(f"Bcf/d outside 0 to {MAX_BCF_PER_DAY}: "
                         f"{ {str(m.date()): round(v, 2) for m, v in zip(bad['month'], bad['bcf_per_day'])} }")

def run(key, today):
    raw = pd.DataFrame(fetch(key))
    df = process(raw)
    validate(df, START, today)
    tmp = {}
    for data, path in ((raw, RAW), (df, OUT)):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp[path] = path.with_name(path.name + ".tmp")
        data.to_csv(tmp[path], index=False)
    for path, t in tmp.items():
        os.replace(t, path)
    last = df.iloc[-1]
    print(f"{len(df)} months, {df['month'].iloc[0]:%Y-%m} to {last['month']:%Y-%m}")
    print(f"US LNG exports, {last['month']:%Y-%m}: {last['bcf_per_day']:.2f} Bcf/d ({last['twh_per_day']:.2f} TWh/d)")

def main():
    key = os.environ.get("EIA_KEY")
    if not key:
        sys.exit("Please set the EIA_KEY environment variable.")
    run(key, pd.Timestamp.today().normalize())

if __name__ == "__main__":
    main()
