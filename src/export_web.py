import json
from pathlib import Path

import numpy as np
import pandas as pd

import demand_model as m
import forecast as f

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "data" / "model.json"
BACKTEST = ROOT / "data" / "processed" / "demand_backtest.csv"
LOG = ROOT / "web" / "data" / "forecast_log.csv"


def replay(d, wy, lng):
    b, s = d["beta"], d["storage"]
    for i in range(len(d["days"])):
        y = (b["hdd"] * wy["hdd"][i] + b["hdd_prev"] * wy["hdd_prev"][i] + b["wind"] * wy["wind"][i]
             + b["weekend"] * d["weekend"][i] + b["holiday"] * d["holiday"][i]
             + b["full_pct"] * 100 * s / d["capacity"] + b["lng"] * lng
             + b.get(f"m{d['month'][i]}", 0.0) + d["level"])
        s -= y
    return s


def main():
    df, w = m.load()
    cur = df[df["winter"] == f.W]
    beta = m.fit(df[df["winter"] < f.W])[0]
    level = float((cur["y"] - m.design(cur) @ beta).mean())
    last = cur.index.max()
    start = last + pd.Timedelta(days=1)
    slope = m.winter_trend(w, f.W)
    cal = f.calendar(start, f.END)
    s = pd.read_csv(m.STORAGE, index_col=0, parse_dates=True)

    years = {}
    for Y in range(1991, f.W):
        wy = f.weather_year(w, start, f.END, Y, slope).ffill().bfill()
        years[str(Y)] = {k: wy[k].round(3).tolist() for k in ["hdd", "hdd_prev", "wind"]}

    prev = s.loc[last - pd.DateOffset(years=1):pd.Timestamp(last.year, 3, 31), "full_pct"]
    now = s.loc[f"{f.W}-10-01":last, "full_pct"]
    d = {
        "as_of": str(last.date()),
        "storage": float(cur["storage_twh"].iloc[-1]),
        "capacity": float(cur["capacity_twh"].iloc[-1]),
        "lng": float(cur["lng"].mean()),
        "level": level,
        "trend_per_decade": float(10 * slope),
        "beta": {k: float(v) for k, v in beta.items()},
        "days": [str(x.date()) for x in cal.index],
        "month": cal.index.month.tolist(),
        "weekend": cal["weekend"].astype(int).tolist(),
        "holiday": cal["holiday"].astype(int).tolist(),
        "weather_years": years,
        "last_winter": {"days": [str((x + pd.DateOffset(years=1)).date()) for x in prev.index],
                        "pct": prev.round(2).tolist()},
        "this_winter": {"days": [str(x.date()) for x in now.index], "pct": now.round(2).tolist()},
        "end_march_history": {str(y): round(float(s.loc[f"{y}-03-31", "full_pct"]), 2)
                              for y in range(2018, f.W + 1)},
    }

    bt = pd.read_csv(BACKTEST, index_col=0)
    d["backtest"] = [{"winter": w, "actual": round(r["actual"]), "fair": round(r["fair_err"]),
                      "prior_avg": round(r["prior_avg_err"]), "persistence": round(r["persistence_err"])}
                     for w, r in bt.iterrows()]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(d, separators=(",", ":"), allow_nan=False))

    ends = pd.Series({Y: replay(d, wy, d["lng"]) for Y, wy in years.items()})
    print(f"Wrote {OUT} ({OUT.stat().st_size / 1024:.0f} KB), as of {d['as_of']}, {len(years)} weather years")
    print(f"Replay check: median end-March {ends.median():.0f} TWh ({100 * ends.median() / d['capacity']:.1f}%), "
          f"P10 {ends.quantile(0.1):.0f}, P90 {ends.quantile(0.9):.0f}")
    print(f"Backtest rows: {len(d['backtest'])}, model MAE "
          f"{np.mean([abs(r['fair']) for r in d['backtest']]):.0f} TWh")
    row = pd.DataFrame([{
        "run_date": str(pd.Timestamp.today().date()),
        "as_of": d["as_of"],
        "storage_pct": round(100 * d["storage"] / d["capacity"], 2),
        "median_pct": round(100 * ends.median() / d["capacity"], 2),
        "p10_pct": round(100 * ends.quantile(0.1) / d["capacity"], 2),
        "p90_pct": round(100 * ends.quantile(0.9) / d["capacity"], 2),
        "lng_twh_d": round(d["lng"], 2),
    }])
    log = pd.concat([pd.read_csv(LOG), row]) if LOG.exists() else row
    log = log.drop_duplicates("as_of", keep="last")
    log.to_csv(LOG, index=False)
    print(f"Forecast log: {len(log)} entries, latest {row['as_of'].iloc[0]} median {row['median_pct'].iloc[0]}%")


if __name__ == "__main__":
    main()