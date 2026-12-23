import json
import math
import sys
import traceback
from pathlib import Path

import pandas as pd
import pytest
import requests

ROOT = Path(__file__).resolve().parents[1]
FIX = ROOT / "tests" / "fixtures" / "eia_lng"
sys.path.insert(0, str(ROOT / "src"))

import fetch_eia
import fetch_us_lng as u

SAMPLE = json.loads((FIX / "sample.json").read_text())
SAMPLE_START = "2023-12"
SECRET = "SECRETKEY123"

def rows(start="2010-01", months=6, value=60000):
    return [{"period": str(p), "series": u.SERIES, "units": u.UNIT, "value": str(value)}
            for p in pd.period_range(start, periods=months, freq="M")]

def table(*args, **kwargs):
    return u.process(pd.DataFrame(rows(*args, **kwargs)))

def test_parse_sample():
    df = u.process(pd.DataFrame(SAMPLE["response"]["data"]))
    assert list(df.columns) == u.COLUMNS
    assert list(df["month"].dt.strftime("%Y-%m-%d")) == ["2023-12-01", "2024-01-01", "2024-02-01", "2024-03-01"]
    u.validate(df, SAMPLE_START, "2024-06-15")

def test_sample_leap_february():
    df = u.process(pd.DataFrame(SAMPLE["response"]["data"])).set_index("month")
    feb = df.loc["2024-02-01"]
    assert feb["exports_mmcf"] == 359563
    assert math.isclose(feb["exports_bcf"], 359.563, rel_tol=1e-12)
    assert math.isclose(feb["bcf_per_day"], 359.563 / 29, rel_tol=1e-12)
    assert math.isclose(feb["twh_per_day"], 359.563 / 29 * 0.3039147, rel_tol=1e-6)

def test_days_in_month():
    df = table("2023-01", 4, 84000)
    for got, days in zip(df["bcf_per_day"], (31, 28, 31, 30)):
        assert math.isclose(got, 84 / days, rel_tol=1e-12)

def test_conversion_is_shared():
    assert u.TWH_PER_BCF is fetch_eia.TWH_PER_BCF

def test_process_sorts():
    df = u.process(pd.DataFrame(rows()[::-1]))
    assert df["month"].is_monotonic_increasing

@pytest.mark.parametrize("field,value", [("series", "N9132US2"), ("units", "BCF")])
def test_unexpected_series_or_unit(field, value):
    r = rows()
    r[1][field] = value
    with pytest.raises(ValueError, match="unexpected series or unit"):
        u.process(pd.DataFrame(r))

def test_validate_duplicate_month():
    df = table()
    with pytest.raises(ValueError, match="duplicate months.*2010-02"):
        u.validate(pd.concat([df, df.iloc[[1]]], ignore_index=True))

def test_validate_missing_month():
    with pytest.raises(ValueError, match="missing months.*2010-03"):
        u.validate(table().drop(index=2))

@pytest.mark.parametrize("value", [None, "w"])
def test_validate_missing_value(value):
    r = rows()
    r[2]["value"] = value
    with pytest.raises(ValueError, match="missing values.*2010-03"):
        u.validate(u.process(pd.DataFrame(r)))

@pytest.mark.parametrize("start", ["2009-12", "2010-02"])
def test_validate_first_month(start):
    with pytest.raises(ValueError, match="wrong first month"):
        u.validate(table(start))

def test_validate_stale():
    df = table(months=6)
    u.validate(df, today="2010-12-31")
    with pytest.raises(ValueError, match="stale"):
        u.validate(df, today="2011-01-01")

@pytest.mark.parametrize("rate", [0, 30])
def test_validate_range_limits_pass(rate):
    u.validate(table(months=1, value=rate * 31 * 1000))

@pytest.mark.parametrize("value", [-1, 30 * 31 * 1000 + 1])
def test_validate_range_raises(value):
    with pytest.raises(ValueError, match="outside 0 to 30"):
        u.validate(table(months=1, value=value))

def respond(monkeypatch, data, total=None):
    r = requests.Response()
    r.status_code = 200
    r._content = json.dumps({"response": {"total": str(len(data) if total is None else total), "data": data}}).encode()
    monkeypatch.setattr(u.requests, "get", lambda *a, **k: r)

@pytest.fixture
def paths(monkeypatch, tmp_path):
    monkeypatch.setattr(u, "RAW", tmp_path / "raw" / "raw.csv")
    monkeypatch.setattr(u, "OUT", tmp_path / "processed" / "out.csv")
    return tmp_path

def test_run_writes_and_prints(monkeypatch, paths, capsys):
    respond(monkeypatch, rows())
    u.run(SECRET, "2010-09-15")
    assert sorted(p.name for p in paths.rglob("*") if p.is_file()) == ["out.csv", "raw.csv"]
    assert list(pd.read_csv(u.OUT).columns) == u.COLUMNS
    assert pd.read_csv(u.OUT)["month"].iloc[0] == "2010-01-01"
    assert list(pd.read_csv(u.RAW).columns) == list(rows()[0])
    out = capsys.readouterr().out
    assert "2010-06: 2.00 Bcf/d" in out and SECRET not in out

def test_failed_validation_writes_nothing(monkeypatch, paths):
    respond(monkeypatch, rows())
    with pytest.raises(ValueError, match="stale"):
        u.run(SECRET, "2011-06-15")
    assert not [p for p in paths.rglob("*") if p.is_file()]

@pytest.mark.parametrize("data,total", [(rows(), 7), ([], 0)])
def test_incomplete_response_raises(monkeypatch, data, total):
    respond(monkeypatch, data, total)
    with pytest.raises(RuntimeError, match="API reported"):
        u.fetch(SECRET)

@pytest.mark.parametrize("failure,expected,calls", [
    (403, "HTTP 403", 1), (500, "HTTP 500", 4), (429, "HTTP 429", 4), ("connection", "ConnectionError", 4),
    ("other", "InvalidURL", 1)])
def test_request_errors_hide_key(monkeypatch, capsys, failure, expected, calls):
    seen = []
    def fake_get(url, params=None, timeout=None):
        full = f"{url}?api_key={params['api_key']}"
        seen.append(full)
        if failure == "connection":
            raise requests.exceptions.ConnectionError(f"Max retries exceeded with url: {full}")
        if failure == "other":
            raise requests.exceptions.InvalidURL(full)
        r = requests.Response()
        r.status_code = failure
        r.url = full
        return r
    monkeypatch.setattr(u.requests, "get", fake_get)
    monkeypatch.setattr(u.time, "sleep", lambda s: None)
    with pytest.raises(RuntimeError, match=expected) as exc:
        u.get(u.params(), SECRET)
    assert len(seen) == calls and SECRET in seen[0]
    assert exc.value.__cause__ is None and exc.value.__context__ is None
    assert SECRET not in "".join(traceback.format_exception(exc.value))
    printed = capsys.readouterr()
    assert SECRET not in printed.out + printed.err
