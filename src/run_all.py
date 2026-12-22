import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = ["fetch_agsi.py", "fetch_alsi.py", "fetch_weather.py", "demand_model.py",
         "forecast.py", "plot_forecast.py", "export_web.py"]


def main():
    for step in STEPS:
        print(f"\n=== {step} ===", flush=True)
        subprocess.run([sys.executable, str(ROOT / "src" / step)], check=True)
    shutil.copy(ROOT / "figures" / "forecast_fan.png", ROOT / "web" / "og.png")


if __name__ == "__main__":
    main()