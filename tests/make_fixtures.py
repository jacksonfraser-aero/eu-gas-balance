import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "tests"))

import demand_model as m

FIX = ROOT / "tests" / "fixtures" / "europe"

def main():
    FIX.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "data" / "processed" / "eu_storage_daily.csv", FIX / "storage.csv")
    shutil.copy(ROOT / "data" / "processed" / "weather_eu_daily.csv", FIX / "weather.csv")
    m.lng_daily().rename("lng").rename_axis("day").to_csv(FIX / "lng.csv")

    from snapshot import snapshot
    snap = snapshot()
    (FIX / "baseline.json").write_text(json.dumps(snap, indent=2))

    cap = 1132.36
    print(f"as of {snap['as_of']}")
    print(f"median end-March {snap['end_twh']['p50']:.0f} TWh, P10 {snap['end_twh']['p10']:.0f}, P90 {snap['end_twh']['p90']:.0f}")
    print("backtest MAE:", {k: round(v, 1) for k, v in snap["backtest_mae"].items()})
    print(f"lng coefficient {snap['beta']['lng']:.4f}")


if __name__ == "__main__":
    main()