import json
import math

import pytest

from snapshot import FIX, snapshot

BASE = json.loads((FIX / "baseline.json").read_text())

def close(a, b):
    return math.isclose(a, b, rel_tol=1e-7, abs_tol=1e-9)

@pytest.fixture(scope="module")
def snap():
    return snapshot()

def test_as_of(snap):
    assert snap["as_of"] == BASE["as_of"]

def test_coefficients(snap):
    assert snap["beta"].keys() == BASE["beta"].keys()
    for k, v in BASE["beta"].items():
        assert close(snap["beta"][k], v), k
    assert close(snap["level"], BASE["level"])

def test_backtest(snap):
    for k, v in BASE["backtest_mae"].items():
        assert close(snap["backtest_mae"][k], v), k

def test_forecast(snap):
    for k, v in BASE["end_twh"].items():
        assert close(snap["end_twh"][k], v), k 
