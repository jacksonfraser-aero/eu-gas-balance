import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests

API = "https://api.eia.gov/v2/natural-gas/stor/wkly/data/"
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "eia" / "storage_weekly.csv"
OUT = ROOT / "data" / "processed" / "us_storage_weekly.csv"
START = "2010-01-01"
SERIES = {
    "NW2_EPG0_SWO_R48_BCF": "lower48",
    "NW2_EPG0_SWO_R31_BCF": "east",
    "NW2_EPG0_SWO_R32_BCF": "midwest",
    "NW2_EPG0_SWO_R33_BCF": "south_central",
    "NW2_EPG0_SWO_R34_BCF": "mountain",
    "NW2_EPG0_SWO_R35_BCF": "pacific"}
TOTAL = "lower48"
TOL_BCF = 3.0
MAX_AGE_DAYS = 16
PAGE = 5000
HEAT_BTU_PER_CF = 1037
WH_PER_BTU = 0.29307107
TWH_PER_BCF = HEAT_BTU_PER_CF * 1e9 * WH_PER_BTU / 1e12
COLUMNS = ["week_ending", "region", "storage_bcf", "storage_twh", "net_withdrawal_bcf", "net_withdrawal_twh"]

def params(start=START, end=None, offset=0):
    p = {"frequency": "weekly", "data[]": "value", "facets[series][]": list(SERIES), "start": start,
         "sort[0][column]": "period", "sort[0][direction]": "asc",
         "sort[1][column]": "series", "sort[1][direction]": "asc", "offset": offset, "length": PAGE}
    if end:
        p["end"] = end
    return p

def get(params, key):
    off = params["offset"]
    for wait in (5, 20, 60, 0):
        status = None
        try:
            r = requests.get(API, params={**params, "api_key": key}, timeout=120)
            status = r.status_code
            if status != 429 and status < 500:
                r.raise_for_status()
                return r.json()
            err = f"HTTP {status}"
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            err = type(e).__name__
        except requests.exceptions.RequestException:
            raise RuntimeError(f"EIA offset {off}: request failed"
                               + (f" (HTTP {status})" if status else "")) from None
        if wait:
            print(f"  EIA offset {off}: {err}, retrying in {wait}s", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"EIA offset {off}: gave up ({err})")


def fetch(key, start=START):
    rows, offset = [], 0
    while True:
        j = get(params(start, offset=offset), key)["response"]
        total = int(j["total"])
        rows.extend(j["data"])
        offset += PAGE
        if offset >= total:
            break
        time.sleep(0.5)
    if len(rows) != total:
        raise RuntimeError(f"EIA: got {len(rows)} rows, API reported {total}")
    return rows

def tidy(rows):
    df = pd.DataFrame(rows)
    out = pd.DataFrame({"week_ending": pd.to_datetime(df["period"]), "region": df["series"].map(SERIES),
                        "series": df["series"], "storage_bcf": pd.to_numeric(df["value"], errors="coerce")})
    return out.sort_values(["week_ending", "region"]).reset_index(drop=True)

def process(raw):
    df = raw.sort_values(["region", "week_ending"]).copy()
    df["storage_twh"] = df["storage_bcf"] * TWH_PER_BCF
    df["net_withdrawal_bcf"] = df.groupby("region")["storage_bcf"].shift(1) - df["storage_bcf"]
    df["net_withdrawal_twh"] = df["net_withdrawal_bcf"] * TWH_PER_BCF
    return df.sort_values(["week_ending", "region"]).reset_index(drop=True)[COLUMNS]

def first_week(start):
    s = pd.Timestamp(start)
    return s + pd.Timedelta(days=(4 - s.day_of_week) % 7)

def validate(df, start=START, today=None):
    dup = df[df.duplicated(["week_ending", "region"], keep=False)]
    if len(dup):
        raise ValueError(f"duplicate weeks: {sorted(dup['week_ending'].dt.date.unique())}")
    if df["storage_bcf"].isna().any():
        raise ValueError(f"missing values: {sorted(df.loc[df['storage_bcf'].isna(), 'week_ending'].dt.date.unique())}")
    regions = set(SERIES.values())
    bad = df.groupby("week_ending")["region"].agg(set)
    bad = bad[bad != regions]
    if len(bad):
        raise ValueError(f"weeks without all {len(regions)} regions: {list(bad.index.date)}")
    weeks = pd.Series(sorted(df["week_ending"].unique()))
    expected = pd.date_range(weeks.iloc[0], weeks.iloc[-1], freq="7D")
    if len(weeks) != len(expected) or (weeks.values != expected.values).any():
        raise ValueError(f"missing weeks: {list(expected.difference(weeks).date)[:10]}")
    if weeks.iloc[0] != first_week(start):
        raise ValueError(f"starts late: first week {weeks.iloc[0].date()}, expected {first_week(start).date()}")
    if today is not None and (pd.Timestamp(today) - weeks.iloc[-1]).days > MAX_AGE_DAYS:
        raise ValueError(f"stale: latest week {weeks.iloc[-1].date()} is more than {MAX_AGE_DAYS} days "
                         f"before {pd.Timestamp(today).date()}")
    wide = df.pivot(index="week_ending", columns="region", values="storage_bcf")
    gap = wide.drop(columns=TOTAL).sum(axis=1) - wide[TOTAL]
    off = gap[gap.abs() > TOL_BCF]
    if len(off):
        raise ValueError(f"regions differ from {TOTAL} by more than {TOL_BCF} Bcf: "
                         f"{ {d.date(): round(v, 1) for d, v in off.head(10).items()} }")

def main():
    key = os.environ.get("EIA_KEY")
    if not key:
        sys.exit("Please set the EIA_KEY environment variable.")
    raw = tidy(fetch(key))
    df = process(raw)
    validate(df, START, pd.Timestamp.today().normalize())
    tmp = {}
    for data, path in ((raw, RAW), (df, OUT)):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp[path] = path.with_name(path.name + ".tmp")
        data.to_csv(tmp[path], index=False)
    for path, t in tmp.items():
        os.replace(t, path)
    print(f"{df['week_ending'].nunique()} weeks x {df['region'].nunique()} regions, "
          f"{df['week_ending'].min().date()} to {df['week_ending'].max().date()}")
    last = df[(df["region"] == TOTAL)].iloc[-1]
    print(f"\nLower 48, week ending {last['week_ending'].date()}: {last['storage_bcf']:.0f} Bcf "
          f"({last['storage_twh']:.1f} TWh), net withdrawal {last['net_withdrawal_bcf']:.0f} Bcf "
          f"({last['net_withdrawal_twh']:.1f} TWh)")
    print(f"Conversion: {HEAT_BTU_PER_CF} Btu/cf, {TWH_PER_BCF:.6f} TWh per Bcf")

if __name__ == "__main__":
    main()
