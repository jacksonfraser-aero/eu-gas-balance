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

def fetch(country, start, end, key):
    rows, page = [], 1
    while True:
        r = requests.get(API, params={"country": country, "from": start, "to": end,
                                      "page": page, "size": 300},
                                      headers={"x-key": key}, timeout=60)
        r.raise_for_status()
        j = r.json()
        rows.extend(j["data"])
        if page >= int(j.get("last_page", 1)):
            return rows
        page += 1
        time.sleep(0.3)

def tidy(rows):
    df = pd.DataFrame(rows)
    out = pd.DataFrame({"day": pd.to_datetime(df["gasDayStart"])})
    for src, dst in FIELDS.items():
        out[dst] = pd.to_numeric(df[src], errors="coerce") if src in df else float("nan")
    return out.sort_values("day").drop_duplicates("day")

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

    allc = pd.concat(parts, ignore_index=True)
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