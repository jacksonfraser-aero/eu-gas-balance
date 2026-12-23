import json

import numpy as np
import pandas as pd

import demand_model as m
import forecast as f
from regions import EUROPE, from_args


def replay(d, wy, lng):
    b, s = d["beta"], d["storage"]
    for i in range(len(d["days"])):
        y = (b["hdd"] * wy["hdd"][i] + b["hdd_prev"] * wy["hdd_prev"][i] + b["wind"] * wy["wind"][i]
             + b["weekend"] * d["weekend"][i] + b["holiday"] * d["holiday"][i]
             + b["full_pct"] * 100 * s / d["capacity"] + b["lng"] * lng
             + b.get(f"m{d['month'][i]}", 0.0) + d["level"])
        s -= y
    return s


def main(region=EUROPE):
    out, log_path = region.model_json, region.forecast_log
    df, w = m.load(region=region)
    cur = df[df["winter"] == f.W]
    beta = m.fit(df[df["winter"] < f.W], region=region)[0]
    level = float((cur["y"] - m.design(cur, region=region) @ beta).mean())
    last = cur.index.max()
    start = last + pd.Timedelta(days=1)
    slope = m.winter_trend(w, f.W, region=region)
    stop = f.end_date(region=region)
    cal = f.calendar(start, stop, region=region)
    s = pd.read_csv(m.storage_path(region=region), index_col=0, parse_dates=True)

    years = {}
    for Y in range(region.first_weather_year, f.W):
        wy = f.weather_year(w, start, stop, Y, slope).ffill().bfill()
        years[str(Y)] = {k: wy[k].round(3).tolist() for k in ["hdd", "hdd_prev", "wind"]}

    prev = s.loc[last - pd.DateOffset(years=1):pd.Timestamp(last.year, *region.winter_end), "full_pct"]
    now = s.loc[pd.Timestamp(f.W, *region.season_start):last, "full_pct"]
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
        "end_march_history": {str(y): round(float(s.loc[pd.Timestamp(y, *region.winter_end), "full_pct"]), 2)
                              for y in range(region.first_history_year, f.W + 1)},
    }

    bt = pd.read_csv(region.backtest, index_col=0)
    d["backtest"] = [{"winter": w, "actual": round(r["actual"]), "fair": round(r["fair_err"]),
                      "prior_avg": round(r["prior_avg_err"]), "persistence": round(r["persistence_err"])}
                     for w, r in bt.iterrows()]

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(d, separators=(",", ":"), allow_nan=False))

    ends = pd.Series({Y: replay(d, wy, d["lng"]) for Y, wy in years.items()})
    print(f"Wrote {out} ({out.stat().st_size / 1024:.0f} KB), as of {d['as_of']}, {len(years)} weather years")
    print(f"Replay check: median end-{stop:%B} {ends.median():.0f} TWh ({100 * ends.median() / d['capacity']:.1f}%), "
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
    log = pd.concat([pd.read_csv(log_path), row]) if log_path.exists() else row
    log = log.drop_duplicates("as_of", keep="last")
    log.to_csv(log_path, index=False)
    print(f"Forecast log: {len(log)} entries, latest {row['as_of'].iloc[0]} median {row['median_pct'].iloc[0]}%")


if __name__ == "__main__":
    main(from_args())