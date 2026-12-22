import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests

API = "https://alsi.gie.eu/api"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "alsi"
COUNTRIES = ["BE", "DE", "ES", "FI", "FR", "GR", "HR", "IT", "LT", "NL", "PL", "PT"]
START = "2017-01-01"


def get(params, key):
    for wait in (5, 20, 60, 0):
        try:
            r = requests.get(API, params=params, headers={"x-key": key}, timeout=120)
            if r.status_code != 429 and r.status_code < 500:
                r.raise_for_status()
                return r.json()
            err = f"HTTP {r.status_code}"
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            err = type(e).__name__
        if wait:
            print(f"  {params['country']} {params['from']} page {params['page']}: {err}, "
                  f"retrying in {wait}s", flush=True)
            time.sleep(wait)
    raise RuntimeError(f"{params['country']} {params['from']}: gave up ({err})")


def fetch_range(country, a, b, key):
    rows, page = [], 1
    while True:
        j = get({"country": country, "from": a, "to": b, "page": page, "size": 300}, key)
        rows.extend(j["data"])
        if page >= int(j.get("last_page", 1)):
            return rows
        page += 1
        time.sleep(0.5)


def fetch(country, start, end, key):
    rows = []
    start, end = pd.Timestamp(start), pd.Timestamp(end)
    for year in range(start.year, end.year + 1):
        a = max(start, pd.Timestamp(year, 1, 1))
        b = min(end, pd.Timestamp(year, 12, 31))
        expected = (b - a).days + 1
        for attempt in range(4):
            chunk = fetch_range(country, a.strftime("%Y-%m-%d"), b.strftime("%Y-%m-%d"), key)
            got = len({r.get("gasDayStart") for r in chunk})
            if got >= expected - 3:
                break
            print(f"  {country} {year}: {got} of {expected} days, retrying", flush=True)
            time.sleep(10 * (attempt + 1))
        else:
            raise RuntimeError(f"{country} {year}: only {got} of {expected} days after retries")
        rows.extend(chunk)
    return rows

def tidy(rows):
    df = pd.json_normalize(rows)
    out = pd.DataFrame({
        "day": pd.to_datetime(df["gasDayStart"]),
        "inv_lng_km3": pd.to_numeric(df["inventory.lng"], errors="coerce"),
        "inv_gwh": pd.to_numeric(df["inventory.gwh"], errors="coerce"),
        "sendout_gwh": pd.to_numeric(df["sendOut"], errors="coerce"),
        "dtmi_gwh": pd.to_numeric(df["dtmi.gwh"], errors="coerce"),
        "dtrs_gwh": pd.to_numeric(df["dtrs"], errors="coerce"),
    })
    return out.sort_values("day").drop_duplicates("day")


def main():
    key = os.environ.get("AGSI_KEY")
    if not key:
        sys.exit("Set AGSI_KEY first")
    OUT.mkdir(parents=True, exist_ok=True)
    end = pd.Timestamp.today().strftime("%Y-%m-%d")
    for c in COUNTRIES:
        df = tidy(fetch(c, START, end, key))
        df.to_csv(OUT / f"{c}.csv", index=False)
        print(f"{c}: {len(df)} days, {df['day'].min().date()} to {df['day'].max().date()}, "
              f"mean send-out {df['sendout_gwh'].mean():.0f} GWh/d, "
              f"max stock {df['inv_gwh'].max():.0f} GWh, "
              f"GWh per 1000 m3 {(df['inv_gwh'] / df['inv_lng_km3']).median():.2f}")


if __name__ == "__main__":
    main()