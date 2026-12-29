import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import demand_model as m

FIX = ROOT / "tests" / "fixtures" / "europe"


def test_normals_ignore_weather_after_the_stand_winter():
    days = pd.date_range("1991-01-01", "2027-06-30")
    late = days >= "2026-07-01"
    w = pd.DataFrame({"hdd": np.where(late, 1000.0, 10.0), "wind_max_kmh": np.where(late, 500.0, 20.0)}, index=days)
    n = m.normals(w, 2026)
    assert np.allclose(n["hdd"], 10.0)
    assert np.allclose(n["wind_max_kmh"], 20.0)


def test_trend_ignores_weather_after_the_stand_winter():
    days = pd.date_range("1991-01-01", "2027-06-30")
    winter = days.year - (days.month < 7)
    clean = pd.DataFrame({"hdd": 10.0 - 0.05 * (winter - 1991)}, index=days)
    dirty = clean.copy()
    dirty.loc["2026-07-01":, "hdd"] = 1000.0
    assert np.isclose(m.winter_trend(dirty, 2026), m.winter_trend(clean, 2026))


def test_backtest_fits_on_earlier_winters_only(monkeypatch):
    monkeypatch.setattr(m, "STORAGE", FIX / "storage.csv")
    monkeypatch.setattr(m, "WEATHER", FIX / "weather.csv")
    monkeypatch.setattr(m, "lng_daily", lambda: pd.read_csv(FIX / "lng.csv", index_col=0, parse_dates=True)["lng"])
    df, w = m.load()
    seen = []
    real = m.fit
    monkeypatch.setattr(m, "fit", lambda train, **k: seen.append(int(train["winter"].max())) or real(train, **k))
    bt = m.backtest(df, w)
    assert len(seen) == len(bt) > 0
    assert all(s < int(name[:4]) for s, name in zip(seen, bt.index))