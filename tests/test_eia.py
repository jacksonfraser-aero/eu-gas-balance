import json
import math
import sys
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "eia"
sys.path.insert(0, str(ROOT / "src"))

import fetch_eia as e

SAMPLE = json.loads((FIX / "sample.json").read_text())

def synthetic(weeks=3):
    parts = {"east": 800.0, "midwest": 950.0, "mountain": 250.0, "pacific": 280.0, "south_central": 1150.0}
    rows = []
    for i, d in enumerate(pd.date_range("2026-01-02", periods=weeks, freq="7D")):
        vals = {r: v - 10 * i for r, v in parts.items()}
        vals["lower48"] = sum(vals.values())
        rows += [{"week_ending": d, "region": r, "storage_bcf": v} for r, v in vals.items()]
    return e.process(pd.DataFrame(rows))

def test_conversion():
    assert math.isclose(e.TWH_PER_BCF, 1037 * 0.29307107 / 1000, rel_tol=1e-12)
    assert math.isclose(1000 * e.TWH_PER_BCF, 303.91470, rel_tol=1e-7)

def test_parse_sample():
    df = e.process(e.tidy(SAMPLE["response"]["data"]))
    assert list(df.columns) == e.COLUMNS
    assert df["week_ending"].nunique() == 4
    assert set(df["region"]) == set(e.SERIES.values())
    assert len(df) == 24
    e.validate(df)
    assert (df["storage_twh"] - df["storage_bcf"] * e.TWH_PER_BCF).abs().max() < 1e-9
    l48 = df[df["region"] == "lower48"].set_index("week_ending")["storage_bcf"]
    nw = df[df["region"] == "lower48"].set_index("week_ending")["net_withdrawal_bcf"]
    assert math.isnan(nw.iloc[0])
    assert nw.iloc[1] == l48.iloc[0] - l48.iloc[1]

def test_validate_passes_synthetic():
    e.validate(synthetic())

def test_validate_missing_week():
    df = synthetic()
    with pytest.raises(ValueError, match="missing weeks"):
        e.validate(df[df["week_ending"] != df["week_ending"].unique()[1]])

def test_validate_duplicate_week():
    df = synthetic()
    with pytest.raises(ValueError, match="duplicate"):
        e.validate(pd.concat([df, df.iloc[[0]]], ignore_index=True))

def test_validate_sum_mismatch():
    df = synthetic()
    df.loc[df.index[(df["region"] == "east")][1], "storage_bcf"] += 5
    with pytest.raises(ValueError, match="differ"):
        e.validate(df)
