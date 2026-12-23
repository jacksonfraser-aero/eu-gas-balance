import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "europe"
sys.path.insert(0, str(ROOT / "src"))

import demand_model as m
import forecast as f

def snapshot():
    m.STORAGE = FIX / "storage.csv"
    m.WEATHER = FIX / "weather.csv"
    m.lng_daily = lambda: pd.read_csv(FIX / "lng.csv", index_col=0, parse_dates=True)["lng"]

    df, w = m.load()
    beta = m.fit(df[df["winter"] < f.W])[0]
    bt = m.backtest(df, w)
    mae = bt[["perfect", "fair", "prior_avg", "persistence"]].sub(bt["actual"], axis=0).abs().mean()
    
    cur = df[df["winter"] == f.W]
    level = float((cur["y"] - m.design(cur) @ beta).mean())
    start = cur.index.max() + pd.Timedelta(days=1)
    slope = m.winter_trend(w, f.W)
    cal = f.calendar(start, f.END)
    storage, cap, lng = cur["storage_twh"].iloc[-1], cur["capacity_twh"].iloc[-1], cur["lng"].mean()
    end = pd.Series({Y: f.run(cal, w, start, Y, slope, lng, beta, level, storage, cap).iloc[-1]
                    for Y in range(1991, f.W)})
    
    return {
        "as_of": str(cur.index.max().date()),
        "beta": {k: float(v) for k, v in beta.items()},
        "level": level,
        "backtest_mae": {k: float(v) for k, v in mae.items()},
        "end_twh": {"p10": float(end.quantile(0.1)), 
        "p50": float(end.median()),
        "p90": float(end.quantile(0.9))},
    }