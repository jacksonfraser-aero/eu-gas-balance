from pathlib import Path

import numpy as np
import pandas as pd

import demand_model as m

ROOT = Path(__file__).resolve().parents[1]
OUT_END = ROOT / "data" / "processed" / "forecast_end_march.csv"
OUT_PATHS = ROOT / "data" / "processed" / "forecast_paths.csv"
W = 2026
END = pd.Timestamp(W + 1, 3, 31)
LNG_SHOCKS = [-0.5, 0.5]

def calendar(start, end):
    days = pd.date_range(start, end)
    d = pd.DataFrame(index=days)
    d["weekend"] = (days.day_of_week >= 5).astype(float)
    md = days.month * 100 + days.day
    d["holiday"] = ((md >= 1224) | (md <= 101)).astype(float)
    d["full_pct"] = np.nan
    return d

def weather_year(w, start, end, Y, slope):
    ext = pd.date_range(start - pd.Timedelta(days=1), end)
    hist = [d.replace(year = d.year - (W - Y)) for d in ext]
    x = w.reindex(hist)
    hdd = pd.Series(x["hdd"].to_numpy() + slope * (W - Y), index = ext).clip(lower=0)
    out = pd.DataFrame({"hdd": hdd, "hdd_prev": hdd.shift(1), "wind": x["wind_max_kmh"].to_numpy()}, index = ext)
    return out.iloc[1:]

def run(cal, w, start, Y, slope, lng, beta, level, storage, cap):
    d = cal.join(weather_year(w, start, END, Y, slope))
    d["lng"] = lng
    return storage - m.simulate(d, beta, level, storage, cap).cumsum()

def main():
    df, w = m.load()
    cur = df[df["winter"] == W]
    beta = m.fit(df[df["winter"] < W])[0]
    level = (cur["y"] - m.design(cur) @ beta).mean()
    last = cur.index.max()
    storage = cur["storage_twh"].iloc[-1]
    cap = cur["capacity_twh"].iloc[-1]
    lng = cur["lng"].mean()
    slope = m.winter_trend(w, W)
    start = last + pd.Timedelta(days=1)
    cal = calendar(start, END)

    print(f"Start {last.date()}: {storage:.0f} TWh ({100 * storage / cap:.1f}% of {cap:.0f} TWh)")
    print(f"LNG held at {lng:.2f} TWh/d, winter level {level:+.2f} TWh/d, "
          f"trend {10 * slope:+.2f} HDD/day per decade")

    paths = {Y: run(cal, w, start, Y, slope, lng, beta, level, storage, cap) for Y in range(1991, W)}
    paths = pd.DataFrame(paths)
    end = paths.iloc[-1]

    print(f"\nEnd-March storage across {len(end)} weather years:")
    for p in [0.1, 0.5, 0.9]:
        v = end.quantile(p)
        print(f"  P{int(100 * p)}: {v:.0f} TWh ({100 * v / cap:.1f}%)")
    print(f"  coldest year {end.idxmin()}-{str(end.idxmin() + 1)[2:]}: "
          f"{end.min():.0f} TWh ({100 * end.min() / cap:.1f}%)")
    print(f"  mildest year {end.idxmax()}-{str(end.idxmax() + 1)[2:]}: "
          f"{end.max():.0f} TWh ({100 * end.max() / cap:.1f}%)")

    med = (end - end.median()).abs().idxmin()
    print(f"\nLNG sensitivity, median weather year {med}-{str(med + 1)[2:]}:")
    for shock in LNG_SHOCKS:
        v = run(cal, w, start, med, slope, lng + shock, beta, level, storage, cap).iloc[-1]
        print(f"  LNG {shock:+.1f} TWh/d: {v:.0f} TWh ({100 * v / cap:.1f}%), "
              f"{v - end[med]:+.0f} TWh vs base")

    paths.to_csv(OUT_PATHS)
    pd.DataFrame({"end_twh": end, "end_pct": 100 * end / cap}).round(2).to_csv(OUT_END)

if __name__ == "__main__":
    main()
