import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import baltic_passages as bp
import validate_alsi as va

OUTSIDE = (11.0, 55.0)
INSIDE = (12.6, 55.0)


def track(points, mmsi=1):
    return pd.DataFrame({
        "MMSI": mmsi,
        "ts": pd.to_datetime([t for t, _, _ in points]),
        "Longitude": [p[0] for _, p, _ in points],
        "Latitude": [p[1] for _, p, _ in points],
        "Draught": [d for _, _, d in points],
        "Destination": "PLSWI",
    })


def fleet(mmsi=1):
    return pd.DataFrame({"MMSI": [mmsi], "name": ["TEST"], "length": [295.0],
                         "draught_p10": [9.5], "draught_p90": [11.5]})


def passages(points):
    return bp.flows(bp.classify(bp.debounce(bp.transitions(track(points))), fleet()))


def test_laden_entry_counts_once_and_exit_is_post_discharge():
    x = passages([
        ("2025-01-01 00:00", OUTSIDE, 11.5),
        ("2025-01-01 06:00", INSIDE, 11.5),
        ("2025-01-03 00:00", INSIDE, 9.5),
        ("2025-01-03 06:00", OUTSIDE, 9.5),
    ])
    assert list(x["flow"]) == ["import", "post_discharge"]
    assert x["cargo_gwh"].iloc[0] > 0


def test_recrossing_within_min_stay_is_dropped():
    x = passages([
        ("2025-01-01 00:00", OUTSIDE, 11.5),
        ("2025-01-01 06:00", INSIDE, 11.5),
        ("2025-01-01 10:00", OUTSIDE, 11.5),
    ])
    assert len(x) == 0


def test_gap_longer_than_max_silence_is_not_a_crossing():
    x = passages([
        ("2025-01-01 00:00", OUTSIDE, 11.5),
        ("2025-01-02 06:00", INSIDE, 11.5),
    ])
    assert len(x) == 0


def test_ballast_entry_is_not_an_import():
    x = passages([
        ("2025-01-01 00:00", OUTSIDE, 9.5),
        ("2025-01-01 06:00", INSIDE, 9.5),
    ])
    assert list(x["flow"]) == ["other"]


def test_one_unloading_cannot_match_two_ships():
    day = pd.Timestamp("2025-01-01")
    imports = pd.DataFrame({"ts": [day, day], "day": [day, day], "name": ["A", "B"], "country": ["PL", "PL"]})
    events = pd.DataFrame({"country": ["PL"], "day": [day + pd.Timedelta(days=1)], "unloaded_gwh": [1000.0]})
    m, used = va.match(imports, events, max_lag=3)
    assert m["lag_days"].notna().sum() == 1
    assert used["used"].sum() == 1


def test_match_respects_declared_country_and_window():
    day = pd.Timestamp("2025-01-01")
    imports = pd.DataFrame({"ts": [day], "day": [day], "name": ["A"], "country": ["LT"]})
    events = pd.DataFrame({"country": ["PL", "LT"], "day": [day, day + pd.Timedelta(days=5)],
                           "unloaded_gwh": [1000.0, 1000.0]})
    assert va.match(imports, events, max_lag=3)[0]["lag_days"].isna().all()
    assert va.match(imports, events, max_lag=5)[0]["lag_days"].iloc[0] == 5


def test_shifted_dates_keep_their_spacing_within_a_winter():
    covered = pd.Series(pd.date_range("2024-11-01", "2025-03-31"))
    days = pd.to_datetime(["2024-12-01", "2024-12-04", "2024-12-10"])
    imports = pd.DataFrame({"day": days})
    rng = np.random.default_rng(0)
    for _ in range(20):
        s = va.shifted(imports, covered, rng)["day"]
        pos = covered.searchsorted(s)
        gaps = np.diff(pos) % len(covered)
        assert list(gaps) == [3, 6]
        assert not s.equals(imports["day"])


def test_destination_codes():
    assert va.destination_country("PL SWI") == "PL"
    assert va.destination_country("QA RLF>LT KLJ") == "LT"
    assert va.destination_country("DE MUK") == "DE"
    assert va.destination_country("FOR ORDERS") == "?"