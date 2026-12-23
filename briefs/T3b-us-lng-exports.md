# T3b: US LNG exports loader (monthly, EIA)

## Goal
Monthly total US LNG exports from the EIA API v2, January 2010 to the latest month, as volumes and daily rates in Bcf and TWh.

## Outputs
- data/raw/eia/lng_exports_monthly.csv: the series as returned.
- data/processed/us_lng_exports_monthly.csv with columns: month (first day of month), exports_mmcf, exports_bcf, bcf_per_day, twh_per_day.

## Requirements
1. Find the series through the API (facets and series descriptions), not from memory. Use total US LNG exports, not pipeline exports, and not a breakdown by country or port that would need summing. State the series identifier, its unit and its frequency in your summary.
2. Convert with TWH_PER_BCF imported from src/fetch_eia.py. Daily rates divide by the actual number of days in each month.
3. Read the key from the EIA_KEY environment variable. No exception or printed output may contain the key, including connection errors: follow how src/fetch_eia.py handles this.
4. Validation, raising before anything is written: no duplicate months, no missing months, first month is 2010-01, latest month no more than 6 months before today (EIA monthly data lags about 2 to 3 months), and bcf_per_day between 0 and 30 for every month. Never write partial data.
5. Print the latest month and its Bcf/d.

## Tests
Offline only, with a small real API response saved in tests/fixtures/eia_lng/ with nothing key-related in it. Test: parsing, the conversion and days-in-month arithmetic (including February in a leap year), each validation failure, and that an HTTP error does not contain the key.

## Allowed files
- new: src/fetch_us_lng.py, tests/test_us_lng.py, tests/fixtures/eia_lng/*

## Constraints
- Do not edit any existing file, including src/fetch_eia.py and requirements.txt. If reusing code from fetch_eia.py needs a change to it, stop and tell me instead.
- Work only inside this worktree, except to use ~/code/personal/eu-gas-balance/.venv/bin/python. Do not read from or write to the main checkout.
- No comments or docstrings. Do not commit. I review and commit myself.

## Done when
- 'pytest -q' passes, including every existing test unchanged.
- The script prints the latest month.
- Your summary lists files, the series identifier and unit, the latest value, where you departed from this brief, and anything you were unsure about.