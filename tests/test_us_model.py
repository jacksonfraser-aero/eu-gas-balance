import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import us_model as um


def test_known_lng_uses_month_three_back():
    lng = pd.Series([1.0, 2.0, 3.0, 4.0], index=pd.to_datetime(["2026-08-01", "2026-09-01", "2026-10-01", "2026-11-01"]))
    assert um.known_lng(lng, pd.Timestamp("2026-12-15")) == 2.0


def test_known_weeks_respects_release_lag():
    cur = pd.DataFrame({"y": 1.0}, index=pd.date_range("2026-11-27", periods=4, freq="W-FRI"))
    known = um.known_weeks(cur, pd.Timestamp("2026-12-15"))
    assert list(known.index) == list(pd.to_datetime(["2026-11-27", "2026-12-04"]))


def test_normal_hdd_ignores_data_after_the_stand_year():
    days = pd.date_range("1991-01-01", "2027-06-30")
    w = pd.DataFrame({"hdd": np.where(days < "2026-07-01", 10.0, 1000.0)}, index=days)
    weeks = pd.date_range("2027-01-08", periods=3, freq="W-FRI")
    assert np.allclose(um.normal_hdd(w, 2026, weeks), 70.0)


def test_holiday_weeks():
    idx = pd.DatetimeIndex(pd.to_datetime(["2026-11-27", "2026-12-04", "2026-12-25", "2027-01-01", "2027-01-08"]))
    assert list(um.holiday_flag(idx)) == [1.0, 0.0, 1.0, 1.0, 0.0]

def synthetic_winters():
    weeks = pd.date_range("2010-11-05", "2016-03-31", freq="W-FRI")
    md = weeks.month * 100 + weeks.day
    weeks = weeks[(md >= 1101) | (md <=331)]
    months = pd.date_range("2009-01-01", "2016-06-01", freq="MS")
    lng = pd.Series(0.2 * np.arange(len(months)), index=months)
    lngw = lng.reindex((weeks - pd.Timedelta(days=3)).to_period("M").to_timestamp()).to_numpy()
    winter = np.where(weeks.month >= 7, weeks.year, weeks.year - 1)
    hdd = 60 + 30 * np.sin(np.arange(len(weeks)))
    y = 3 * hdd + (-150.0 - 5 * (winter - 2010)) + 7 * lngw
    df = pd.DataFrame({"y": y, "hdd": hdd, "holiday": 0.0, "lng": lngw, "lng_known": True, "storage_bcf": 3000.0, "winter": winter}, index=weeks)
    w = pd.DataFrame({"hdd": 10.0}, index=pd.date_range("1991-01-01", "2016-06-30"))
    return df, w, lng

def test_perfect_is_exact_on_noiseless_data_with_rising_lng():
    df, w, lng = synthetic_winters()
    bt = um.backtest(df, w, lng)
    assert len(bt) == 4
    assert np.allclose(bt["perfect"], bt["actual"])


def test_backtest_fits_on_earlier_winters_only(monkeypatch):
    df, w, lng = synthetic_winters()
    seen = []
    real = um.fit
    monkeypatch.setattr(um, "fit", lambda train: seen.append(int(train["winter"].max())) or real(train))
    bt = um.backtest(df, w, lng)
    assert len(seen) == len(bt)
    assert all(s < int(name[:4]) for s, name in zip(seen, bt.index))