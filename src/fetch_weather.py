import time
from pathlib import Path

import pandas as pd
import requests

API = "https://archive-api.open-meteo.com/v1/archive"
ROOT = Path(__file__).resolve().parents[1]
AGSI = ROOT / "data" / "raw" / "agsi"
RAW = ROOT / "data" / "raw" / "weather"
OUT = ROOT / "data" / "processed" / "weather_eu_daily.csv"
START = "1991-01-01"
HDD_BASE = 15.5
MIN_WEIGHT = 0.02
PAUSE = 30
DAILY = "temperature_2m_max,temperature_2m_min,wind_speed_10m_max"
CITIES = {
    "AT": [("vienna", 48.21, 16.37)],
    "BE": [("brussels", 50.85, 4.35)],
    "BG": [("sofia", 42.70, 23.32)],
    "HR": [("zagreb", 45.81, 15.98)],
    "CZ": [("prague", 50.08, 14.44)],
    "DK": [("copenhagen", 55.68, 12.57)],
    "FR": [("paris", 48.86, 2.35), ("lyon", 45.76, 4.84)],
    "DE": [("berlin", 52.52, 13.40), ("dusseldorf", 51.23, 6.78)],
    "HU": [("budapest", 47.50, 19.04)],
    "IT": [("milan", 45.46, 9.19), ("rome", 41.90, 12.50)],
    "LV": [("riga", 56.95, 24.11)],
    "NL": [("amsterdam", 52.37, 4.90)],
    "PL": [("warsaw", 52.23, 21.01)],
    "PT": [("lisbon", 38.72, -9.14)],
    "RO": [("bucharest", 44.43, 26.10)],
    "SK": [("bratislava", 48.15, 17.11)],
    "ES": [("madrid", 40.42, -3.70)],
    "SE": [("malmo", 55.60, 13.00)],
}


def fetch(lat, lon, start, end):
    for wait in (60, 120, 240, None):
        r = requests.get(API, params={"latitude": lat, "longitude": lon, "start_date": start,
                                      "end_date": end, "daily": DAILY, "timezone": "UTC"},
                         timeout=120)
        if r.status_code != 429 or wait is None:
            break
        print(f"  rate limited, waiting {wait}s", flush=True)
        time.sleep(wait)
    r.raise_for_status()
    df = pd.DataFrame(r.json()["daily"]).rename(columns={"time": "day"})
    df["day"] = pd.to_datetime(df["day"])
    df["temp_c"] = (df["temperature_2m_max"] + df["temperature_2m_min"]) / 2
    return df[["day", "temp_c", "wind_speed_10m_max"]].dropna()


def capacity_weights():
    cap = {}
    for c in CITIES:
        s = pd.read_csv(AGSI / f"{c}.csv")["capacity_twh"].dropna()
        cap[c] = s.iloc[-1] if len(s) else 0.0
    total = sum(cap.values())
    kept = {c: v for c, v in cap.items() if v / total >= MIN_WEIGHT}
    kept_total = sum(kept.values())
    print(f"Keeping {len(kept)} countries covering {100 * kept_total / total:.0f}% of capacity\n")
    return {c: v / kept_total for c, v in kept.items()}


def season_hdd(eu, year, end):
    return eu.loc[pd.Timestamp(year, 10, 1):pd.Timestamp(year, end.month, end.day), "hdd"].sum()


def main():
    RAW.mkdir(parents=True, exist_ok=True)
    end = pd.Timestamp.today().normalize() - pd.Timedelta(days=6)
    w = capacity_weights()

    parts = []
    for c, share in w.items():
        cities = CITIES[c]
        for name, lat, lon in cities:
            path = RAW / f"{c}_{name}.csv"
            if path.exists():
                df = pd.read_csv(path, parse_dates=["day"])
                last = df["day"].max()
                if last < end:
                    since = (last - pd.Timedelta(days=30)).strftime("%Y-%m-%d")
                    new = fetch(lat, lon, since, end.strftime("%Y-%m-%d"))
                    df = pd.concat([df, new], ignore_index=True).drop_duplicates("day", keep="last")
                    df = df.sort_values("day")
                    df.to_csv(path, index=False)
                    source = f"updated to {end.date()}"
                    time.sleep(2)
                else:
                    source = "cached"
            else:
                df = fetch(lat, lon, START, end.strftime("%Y-%m-%d"))
                df.to_csv(path, index=False)
                source = "downloaded"
                time.sleep(PAUSE)
            parts.append(df.assign(weight=share / len(cities)))
            print(f"{c} {name}: {len(df)} days, weight {share / len(cities):.3f} ({source})", flush=True)

    allw = pd.concat(parts, ignore_index=True)
    allw["tw"] = allw["temp_c"] * allw["weight"]
    allw["ww"] = allw["wind_speed_10m_max"] * allw["weight"]
    g = allw.groupby("day")[["tw", "ww", "weight"]].sum()
    eu = pd.DataFrame({"temp_c": g["tw"] / g["weight"], "wind_max_kmh": g["ww"] / g["weight"]})
    eu["hdd"] = (HDD_BASE - eu["temp_c"]).clip(lower=0)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    eu.round(3).to_csv(OUT)

    print(f"\n{len(eu)} days, {eu.index.min().date()} to {eu.index.max().date()} -> {OUT}")
    print("\nMean temperature by month (storage-weighted, °C):")
    print(eu.groupby(eu.index.month)["temp_c"].mean().round(1).to_string())

    this = season_hdd(eu, end.year, end)
    normal = pd.Series({y: season_hdd(eu, y, end) for y in range(1991, 2021)})
    print(f"\nHDD 1 Oct to {end.date()}: {this:.0f} vs 1991-2020 mean {normal.mean():.0f} "
          f"({100 * (this / normal.mean() - 1):+.0f}%), "
          f"colder than {int((normal < this).sum())} of 30 years")
          

if __name__ == "__main__":
    main()