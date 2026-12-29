import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests

API = "https://agsi.gie.eu/api"
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "agsi"
EU = ROOT / "data" / "processed" / "eu_storage_daily.csv"
START = "2015-01-01"
COUNTRIES = [
    "AT",
    "BE",
    "BG",
    "HR",
    "CZ",
    "DK",
    "FR",
    "DE", 
    "HU",
    "IT", 
    "LV",
    "NL", 
    "PL", 
    "PT", 
    "RO", 
    "SK", 
    "ES", 
    "SE"]
FIELDS = {"gasInStorage": "storage_twh", "injection": "injection_gwh", "withdrawal": "withdrawal_gwh", "workingGasVolume": "capacity_twh"}
CHECK_DAY, CHECK_TWH = "2026-12-15", 647.26
COMPLETE_FROM = "2017-11-01"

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
    df = pd.DataFrame(rows)
    out = pd.DataFrame({"day": pd.to_datetime(df["gasDayStart"])})
    for src, dst in FIELDS.items():
        out[dst] = pd.to_numeric(df[src], errors="coerce") if src in df else float("nan")
    return out.sort_values("day").drop_duplicates("day")

def complete_days(allc, n=len(COUNTRIES), since=COMPLETE_FROM):
    have = allc.dropna(subset=["storage_twh"]).groupby("day")["country"].nunique()
    have = have.reindex(pd.date_range(since, allc["day"].max()), fill_value=0)
    ok = have == n
    last = ok[ok].index.max()
    gaps = ok[:last][~ok[:last]]
    if len(gaps):
        raise RuntimeError(f"{len(gaps)} days since {since} are missing a country, first {gaps.index[0].date()}")
    return allc[allc["day"] <= last], last

def main():
    key = os.environ.get("AGSI_KEY")
    if not key:
        sys.exit("Please set the AGSI_KEY environment variable.")
    RAW.mkdir(parents=True, exist_ok=True)
    end = pd.Timestamp.today().strftime("%Y-%m-%d")

    parts = []
    for c in COUNTRIES:
        df = tidy(fetch(c, START, end, key))
        df.to_csv(RAW / f"{c}.csv", index=False)
        parts.append(df.assign(country=c))
        print(f"{c}: {len(df)} days from {df['day'].min().date()},  "
                          f"capacity {df['capacity_twh'].iloc[-1]:.0f} TWh", flush=True)

    allc, last = complete_days(pd.concat(parts, ignore_index=True))
    print(f"\nAll {len(COUNTRIES)} countries reported every day from {COMPLETE_FROM} to {last.date()}")
    eu = allc.groupby("day").agg(
        storage_twh=("storage_twh", "sum"), injection_gwh=("injection_gwh", "sum"),
        withdrawal_gwh=("withdrawal_gwh", "sum"), capacity_twh=("capacity_twh", "sum"),
        countries=("country", "nunique"))
    eu["full_pct"] = 100 * eu["storage_twh"] / eu["capacity_twh"]
    eu["net_withdrawal_gwh"] = eu["withdrawal_gwh"] - eu["injection_gwh"]
    EU.parent.mkdir(parents=True, exist_ok=True)
    eu.to_csv(EU)

    chk = eu.loc[CHECK_DAY]
    print(f"\nEU on {CHECK_DAY}: {chk['storage_twh']:.1f} TWh, {chk['full_pct']:.1f}% full "
          f"(published {CHECK_TWH} TWh, 57.16%)")
    print(f"Days with all {len(COUNTRIES)} countries: from "
          f"{eu.index[eu['countries'] == len(COUNTRIES)].min().date()}")
    corr = eu["storage_twh"].diff().corr(-eu["net_withdrawal_gwh"] / 1000)
    print(f"Daily storage change vs net injection, correlation: {corr:.3f}")
    share = (allc[allc["day"] == allc["day"].max()].set_index("country")["capacity_twh"]
             .sort_values(ascending=False))
    print("\nCapacity share, latest day:")
    print((100 * share / share.sum()).round(1).head(8).to_string())

if __name__ == "__main__":
    main()