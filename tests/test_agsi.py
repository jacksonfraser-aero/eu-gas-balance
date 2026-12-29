import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import fetch_agsi as fa


def rows(days, countries, missing=()):
    out = [{"day": d, "country": c, "storage_twh": 1.0} for d in days for c in countries]
    df = pd.DataFrame(out)
    for d, c in missing:
        df.loc[(df["day"] == d) & (df["country"] == c), "storage_twh"] = float("nan")
    return df


def test_trailing_incomplete_day_is_dropped():
    days = pd.date_range("2026-12-01", "2026-12-05")
    allc = rows(days, ["AT", "BE"], missing=[(days[-1], "BE")])
    out, last = fa.complete_days(allc, n=2, since="2026-12-01")
    assert last == days[-2]
    assert out["day"].max() == days[-2]


def test_gap_in_the_middle_raises():
    days = pd.date_range("2026-12-01", "2026-12-05")
    allc = rows(days, ["AT", "BE"], missing=[(days[2], "AT")])
    with pytest.raises(RuntimeError):
        fa.complete_days(allc, n=2, since="2026-12-01")


def test_missing_day_raises():
    days = pd.date_range("2026-12-01", "2026-12-05").delete(2)
    with pytest.raises(RuntimeError):
        fa.complete_days(rows(days, ["AT", "BE"]), n=2, since="2026-12-01")