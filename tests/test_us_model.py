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