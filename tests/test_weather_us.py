import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import fetch_weather as fw
from regions import US_WEATHER

EXPECTED = {"east": 0.3913, "midwest": 0.2960, "south_central": 0.1017, "mountain": 0.0910, "pacific": 0.1200}


def test_hdd_base_is_65f():
    assert abs(US_WEATHER.hdd_base - 18.3333) < 1e-4

def test_weights_sum_to_one_and_match_us_weights():
    pts = fw.us_points()
    assert len(pts) == 23
    assert abs(sum(p[4] for p in pts) - 1) < 1e-12
    for group, share in EXPECTED.items():
        assert abs(sum(p[4] for p in pts if p[0] == group) - share) < 5e-5

def test_hdd_is_averaged_per_city_not_from_average_temperature():
    a = pd.DataFrame({"day": pd.to_datetime(["2026-01-01"] * 2), "temp_c": [8.3333, 28.3333], "weight": [0.5, 0.5]})
    a["hdd"] = (US_WEATHER.hdd_base - a["temp_c"]).clip(lower=0)
    out = fw.weighted(a, ["temp_c", "hdd"], ["day"]).iloc[0]
    assert abs(out["temp_c"] - 18.3333) < 1e-4
    assert abs(out["hdd"] - 5.0) < 1e-4

    