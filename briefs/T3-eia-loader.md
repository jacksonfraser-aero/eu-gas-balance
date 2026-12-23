# T3: EIA Weekly US Storage Loader

## Goal
Write src/fetch_eia.py, which downloads EIA weekly working gas in underground storage for lower 48 total and the five storage regions (east, midwest, mountain, pacific, south central), from 2010 to the latest week, using EIA API v2. The API key is in the environment variable EIA_KEY.

## Outputs
- data/raw/eia/storage_weekly.csv: one row per week and region.
- data/processed/us_storage_weekly.csv with columns: week_ending, region, storage_bcf, storage_twh, net_withdrawal_bcf, net_withdrawal_twh. Net withdrawal is the previous week's storage minus this week's, so a draw is positive.

## Requirements
1. Find the correct series or facets through the API itself. Do not guess identifiers. Report the exact ones used.
2. Define the Bcf to TWh conversions as a named constant, built from a stated heat content (Btu per cubic foot) and 1 Btu = 0.29307107 Wh. Report the heat content value and its EIA source in your final summary.
3. Retry on timeouts, connection errors, HTTP 429 and 5xx, following the pattern of get() in src/fetch_agsi.py
4. Validate before writing, no duplicate weeks, no missing weeks, and the five regions sum to the lower 48 total within 1 Bcf for every week. Raise an error if any check fails. Never write partial data. 
5. Print the latest week: date, lower 48 storage, in Bcf and TWh, and net withdrawal

## Tests: test/test_eia.py
Tests must run offline, save a small real API response as tests/fixtures/eia/sample.json and test against it:
- the unit conversion (known Bcf value gives the expected TWh)
- parsing the sample into the processed format
- the validation raising on synthetic data with a missing week, a duplicate week and regions not summing to the total

## Constraints
- You may only create: src/fetch_eia.py, tests/test_eia.py, tests/fixtures/eia/*
- Do not edit any existing file, including requißrements.txt and anything else in tests/
- No comments or docstrings in the code, match the style of src/fetch_agsi.py
- Do not commit, I review and commit myself.

## complete if:
- .venv/bin.python -m pytest -q passes, including the existing EU regression tests unchanged.
- The script runs and prints the latest week
- your final summary lists: files created, series identifiers, conversion factor and its source, and anything you were unsure about.