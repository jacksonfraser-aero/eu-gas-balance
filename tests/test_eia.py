import json
import math
import sys
from pathlib import Path

import pandas as pd
import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "eia"
sys.path.insert(0, str(ROOT / "src"))

import fetch_eia as e

SAMPLE = json.loads((FIX / "sample.json").read_text())
SAMPLE_START = "2026-11-20"
SYN_START = "2026-01-02"
KNOWN_2026_12_11 = {"lower48": 3756, "east": 894, "midwest": 1064, "south_central": 1260, "mountain": 247, "pacific": 290}

def synthetic(weeks=3):
    parts = {"east": 800.0, "midwest": 950.0, "mountain": 250.0, "pacific": 280.0, "south_central": 1150.0}
    rows = []
    for i, d in enumerate(pd.date_range(SYN_START, periods=weeks, freq="7D")):
        vals = {r: v - 10 * i for r, v in parts.items()}
        vals["lower48"] = sum(vals.values())
        rows += [{"week_ending": d, "region": r, "storage_bcf": v} for r, v in vals.items()]
    return e.process(pd.DataFrame(rows))

def shift_east(df, bcf):
    df = df.copy()
    df.loc[df.index[df["region"] == "east"][1], "storage_bcf"] += bcf
    return df

def test_conversion():
    assert math.isclose(e.TWH_PER_BCF, 1037 * 0.29307107 / 1000, rel_tol=1e-12)
    assert math.isclose(1000 * e.TWH_PER_BCF, 303.91470, rel_tol=1e-7)

def test_parse_sample():
    df = e.process(e.tidy(SAMPLE["response"]["data"]))
    assert list(df.columns) == e.COLUMNS
    assert df["week_ending"].nunique() == 4
    assert set(df["region"]) == set(e.SERIES.values())
    assert len(df) == 24
    e.validate(df, SAMPLE_START)
    assert (df["storage_twh"] - df["storage_bcf"] * e.TWH_PER_BCF).abs().max() < 1e-9
    l48 = df[df["region"] == "lower48"].set_index("week_ending")["storage_bcf"]
    nw = df[df["region"] == "lower48"].set_index("week_ending")["net_withdrawal_bcf"]
    assert math.isnan(nw.iloc[0])
    assert nw.iloc[1] == l48.iloc[0] - l48.iloc[1]

def test_sample_known_values():
    df = e.process(e.tidy(SAMPLE["response"]["data"]))
    last = df[df["week_ending"] == "2026-12-11"].set_index("region")["storage_bcf"]
    assert last.to_dict() == KNOWN_2026_12_11

def test_validate_passes_synthetic():
    e.validate(synthetic(), SYN_START)

def test_validate_missing_week():
    df = synthetic()
    with pytest.raises(ValueError, match="missing weeks"):
        e.validate(df[df["week_ending"] != df["week_ending"].unique()[1]], SYN_START)

def test_validate_duplicate_week():
    df = synthetic()
    with pytest.raises(ValueError, match="duplicate"):
        e.validate(pd.concat([df, df.iloc[[0]]], ignore_index=True), SYN_START)

def test_validate_sum_mismatch():
    with pytest.raises(ValueError, match="differ"):
        e.validate(shift_east(synthetic(), 5), SYN_START)

def test_validate_sum_gap_3_passes():
    e.validate(shift_east(synthetic(), 3), SYN_START)

def test_validate_sum_gap_4_raises():
    with pytest.raises(ValueError, match="differ"):
        e.validate(shift_east(synthetic(), 4), SYN_START)

def test_validate_starts_late():
    df = synthetic(4)
    with pytest.raises(ValueError, match="starts late"):
        e.validate(df[df["week_ending"] != SYN_START], SYN_START)

def test_validate_stale():
    df = synthetic()
    last = df["week_ending"].max()
    e.validate(df, SYN_START, last + pd.Timedelta(days=13))
    with pytest.raises(ValueError, match="stale"):
        e.validate(df, SYN_START, last + pd.Timedelta(days=14))

def test_http_error_hides_key(monkeypatch):
    secret = "SECRETKEY123"
    def fake_get(url, params=None, timeout=None):
        r = requests.Response()
        r.status_code = 403
        r.reason = "Forbidden"
        r.url = f"{url}?api_key={params['api_key']}"
        return r
    monkeypatch.setattr(e.requests, "get", fake_get)
    with pytest.raises(RuntimeError) as exc:
        e.get(e.params(), secret)
    assert "403" in str(exc.value)
    assert secret not in str(exc.value) and secret not in repr(exc.value)
    assert exc.value.__cause__ is None and exc.value.__suppress_context__
