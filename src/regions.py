import argparse
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
WEB = ROOT / "web"


@dataclass(frozen=True)
class Region:
    name: str
    label: str
    storage: Path
    weather: Path
    lng_dir: Path
    capacity_dir: Path
    capacity_column: str
    backtest: Path
    forecast_end: Path
    forecast_paths: Path
    figure: Path
    og_image: Path
    model_json: Path
    forecast_log: Path
    fetch_steps: tuple
    weather_points: dict
    min_weight: float
    hdd_base: float
    season_start: tuple
    winter_start: tuple
    early_end: tuple
    winter_end: tuple
    month_effects: tuple
    holidays: tuple
    first_winter: int
    first_weather_year: int
    first_history_year: int
    lng_shocks: tuple
    lng_note: str


EUROPE = Region(
    name="europe",
    label="EU",
    storage=PROCESSED / "eu_storage_daily.csv",
    weather=PROCESSED / "weather_eu_daily.csv",
    lng_dir=RAW / "alsi",
    capacity_dir=RAW / "agsi",
    capacity_column="capacity_twh",
    backtest=PROCESSED / "demand_backtest.csv",
    forecast_end=PROCESSED / "forecast_end_march.csv",
    forecast_paths=PROCESSED / "forecast_paths.csv",
    figure=ROOT / "figures" / "forecast_fan.png",
    og_image=WEB / "og.png",
    model_json=WEB / "data" / "model.json",
    forecast_log=WEB / "data" / "forecast_log.csv",
    fetch_steps=("fetch_agsi.py", "fetch_alsi.py", "fetch_weather.py"),
    weather_points={
        "AT": [("vienna", 48.21, 16.37)],
        "BE": [("brussels", 50.85, 4.35)],
        "BG": [("sofia", 42.70, 23.32)],
        "HR": [("zagreb", 45.81, 15.98)],
        "CZ": [("prague", 50.08, 14.44)],
        "DK": [("copenhagen", 55.68, 12.57)],
        "FR": [("paris", 48.86, 2.35), ("lyon", 45.76, 4.84)],
        "DE": [("berlin", 52.52, 13.40), ("dusseldorf", 51.23, 6.78)],
        "HU": [("budapest", 47.50, 19.04)],
        "IT": [("milan", 45.46, 9.19), ("rome", 41.90, 12.50)],
        "LV": [("riga", 56.95, 24.11)],
        "NL": [("amsterdam", 52.37, 4.90)],
        "PL": [("warsaw", 52.23, 21.01)],
        "PT": [("lisbon", 38.72, -9.14)],
        "RO": [("bucharest", 44.43, 26.10)],
        "SK": [("bratislava", 48.15, 17.11)],
        "ES": [("madrid", 40.42, -3.70)],
        "SE": [("malmo", 55.60, 13.00)],
    },
    min_weight=0.02,
    hdd_base=15.5,
    season_start=(10, 1),
    winter_start=(11, 1),
    early_end=(12, 15),
    winter_end=(3, 31),
    month_effects=(12, 1, 2, 3),
    holidays=((12, 24), (1, 1)),
    first_winter=2017,
    first_weather_year=1991,
    first_history_year=2018,
    lng_shocks=(-0.5, 0.5),
    lng_note="LNG of 0.5 TWh/d more or less (about 3 cargoes a week) moves the end point by about 3 points.",
)

REGIONS = {EUROPE.name: EUROPE}


def month_day(md):
    return md[0] * 100 + md[1]


def from_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--region", choices=sorted(REGIONS), default=EUROPE.name)
    return REGIONS[parser.parse_args().region]
