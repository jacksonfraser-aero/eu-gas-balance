import os
import sys
import time
from pathlib import Path

import pandas as pd
import requests

API = "https://alsi.gie.eu/api"
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "raw" / "alsi"
COUNTRIES = ["PL", "LT", "FI"]
START = "2024-10-01"


def fetch(country, start, end, key):
    rows, page = [], 1
    while True:
        r = requests.get(API, params={"country": country, "from": start, "to": end,
                                      "page": page, "size": 300},
                         headers={"x-key": key}, timeout=30)
        r.raise_for_status()
        j = r.json()
        rows.extend(j["data"])
        if page >= int(j.get("last_page", 1)):
            return rows
        page += 1
        time.sleep(0.5)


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