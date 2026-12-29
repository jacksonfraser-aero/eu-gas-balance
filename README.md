# Gas Storage Forecasts, winter 2026-27: Europe and the US

[![tests](https://github.com/jacksonfraser-aero/eu-gas-balance/actions/workflows/tests.yml/badge.svg)](https://github.com/jacksonfraser-aero/eu-gas-balance/actions/workflows/tests.yml)

![End-March 2027 EU storage forecast](figures/forecast_fan.png)

In mid-December EU gas storage was much lower than at the same point in the last two years (table below), and on 22 December it held 622 TWh (54.9% full). Replaying 35 winters of weather from that point, adjusted to today's climate, my model puts end-of-March storage at a median of **15.3%** (1-in-10 cold: 6.3%, 1-in-10 mild: 22.5%), below 18.3%, the lowest end of March in 2018-2026 (set in 2018). In backtests the model over-draws by about 51 TWh on average; if that carries over, the median would be about 20%, just above the 2018 low. The [dashboard](https://jacksonfraser-aero.github.io/eu-gas-balance/) is updated when I push a refresh.

In the US, the lower 48 held 3655 Bcf on 18 December. The same approach on weekly data puts end of March 2027 at a median of **1686 Bcf**, which is about 140 Bcf below the five-year average level. Record LNG exports pull one way and the warmest US autumn in my weather data (which starts in 1991) pulls the other. With an honest backtest, the US model does not beat a five-year average withdrawal benchmark, and the [US section](#united-states) explains why.

The full write-up for Europe is in [NOTE.md](NOTE.md). How the project was run with agents, including what went wrong, is in [AGENT_LOG](AGENT_LOG.md).

## Results: Europe

### Why storage is low
| | 1 Oct | 16 Dec | Drawn down |
|---|---|---|---|
| 2024 | 94.3% | 77.5% | 16.8 pp |
| 2025 | 82.6% | 68.6% | 14.0 pp |
| **2026** | **72.0%** | **56.5%** | **15.5 pp** |

Europe started this winter lower than any year since 2017 rather than drawing down unusually fast. Weather from 1 October to 16 December was 11% colder than the 2017-25 average (by heating degree days), the second coldest start since 2017, and high LNG send-out helped cover the extra demand.

### What drives withdrawal
Daily EU net withdrawal (TWh/d), regressed on weather, calendar, storage fullness and LNG over winters 2017-18 to 2026-27 to date (in-sample R² 0.91, with a level for each winter):

| Driver | Effect |
|---|---|
| Heating degree day (today + yesterday) | +0.65 TWh/d per HDD |
| LNG send-out | -0.74 TWh/d per TWh/d |
| Storage fullness | +0.03 TWh/d per percentage point |
| Weekend / Christmas holiday | -1.7 / -2.1 TWh/d |

The LNG coefficient is negative and below 1 in size. The gas balance suggests about -1, since each extra unit of LNG should displace about a unit of storage withdrawal; a likely reason for the gap is that LNG arrives when it is cold and prices are high.

### How good the forecast is
Backtest on seven winters (2019-20 to 2025-26). Each winter the model is trained only on earlier winters, stands on 15 December, and forecasts total withdrawal to 31 March. Error in TWh equals error in end-March storage (11 TWh is about 1 point).

| Method | Knows about 16 Dec to 31 Mar | Mean absolute error, all 7 winters | Mean absolute error, 4 winters with a full five-year history | Mean error, all 7 winters |
|---|---|---|---|---|
| **Model, fair** | **nothing (normal weather, LNG held flat)** | **65 TWh** | **52 TWh** | **+51** |
| Model, LNG known | actual LNG | 56 TWh | 60 TWh | +46 |
| Model, weather known | actual weather | 73 TWh | 45 TWh | -11 |
| Model, perfect | actual weather and LNG | 42 TWh | 14 TWh | -16 |
| Average of prior winters | nothing | 90 TWh | 86 TWh | +16 |
| Persistence (early-winter rate) | nothing | 106 TWh | 70 TWh | -81 |

Over all seven winters the fair model beats averaging previous winters by about 27% and persistence by about 38%, but in the first three of them fewer than five earlier winters were available to average. On the four winters with a full five-year history (2022-23 to 2025-26), its error is 52 TWh against 86 for the five-year average and 70 for persistence. It beats the five-year average in all four winters but persistence in only two, and it over-draws in every one. Its biggest miss by far was 2021-22 (185 TWh too much withdrawal), when LNG jumped from 2.4 to 3.3 TWh/d after mid-December, the weather was milder than normal, and high prices cut demand.

### How much LNG matters
Holding the weather at its median, LNG send-out 0.5 TWh/d higher or lower (about 3 cargoes a week) moves end-March storage by ±34 TWh, about 3 points, which is about a third of the gap between the median and a 1-in-10 cold winter.

## United States

### Forecast
On 18 December 2026 the lower 48 held 3655 Bcf of working gas. Replaying 35 winters of weather from 1991, and adjusted to today's climate, the model puts storage at the end of March 2027 (week ending 26 March) at a median of **1686 Bcf** (1-in-10 cold: 1363, 1-in-10 mild: 2212), about 140 Bcf below the five-year average level of 1826. The backtest's average error is too unstable to correct for: it is +44 Bcf over 14 winters but +149 over the 11 comparable ones, driven by two very mild winters, so I report the median uncorrected.

Two things pull in opposite directions. The warmest US autumn in my weather data, which starts in 1991 (October heating degree days 35% below the 1991-2020 normal), left more gas in storage, while record LNG exports draw more every week. Each 1 Bcf/d of exports above the November to mid-December rate lowers the end of March storage by about 98 Bcf.

### Model
Weekly lower 48 net withdrawal (Bcf) over EIA weeks (Saturday to Friday), November to March, winters 2010-11 onward, with month effects and a level for each winter:

| Driver | Effect |
|---|---|
| Heating degree days (gas weighted, °C-days) | +3.07 Bcf/week per HDD |
| LNG exports | +7 Bcf/week per Bcf/d (imposed) |
| Thanksgiving, Christmas to New Year weeks | -27.5 Bcf/week |

R² 0.96 on withdrawal net of the imposed LNG effect, residual standard deviation 18.7 Bcf/week, in sample. The LNG is imposed rather than estimated: exports are demand, so 1 Bcf/d more is about 7 Bcf/week more drawn from storage before production can respond. This ignores gas used in liquefaction, so it is slightly low. Estimated freely it comes out at 1.17, probably because each winter's level absorbs the growth in exports along with the growth in production, and within a winter export drops coincide with extreme cold, when draws are largest. Exports are counted from February 2016; earlier exports were Alaskan or re-exports of imported LNG, and did not draw on lower 48 storage.

**Weather.** 23 cities in EIA's five storage regions, each standing for the states around it, weighted by those states' 2009 residential and commercial usage (EIA). The weights are fixed before the storage data starts, so they carry no information from the period being modelled. HDD is computed for each city in its local time and then averaged. October 2026 came out 35% below normal, against 33% in the American Gas Association's gas-customer-weighted figures.

Only the lower 48 total is modelled: EIA's regional figures before June 2015 are its own estimates, not reported data.

### How good is the forecast
Each winter the model stands on 15 December, uses only storage published by then (each week appears six days after it ends), is trained only on earlier winters, and forecasts total withdrawal to the end of March with normal weather. Mean absolute error, Bcf:

| Method | All 14 winters (2012-13 to 2025-26) | 11 winters with a full five-year history |
|---|---|---|
| Model, perfect (actual weather and LNG) | 180 | 198 |
| Model, weather known (actual weather, LNG held flat) | 197 | 220 |
| **Model, fair (normal weather)** | **312** | **304** |
| **Five-year average withdrawal** | **327** | **284** |

On comparable winters the model does not beat the five-year average withdrawal benchmark. It wins 7 of 11 winters, two of them by under 3 Bcf, but its misses in very mild winters are larger (2015-16: +983 Bcf; 2016-17: +662 Bcf). Given the actual weather alone, with LNG still held flat, it would beat the benchmark (220 against 284 Bcf), but even with actual weather and LNG it is 198 Bcf out on average over a 16-week horizon, so much of the remaining error is the model itself, most likely the missing production response. In Europe, on the four winters with a full five-year history, the same approach beats the five-year average by 39%. On those same four winters (2022-23 to 2025-26) the US model also wins, 196 against 270 Bcf, so the contrast with the 11-winter US result may reflect the sample rather than the market.

## Shipping module: tracking LNG cargoes from AIS

LNG is the supply input the forecast holds flat, so I wanted a direct count of cargoes. I tracked LNG carriers into the Baltic using Danish Maritime Authority AIS data (378 days across three winters, ships of 200 m or longer). This runs on historical daily files, not a live feed.

**Identifying LNG carriers without hand-labelling.** A Gaussian mixture model on ship shape and behaviour (length, beam, laden and ballast draught and the range between them, speed, days seen), with nine clusters chosen by BIC, picked out the LNG fleet (one cluster, plus a size rule on a second). An audit of 40 ships (after excluding one floating import terminal) found 22 LNG carriers in one cluster and 5 more in a second. I then added a size rule for the second cluster, which picks out all 27 with no false positives in the audit; because the rule was written after seeing the audit, that score is in-sample. The audit combined random samples from three of the nine clusters with eight ships I picked by name, so it shows the method works on the ships checked; it is not an estimate of the overall detection rate. Final fleet: 146 vessels.

**Counting cargoes.** A gate across the Danish straits records entries and exits; AIS draught separates laden from empty. Result: 295 passages, 133 laden imports (11 of them declared for Mukran in Germany, which the validation below leaves out) and 8 laden exports.

**Validation against terminal data (ALSI, Poland, Lithuania, Finland).**
| Winter | Ship-implied energy / terminal unloading |
|---|---|
| 2024-25 | 0.89 |
| 2025-26 | 1.08 |
| 2026-27 (to date) | 0.98 |

Of the 122 laden cargoes not declared for Mukran, 83 name a terminal in Poland, Lithuania or Finland; the other 39 have no recognisable destination and may match an unloading in any of the three. With a 3-day window, 80% match a terminal unloading. As a placebo, each winter's crossing dates are shifted together by a random number of days, which keeps the spacing between ships: shifted dates match 60% of the time (95% range 55 to 65%). For ships that declare a destination it is 84% against 57%. Terminals unload often, so even shifted dates match 37% within a single day. The real crossings beat the placebo at every window tested (1, 2, 3, 5 and 10 days); 3 days shows the largest gap, and by 10 days the margin is small (90% against 86%). Matching is rerun for each window, so the 10-day lag table printed by `validate_alsi.py` does not reproduce the 3-day rate, and its lags are not sailing times.

## How it was built
The two EIA loaders and the region refactor were written by coding agents, each working from a written brief within its own git worktree and branch, with no permission to edit existing tests or to commit. The weather weighting, the US model and the backtests I wrote, and every merge is mine. A read-only reviewer agent checks each pull request for lookahead bias, unit errors, double counting and train/test leakage, and GitHub Actions runs 53 offline tests on every pull request and every push to main. [AGENT_LOG.md](AGENT_LOG.md) records what went wrong in the agent-built and US work and how it was caught, including bugs in my own code.

## Decisions
- **Clustering instead of labelling.** Labelling hundreds of ships by hand was not practical.
- **Placebo test on the timing match.** Terminals unload often, so a high match rate could be luck. Shifting each winter's crossing dates together, rather than drawing random days, keeps the spacing between ships and gives a fair baseline.
- **Winter-specific levels.** European supply changed sharply in 2022, and US production and exports have both grown strongly since 2010. Giving each winter its own level lets the weather effect be estimated across regimes; the levels also absorb other shifts, such as the demand cuts of 2022, so they are not a clean measure of any one change.
- **Fair backtest.** The headline test uses only data dated up to 15 December, as currently published; it does not reproduce later revisions or, for Europe, the one-day publication lag. The perfect version (actual weather and LNG) is the ceiling. Knowing only one of the two can score worse than the fair version, because their errors partly cancel.
- **Trend-adjusted weather normals, and no further tuning.** A warming trend, refitted for each test winter on earlier winters only (-0.55 HDD/day per decade for this winter), adjusts the normals, and I did not tune anything else to a seven-winter sample. The US model uses the same method on US weather.
- **Validating the data, not just the code.** A refresh that moved the backtest led me to silent gaps in the API responses. I added per-year completeness checks rather than trusting a successful response, and reran everything on the complete data.
- **Imposing the US LNG effect.** The data could not identify it, for reasons that can be explained, so the physical value is used and the free estimate is reported alongside.
- **US weather weights fixed in 2009.** Weighting by gas use before the data starts avoids the lookahead that today's weights would introduce.
- **Benchmarks on comparable samples.** The US headline compares with the five-year average only where it really is a five-year average. On all winters, the model looked better than it is.

## Limitations
- **Both regions:** The forecast band shows weather uncertainty only. Model error (42 TWh in Europe and 180 Bcf in the US, even with perfect information) and LNG uncertainty come on top.
- **Europe:** the weather weights now use each country's storage capacity as at each date, and gaps in LNG send-out carry the last known value forward rather than interpolating towards a later one. Both lookaheads were found in review; fixing them moved the fair backtest error by under 2 TWh.
- **Europe:** The cold tail is not physical: the coldest replays end near 2.8%, and in reality prices, demand cuts and slower withdrawal from near-empty reservoirs would respond before storage got that low. Price is not in the model.
- **US:** the forecast assumes exports continue at their November to mid-December rate.
- **Shipping:** The shipping module covers only the Baltic, a small share of EU LNG, and is not yet fed into the forecast. Wider coverage needs global AIS.
- **Laden flag.** Each ship's laden threshold is the midpoint of its own draught range across the whole sample. Laden and ballast draughts are physical properties of the ship, so this is not a forecasting lookahead, but a live version would use each ship's registered design draught.
- Seven European and fourteen US backtest winters is a small sample.

## Next steps
1. **US:** forecast from every week of the winter, and test whether those forecasts predict moves in the Henry Hub futures curve, using only information available at the time and a trading rule fixed in advance.
2. Feed tracked cargoes into the European LNG assumption instead of holding it flat.
3. Model withdrawal capacity as a function of fullness, non-linearly.

## Data
| Source | Used for |
|---|---|
| [GIE AGSI+](https://agsi.gie.eu) | Daily storage, injection and withdrawal, 18 EU countries, from 2015 |
| [GIE ALSI](https://alsi.gie.eu) | Daily LNG terminal send-out and inventory, 12 EU countries, from 2017 |
| [EIA API](https://www.eia.gov/opendata/) | Weekly US working gas in storage (Lower 48 and five regions) from 2010; monthly US LNG exports (series N9133US2); 2009 state residential and commercial gas use |
| [Open-Meteo archive](https://open-meteo.com) | Daily temperature and wind from 1991: 15 European cities weighted by storage capacity, 23 US cities weighted by 2009 gas use |
| [Danish Maritime Authority AIS](http://aisdata.ais.dk) | Ship positions in Danish waters |

Data quality: GIE's APIs sometimes return a successful response with whole years or pages missing. My first download lost data this way, which I only found when a routine refresh moved the backtest. The loaders now request one year at a time, check that each year has all but at most three of its days, and retry up to four times before stopping with an error. The summed AGSI series is within 0.7% of GIE's published EU total, and daily storage changes match reported flows with a correlation of 0.98. Short gaps in ALSI send-out are filled forward and longer ones treated as zero after a week. The EIA loaders check for missing and duplicate weeks or months, check that the five regions add up to the Lower 48 within rounding, and never write partial data.

## Repository
| Path | What it does |
|---|---|
| `src/fetch_agsi.py`, `fetch_alsi.py`, `fetch_weather.py` | Download storage, LNG terminal and weather data |
| `src/fetch_eia.py`, `fetch_us_lng.py`, `us_weights.py` | US storage, LNG exports and weather weights from EIA |
| `src/regions.py` | Region settings |
| `src/dma_index.py`, `dma_pipeline.py` | List and stream-process daily AIS files |
| `src/vessel_register.py`, `cluster_vessels.py`, `audit_clusters.py`, `lng_fleet.py` | Build the vessel register, cluster, audit, final LNG fleet |
| `src/baltic_passages.py`, `validate_alsi.py` | Count Baltic LNG cargoes and validate against terminals |
| `src/demand_model.py` | Withdrawal model and backtest |
| `src/forecast.py`, `plot_forecast.py` | Weather-ensemble forecast and chart |
| `src/us_model.py` | US model, backtest and forecast |
| `src/export_web.py`, `export_ships.py` | Data for the dashboard |
| `src/clip_ships.py`, `make_clips.py` | Video clips |
| `src/run_all.py` | Refresh the European data and rerun the European forecast |
| `tests/` | 53 offline tests, including the Europe regression test and the US point-in-time rules |
| `briefs/`, `.claude/agents/reviewer.md`, `AGENT_LOG.md` | Agent briefs, the reviewer's instructions, and the log |
| `labels/` | Hand-made audit labels and exclusions, plus a generated register of large ships (`lng_labels.csv`, unlabelled) |

## Running it
```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
export AGSI_KEY=your_key   # free from agsi.gie.eu; also used for ALSI
export EIA_KEY=your_key    # free from eia.gov/opendata
.venv/bin/python src/run_all.py
.venv/bin/python src/fetch_eia.py
.venv/bin/python src/fetch_us_lng.py
.venv/bin/python src/fetch_weather.py --region us
.venv/bin/python src/us_model.py
.venv/bin/python -m pytest -q
```
The AIS pipeline is separate and slow (about 0.6 GB downloaded per day, processed and deleted): run `src/dma_index.py` once, then `src/dma_pipeline.py --start YYYY-MM-DD --end YYYY-MM-DD`.