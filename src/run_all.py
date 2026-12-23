import shutil
import subprocess
import sys
from pathlib import Path

from regions import EUROPE, from_args

ROOT = Path(__file__).resolve().parents[1]
MODEL_STEPS = ["demand_model.py", "forecast.py", "plot_forecast.py", "export_web.py"]


def main(region=EUROPE):
    steps = [(step, []) for step in region.fetch_steps]
    steps += [(step, ["--region", region.name]) for step in MODEL_STEPS]
    for step, args in steps:
        print(f"\n=== {step} ===", flush=True)
        subprocess.run([sys.executable, str(ROOT / "src" / step), *args], check=True)
    shutil.copy(region.figure, region.og_image)


if __name__ == "__main__":
    main(from_args())