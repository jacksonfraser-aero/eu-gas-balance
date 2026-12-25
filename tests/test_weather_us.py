import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import fetch_weather as fw
import us_weights as uw
from regions import US_WEATHER

EXPECTED = {"east": 0.3913, "midwest": 0.2960, "south_central": 0.1017, "mountain": 0.0910, "pacific": 0.1200}


def city(group, temps, weight):
    days = pd.date_range("2026-01-01", periods=len(temps))
    return pd.DataFrame({"day": days, "temp_c": temps, "wind_speed_10m_max": 0.0}).assign(group=group, weight=weight)    

def test_hdd_base_is_65f():
    assert abs(US_WEATHER.hdd_base - 18.3333) < 1e-4

def test_region_shares():
    pts = fw.us_points()
    assert len(pts) == 23
    assert abs(sum(p[4] for p in pts) - 1) < 1e-12
    for group, share in EXPECTED.items():
        assert abs(sum(p[4] for p in pts if p[0] == group) - share) < 5e-5


def test_regions_mmcf_match_eia_2009():
    got = uw.weights(pd.read_csv(ROOT / "tests" / "fixtures" / "us_weights" / "eia_2009.csv")).set_index("city")["mmcf"]
    for cities in US_WEATHER.cities.values():
        for name, _, _, mmcf in cities:
            assert abs(got[name] - mmcf) < 0.5



def test_combine_averages_city_hdd_and_drops_incomplete_days():
    base = US_WEATHER.hdd_base
    parts = [city("east", [base - 10, base - 10], 0.5), city("south_central", [base + 10], 0.5)]
    out, dropped = fw.combine(parts)
    assert dropped == 1 and len(out) == 1
    row = out.iloc[0]
    assert abs(row["hdd"] - 5.0) < 1e-9
    assert abs(row["cdd"] - 5.0) < 1e-9
    assert abs(row["hdd_east"] - 10.0) < 1e-9
    assert row["hdd_south_central"] == 0.0

    