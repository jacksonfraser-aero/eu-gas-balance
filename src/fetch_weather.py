import argparse
import time

import pandas as pd
import requests

from regions import EUROPE, RAW, US_WEATHER

API = "https://archive-api.open-meteo.com/v1/archive"
EU_RAW = RAW / "weather"
START = "1991-01-01"
PAUSE = 30
DAILY = "temperature_2m_max,temperature_2m_min,wind_speed_10m_max"


def fetch(lat, lon, start, end, tz="UTC"):
    for wait in (60, 120, 240, None):
        r = requests.get(API, params={"latitude": lat, "longitude": lon, "start_date": start,
                                      "end_date": end, "daily": DAILY, "timezone": tz},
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


def cached(path, lat, lon, end, tz="UTC"):
    if not path.exists():
        df = fetch(lat, lon, START, end.strftime("%Y-%m-%d"), tz)
        df.to_csv(path, index=False)
        time.sleep(PAUSE)
        return df, "downloaded"
    df = pd.read_csv(path, parse_dates=["day"])
    last = df["day"].max()
    if last >= end:
        return df, "cached"
    since = (last - pd.Timedelta(days=30)).strftime("%Y-%m-%d")
    new = fetch(lat, lon, since, end.strftime("%Y-%m-%d"), tz)
    df = pd.concat([df, new], ignore_index=True).drop_duplicates("day", keep="last").sort_values("day")
    df.to_csv(path, index=False)
    time.sleep(2)
    return df, f"updated to {end.date()}"


def capacity_weights(end, region=EUROPE):
    cap = pd.DataFrame({c: pd.read_csv(region.capacity_dir / f"{c}.csv", index_col="day", parse_dates=True)["capacity_twh"]
                        for c in region.weather_points})
    cap = cap.reindex(pd.date_range(START, end)).ffill().bfill().fillna(0.0)
    share = cap.div(cap.sum(axis=1), axis=0)
    w = cap.where(share >= region.min_weight, 0.0)
    w = w.loc[:, w.max() > 0]
    print(f"Keeping {w.shape[1]} countries; latest weights cover {100 * w.iloc[-1].sum() / cap.iloc[-1].sum():.0f}% of capacity\n")
    return w.div(w.sum(axis=1), axis=0)


def us_points(spec=US_WEATHER):
    total = sum(city[3] for cities in spec.cities.values() for city in cities)
    return [(group, name, lat, lon, mmcf / total) for group, cities in spec.cities.items() for name, lat, lon, mmcf in cities]


def weighted(a, cols, by):
    g = a[cols].mul(a["weight"], axis=0).assign(weight=a["weight"]).groupby([a[b] for b in by]).sum()
    return g[cols].div(g["weight"], axis=0)


def europe(end, region=EUROPE):
    EU_RAW.mkdir(parents=True, exist_ok=True)
    parts = []
    w = capacity_weights(end, region)
    for c in w.columns:
        cities = region.weather_points[c]
        for name, lat, lon in cities:
            df, source = cached(EU_RAW / f"{c}_{name}.csv", lat, lon, end)
            parts.append(df.assign(weight=df["day"].map(w[c]) / len(cities)))
            print(f"{c} {name}: {len(df)} days, latest weight {w[c].iloc[-1] / len(cities):.3f} ({source})", flush=True)    
    a = pd.concat(parts, ignore_index=True)
    eu = weighted(a, ["temp_c", "wind_speed_10m_max"], ["day"]).rename(columns={"wind_speed_10m_max": "wind_max_kmh"})
    eu["hdd"] = (region.hdd_base - eu["temp_c"]).clip(lower=0)
    return eu, region.weather

def combine(parts, spec=US_WEATHER):
    a = pd.concat(parts, ignore_index=True)
    a["hdd"] = (spec.hdd_base - a["temp_c"]).clip(lower=0)
    a["cdd"] = (a["temp_c"] - spec.hdd_base).clip(lower=0)
    full = a.groupby("day")["weight"].sum() > 1 - 1e-9
    out = weighted(a, ["temp_c", "hdd", "cdd"], ["day"])
    out = out.join(weighted(a, ["hdd"], ["day", "group"])["hdd"].unstack().add_prefix("hdd_"))
    return out.loc[full[full].index], int((~full).sum())

def us(end, spec=US_WEATHER):
    spec.raw_dir.mkdir(parents=True, exist_ok=True)
    parts = []
    for group, name, lat, lon, weight in us_points(spec):
        df, source = cached(spec.raw_dir / f"{group}_{name}.csv", lat, lon, end, tz="auto")
        parts.append(df.assign(group=group, weight=weight))
        print(f"{group} {name}: {len(df)} days, weight {weight:.3f} ({source})", flush=True)
    out, dropped = combine(parts, spec)
    print(f"\nDropped {dropped} days missing at least one city")
    return out, spec.out


def season_hdd(df, year, end):
    day = min(end.day, 28) if end.month == 2 else end.day
    stop = pd.Timestamp(year + (end.month < 10), end.month, day)
    return df.loc[pd.Timestamp(year, 10, 1):stop, "hdd"].sum()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--region", choices=["europe", "us"], default="europe")
    name = parser.parse_args().region
    end = pd.Timestamp.today().normalize() - pd.Timedelta(days=6)
    df, out = europe(end) if name == "europe" else us(end)
    out.parent.mkdir(parents=True, exist_ok=True)
    df.round(3).to_csv(out)

    print(f"\n{len(df)} days, {df.index.min().date()} to {df.index.max().date()} -> {out}")
    print("\nMean temperature by month (weighted, °C):")
    print(df.groupby(df.index.month)["temp_c"].mean().round(1).to_string())
    this = season_hdd(df, end.year - (end.month < 10), end)
    normal = pd.Series({y: season_hdd(df, y, end) for y in range(1991, 2021)})
    print(f"\nHDD 1 Oct to {end.date()}: {this:.0f} vs 1991-2020 mean {normal.mean():.0f} "
          f"({100 * (this / normal.mean() - 1):+.0f}%), "
          f"colder than {int((normal < this).sum())} of 30 years")


if __name__ == "__main__":
    main()