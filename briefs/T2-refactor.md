# T2: region-agnostic refactor

## Goal
Move everything specific to Europe out of the model, forecast, plot, export and run scripts into a region definition, so a second region can be added later by adding a definition, not by editing those scripts. Europe must behave exactly as it does now.

## Allowed files
- src/demand_model.py, scr/forecast.py, src/plot_forecast.py, src/export_web.py, src/run_all.py
-new: src/regions.py

## Requirements
1. src/regions.py defines a region as a plain dataclass or dict: name, data paths, weather points and weights, HDD bade, winter start, and end dates, capacity source, and anything else currently hard coded for Europe. It defines europe only, do not add US.
2. The scripts take a region argument that defaults to Europe. 'python src/run_all.py' with no arguments must do exactly what it does now.
3. tests/snapshot.py uses these names and they must keep working unchanged, with the same meaning: demand_model.STORAGE, WEATHER, lng_daily, load, fit, backtest, design, winter_trend; forecast.W, END, calendar, run. Assinging to demand_model.STORAGE, WEATHER and lng_daily must still change what load() reads.
4. No change in behaviour or numbers. No new dependencies. No renamed or moved files. No other improvements, even ones you think are worthwhile: list them in your summary instead.

## Equivalence check
Before changing anything run 'python src/export_web.py' and copy web/data/model.json to /tmp/model_before.json. After your changes, run it again and diff against it. Any difference other than a generated timestamp must be explained in your summary. Restore web/data/ to its commited state when finished.

## Constraints
- Do not edit anything under tests/. Do not edit requirements.txt, README.md or any file not listed above.
- work only inside this worktree, except to use ~/code/personal/eu-gas-balance/.venv/bin/python. Do not read from or write to the main checkout.
- no comments or docstrings. Do not commit. I review and commit everything myself.

## Done when:
- 'pytest -q' passes with every existing test unchanged
- the model.json diff is empyt apart from timestamps
- your summary lists: what moved into regions.py, every changed signature, the diff result and anything you are unsure about or chose not to do.