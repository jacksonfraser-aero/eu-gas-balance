# Gas Storage Forecasts, winter 2026-27: Europe and the US

[![tests](https://github.com/jacksonfraser-aero/eu-gas-balance/actions/workflows/tests.yml/badge.svg)](https://github.com/jacksonfraser-aero/eu-gas-balance/actions/workflows/tests.yml)

![End-March 2027 EU storage forecast](figures/forecast_fan.png)

In mid-December EU gas storage was at its lowest for the time of year since at least 2017, and on 22 December it held 622 TWh (54.9% full). Replaying 35 winters of weather from that point, adjusted to today's climate, my model puts end-of-March storage at a median of **15.3%** (1-in-10 cold: 6.3%, 1-in-10 mild: 22.5%), below 18.3%, the lowest end of March in 2018-2026 (set in 2018). In backtests the model over-draws by about 51 TWh on average, mostly because the actual weather came in milder than my normals; if that carries over, the median would be about 20%, just above the 2018 low. The [dashboard](https://jacksonfraser-aero.github.io/eu-gas-balance/) is updated when I push a refresh.

In the US, the lower 48 held 3655 Bcf on 18 December. A similar model on weekly data puts end of March 2027 at a median of **1686 Bcf**, which is about 140 Bcf below the five-year average level. Higher LNG exports pull one way and the warmest US autumn in my weather data (which starts in 1991) pulls the other. In the backtest, the US model does not beat a five-year average withdrawal benchmark, and the [US section](#united-states) explains why.

If you came from the video, the ship tracking is [here](#shipping-module-tracking-lng-cargoes-from-ais).

The full write-up for Europe is in [NOTE.md](NOTE.md). How the project was run with agents, including what went wrong, is in [AGENT_LOG](AGENT_LOG.md).

## Results: Europe

### Why storage is low
| | 1 Oct | 1 Nov | 16 Dec | Fall from 1 Nov |
|---|---|---|---|---|
| 2021 | 74.9% | 77.1% | 59.2% | 17.9 pp |
| 2024 | 94.3% | 95.2% | 77.5% | 17.7 pp |
| 2025 | 82.6% | 82.8% | 68.6% | 14.2 pp |
| **2026** | **72.0%** | **74.6%** | **56.5%** | **18.1 pp** |

Storage ended last winter low, at 27.6% on 31 March, and refilling then ran into the loss of Qatari LNG: QatarEnergy stopped production in early March after the [Strait of Hormuz closed](https://www.spglobal.com/energy/en/news-research/latest-news/lng/052626-hormuz-reopening-unlikely-to-quickly-unwind-lng-supply-backlog-lawyers), and storage peaked at 75.0% on 27 October. Since 1 November it has fallen 18.1 points, more than last winter but close to 2021 and 2024, in weather from 1 October to 16 December that was 12% colder than the 2017-25 average (by heating degree days), the coldest start since 2017, just ahead of 2021. LNG send-out has averaged 4.37 TWh/d since 1 November, against 4.27 at this point last winter. The closest past winter is 2021-22, with similar storage levels, and it is the one the model got most wrong (below).

### What drives withdrawal
Daily EU net withdrawal (TWh/d), regressed on weather, calendar, storage fullness and LNG over winters 2017-18 to 2026-27 to date (in-sample R² 0.91, with a level for each winter and month effects):

| Driver | Effect |
|---|---|
| Heating degree day (base 15.5°C, today + yesterday) | +0.65 TWh/d per HDD |
| Wind (daily maximum) | -0.015 TWh/d per km/h |
| LNG send-out | -0.74 TWh/d per TWh/d |
| Storage fullness | +0.03 TWh/d per percentage point |
| Weekend / Christmas holiday | -1.7 / -2.1 TWh/d |

The LNG coefficient is negative and below 1 in size. The gas balance suggests about -1, since each extra unit of LNG should displace about a unit of storage withdrawal; a likely reason for the gap is that LNG arrives when it is cold and prices are high.

The table describes the fit over every winter so far. The forecast itself uses coefficients fitted only on winters before this one (2017-18 to 2025-26), with this winter's level estimated from its data so far, so the coefficients it uses differ slightly from these.

### How good the forecast is
Backtest on seven winters (2019-20 to 2025-26). Each winter the model is trained only on earlier winters, stands on 15 December, and forecasts total withdrawal to 31 March. Error in TWh equals error in end-March storage (11 TWh is about 1 point).

| Method | Knows about 16 Dec to 31 Mar | Mean absolute error, all 7 winters | Mean absolute error, 4 winters with a full five-year history | Mean error, all 7 winters |
|---|---|---|---|---|
| **Model, fair** | **nothing (normal weather, LNG held flat)** | **65 TWh** | **52 TWh** | **+51** |
| Model, LNG known | actual LNG | 56 TWh | 60 TWh | +46 |
| Model, weather known | actual weather | 73 TWh | 45 TWh | -11 |
| Model, perfect | actual weather and LNG | 42 TWh | 14 TWh | -16 |
| Average of prior winters | nothing | 90 TWh | 85 TWh | +16 |
| Persistence (early-winter rate) | nothing | 106 TWh | 69 TWh | -81 |

Over all seven winters the fair model beats averaging previous winters by about 27% and persistence by about 38%, but in the first three of them fewer than five earlier winters were available to average. On the four winters with a full five-year history (2022-23 to 2025-26), its error is 52 TWh against 85 for the five-year average and 69 for persistence. It beats the five-year average in all four winters but persistence in only two, and it over-draws in every one.

Most of the over-draw comes from the weather. Given the actual weather, the average error goes from +51 to -11 TWh: in six of the seven winters the actual weather gave less withdrawal than my adjusted normals did. Its biggest miss by far was 2021-22 (185 TWh too much withdrawal), when LNG jumped from 2.4 to 3.3 TWh/d after mid-December, the weather was milder than normal, and gas prices were at record levels, which the model leaves out. With actual weather and LNG the model missed 2019-20 by 171 TWh, when it had only two earlier winters to train on; without that winter the perfect version's 42 TWh average would be 21.

### How much LNG matters
Holding the weather at its median, LNG send-out 0.5 TWh/d higher or lower (about 3 cargoes a week) moves end-March storage by ±34 TWh, about 3 points, which is about a third of the gap between the median and a 1-in-10 cold winter.

## United States

### Forecast
On 18 December 2026 the lower 48 held 3655 Bcf of working gas. Replaying 35 winters of weather from 1991, and adjusted to today's climate, the model puts storage at the end of March 2027 (week ending 26 March) at a median of **1686 Bcf** (1-in-10 cold: 1363, 1-in-10 mild: 2212), about 140 Bcf below the five-year average level of 1826. The backtest's average error is too unstable to correct for: it is +44 Bcf over 14 winters but +149 over the 11 comparable ones, driven by two very mild winters, so I report the median uncorrected.

Two things pull in opposite directions. The warmest US autumn in my weather data, which starts in 1991 (October and November heating degree days 27% below the 1991-2020 average), left more gas in storage, while LNG exports higher than last winter draw more every week. Each 1 Bcf/d of exports above the November to mid-December rate lowers the end of March storage by about 98 Bcf.

### Model
Weekly lower 48 net withdrawal (Bcf) over EIA weeks (Saturday to Friday), November to March, winters 2010-11 onward, with month effects and a level for each winter:

| Driver | Effect |
|---|---|
| Heating degree days (gas weighted, °C-days, base 18.3°C) | +3.07 Bcf/week per HDD |
| LNG exports | +7 Bcf/week per Bcf/d (imposed) |
| Thanksgiving, Christmas to New Year weeks | -27.5 Bcf/week |

R² 0.96 on withdrawal net of the imposed LNG effect, residual standard deviation 18.7 Bcf/week, in sample. The LNG is imposed rather than estimated: exports are demand, so 1 Bcf/d more is about 7 Bcf/week more drawn from storage before production can respond. This ignores gas used in liquefaction, so it is slightly low. Estimated freely it comes out at 1.17, probably because each winter's level absorbs the growth in exports along with the growth in production, and within a winter export drops coincide with extreme cold, when draws are largest. Exports are counted from February 2016; earlier exports were Alaskan or re-exports of imported LNG, and did not draw on lower 48 storage. Unlike the European model, there is no wind or fullness term.

**Weather.** 23 cities in EIA's five storage regions, each standing for the states around it, weighted by those states' 2009 residential and commercial usage (EIA). The weights are fixed before the storage data starts, so they carry no information from the period being modelled. HDD is computed for each city in its local time and then averaged; in Europe, by contrast, HDD is taken from the weighted average temperature. October 2026 came out 35% below normal, against 33% in the American Gas Association's gas-customer-weighted figures.

Only the lower 48 total is modelled: EIA's regional figures before June 2015 are its own estimates, not reported data.

### How good is the forecast
Each winter the model stands on 15 December, uses only weeks that had been published by then (each week appears six days after it ends), in today's revised version, is trained only on earlier winters, and forecasts total withdrawal to the end of March with normal weather. Mean absolute error, Bcf:

| Method | All 14 winters (2012-13 to 2025-26) | 11 winters with a full five-year history |
|---|---|---|
| Model, perfect (actual weather and LNG) | 180 | 198 |
| Model, weather known (actual weather, LNG held flat) | 197 | 220 |
| **Model, fair (normal weather)** | **312** | **304** |
| **Five-year average withdrawal** | **327** | **284** |

On comparable winters the model does not beat the five-year average withdrawal benchmark. It wins 7 of 11 winters, two of them by under 3 Bcf, but its misses in very mild winters are larger (2015-16: +983 Bcf; 2016-17: +662 Bcf). Given the actual weather alone, with LNG still held flat, it would beat the benchmark (220 against 284 Bcf), but even with actual weather and LNG it is 198 Bcf out on average over a 16-week horizon, so much of the remaining error is the model itself, most likely the missing production response. In Europe, on the four winters with a full five-year history, the fair model beats the five-year average by 39%. On those same four winters (2022-23 to 2025-26) the US model also wins, 196 against 270 Bcf, so the contrast with the 11-winter US result may reflect the sample rather than the market.

## Shipping module: tracking LNG cargoes from AIS

![LNG carriers crossing into the Baltic](figures/ships.png)

I built this part first. I tracked LNG carriers into the Baltic using Danish Maritime Authority AIS data (378 days from November 2024 to 15 December 2026, ships of 200 m or longer). This runs on historical daily files, not a live feed. The storage forecast holds LNG flat, so feeding these counts into it is a next step.

**Identifying LNG carriers.** I first dropped ships whose AIS type is cargo, passenger, pleasure, fishing or tug, so an LNG carrier broadcasting the wrong type would be missed. A Gaussian mixture model on ship shape and behaviour (length, beam, laden and ballast draught and the range between them, speed, days seen), with nine clusters chosen by BIC, picked out the LNG fleet (one cluster, plus a size rule on a second). I labelled 40 ships by hand: 29 drawn at random from three of the nine clusters, 7 more I picked by name, and 4 more from the mixed cluster, one of them a floating import terminal. They contain 22 LNG carriers in one cluster and 5 more in a second. Together, the first cluster and the size rule on the second pick out all 27 with no false positives, but because the rule was written after seeing the audit, that score is in-sample. The audit shows the method works on the ships checked; it is not an estimate of the overall detection rate. The floating terminal is excluded by its MMSI, and the final fleet is 146 vessels.

**Counting cargoes.** A gate across the Danish straits records entries and exits; AIS draught separates laden from empty, using the midpoint of each ship's own draught range. Result: 295 passages, 133 laden imports (11 of them declared for Mukran in Germany, which the validation below leaves out) and 8 laden exports.

**Validation against terminal data (ALSI, Poland, Lithuania, Finland).** ALSI does not report unloadings, so I count one when a terminal's daily stock change plus its send-out goes above 300 GWh. Each cargo is an estimate: tank size from the ship's length, 95% full, at 6.6 MWh per cubic metre. The 6.6 comes from ALSI's own inventory data, so the two sides of this table are not fully independent.
| Winter | Ship-implied energy / terminal unloading |
|---|---|
| 2024-25 | 0.89 |
| 2025-26 | 1.08 |
| 2026-27 (to 15 December) | 0.98 |

Of the 122 laden cargoes not declared for Mukran, 83 name a terminal in Poland, Lithuania or Finland; the other 39 have no recognisable destination and may match an unloading in any of the three. With a 3-day window, 80% match a terminal unloading. As a placebo, each winter's crossing dates are shifted together by a random number of days, which keeps the spacing between ships: shifted dates match 60% of the time (95% range 55 to 65%). For ships that declare a destination it is 84% against 57%. Terminals unload often, so even shifted dates match 37% within a single day. The real crossings beat the placebo at every window tested (1, 2, 3, 5 and 10 days); 3 days shows the largest gap, and by 10 days the margin is small (90% against 86%). Matching is rerun for each window, so the 10-day lag table printed by `validate_alsi.py` does not reproduce the 3-day rate, and its lags are not sailing times.

## How it was built
The two EIA loaders and the region refactor were written by coding agents, each working from a written brief within its own git worktree and branch, and told not to edit existing tests or to commit. Every merge is mine. I don't write HTML, CSS or JavaScript, so the dashboard in `web/` was written with a coding assistant: I decided what it shows and checked its numbers against the model outputs. A read-only reviewer agent checked pull requests #1 to #5 for lookahead bias, unit errors, double counting and train/test leakage, and GitHub Actions runs 67 offline tests on every pull request and every push to main. The fixes on 28 and 29 December went straight to main without a pull request; the later rounds went through pull requests. [AGENT_LOG.md](AGENT_LOG.md) records what went wrong in the agent-built and US work and how it was caught, including bugs in my own code.

## Decisions
- **Clustering instead of labelling.** Labelling hundreds of ships by hand was not practical, so I labelled a small audit instead.
- **Placebo test on the timing match.** Terminals unload often, so a high match rate could be luck. Shifting each winter's crossing dates together, rather than drawing random days, keeps the spacing between ships and gives a fair baseline.
- **Winter-specific levels.** European supply changed sharply in 2022, and US production and exports have both grown strongly since 2010. Giving each winter its own level lets the weather effect be estimated across regimes; the levels also absorb other shifts, such as the demand cuts of 2022, so they are not a clean measure of any one change.
- **Fair backtest.** Each backtest winter uses only data dated up to 15 December, in the version published today; it does not reproduce later revisions or publication lags (about a day for European storage, and my weather loader stops six days before today). The perfect version (actual weather and LNG) has the lowest average error. Knowing only one of the two can score worse than the fair version, because their errors partly cancel.
- **Trend-adjusted weather normals.** A warming trend, refitted for each test winter on earlier winters only (-0.55 HDD/day per decade for this winter), adjusts the normals. I chose the LNG term, the 15-year window for the normals and the trend with the backtest in front of me (the trend cut the fair error from 76 to 60 TWh on the data I had then), so the backtest is not out of sample on the model's specification. The US model uses the same method on US weather.
- **Removing two lookaheads.** The reviewer agent found that the European weather weights used today's storage capacities across all of history, and that gaps in LNG send-out were interpolated towards a later value. Weights now use each date's capacities and gaps carry the last known value forward; fixing both moved the fair backtest error by under 2 TWh.
- **Checking the data.** A refresh that moved the backtest led me to silent gaps in the API responses. I added completeness checks rather than trusting a successful response, and reran everything on the complete data.
- **Imposing the US LNG effect.** The data could not identify it, for reasons that can be explained, so the physical value is used and the free estimate is reported alongside.
- **US weather weights fixed in 2009.** Weighting by gas use before the storage data starts avoids the lookahead that today's weights would introduce.
- **Benchmarks on comparable samples.** The US headline compares with the five-year average only where it really is a five-year average. On all winters, the model looked better than it is.

## Limitations
- **Both regions:** the forecast band shows weather uncertainty only. Model error (42 TWh in Europe and 180 Bcf in the US, even with perfect information) and LNG uncertainty come on top.
- **Both regions:** the backtest uses one normal winter (a 15-year average plus the trend), but the forecast replays 35 winters. The backtest bias may not carry over exactly, and I haven't tested whether the 1-in-10 band is the right width.
- **Europe:** taking each of the last seven winters' actual draws off this year's level on 15 December gives an end of March between about 8% and 28%, and three of the seven end above my 1-in-10 mild figure, so the band is probably too narrow.
- **Europe:** the forecast holds LNG flat, but the EU ban on Russian LNG under long-term contracts [starts on 1 January 2027](https://www.spglobal.com/energy/en/news-research/latest-news/lng/012626-eu-finalizes-ban-on-russian-gas-lng-by-2027), inside the forecast window.
- **Europe:** the cold tail is not physical: the coldest replay ends at 2.8%, and in reality prices, demand cuts and slower withdrawal from near-empty reservoirs would respond before storage got that low. Price is not in the model.
- **US:** the forecast assumes exports continue at their November to mid-December rate.
- **Shipping:** the module covers only the Baltic, a small share of EU LNG, and is not yet fed into the forecast. Wider coverage needs global AIS.
- **Clustering:** draught range is the difference of two other features, so BIC counts too many parameters per cluster and nine clusters may be too few. The cluster numbers in `lng_fleet.py` are fixed, so a rerun of the clustering stops with an error if the fleet no longer matches the audit.
- **Laden flag:** each ship's laden threshold is the midpoint of its own draught range across the whole sample. Laden and ballast draughts are physical properties of the ship, so this is not a forecasting lookahead, but a live version would use each ship's registered design draught.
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
| [Natural Earth](https://www.naturalearthdata.com) | Coastline for the video (`data/raw/natural_earth/ne_10m_land.geojson`) |

Data quality: GIE's APIs sometimes return a successful response with whole years or pages missing. My first download lost data this way, which I only found when a routine refresh moved the backtest. The loaders now request one year at a time, check that each year has all but at most three of its days, and try up to four times before stopping with an error. The AGSI loader also stops if any of the 18 countries is missing on any day from November 2017, and drops a final day that not every country has reported yet. On 15 December 2026 the summed AGSI series was within 0.7% of GIE's published EU total, and daily storage changes match reported flows with a correlation of 0.98. Short gaps in ALSI send-out are filled forward and longer ones treated as zero after a week. The EIA loaders check for missing and duplicate weeks or months, check that the five regions add up to the Lower 48 within rounding, and never write partial data.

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
| `web/` | The dashboard (GitHub Pages) |
| `tests/` | 67 offline tests, including the Europe regression test, point-in-time rules for both models and the ship tracking |
| `briefs/`, `.claude/agents/reviewer.md`, `AGENT_LOG.md` | Agent briefs, the reviewer's instructions, and the log |
| `labels/` | Hand-made audit labels and the floating terminal exclusion |

## Running it
```bash
python3.14 -m venv .venv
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
The AIS pipeline is separate and slow (about 0.6 GB downloaded per day, processed and deleted). The data covers 1 November 2024 to 31 March 2025, 1 November 2025 to 31 March 2026, and 1 October to 15 December 2026:
```bash
.venv/bin/python src/dma_index.py
.venv/bin/python src/dma_pipeline.py --start 2024-11-01 --end 2025-03-31
.venv/bin/python src/dma_pipeline.py --start 2025-11-01 --end 2026-03-31
.venv/bin/python src/dma_pipeline.py --start 2026-10-01 --end 2026-12-15
.venv/bin/python src/vessel_register.py
.venv/bin/python src/cluster_vessels.py
.venv/bin/python src/lng_fleet.py
.venv/bin/python src/baltic_passages.py
.venv/bin/python src/validate_alsi.py
.venv/bin/python src/export_ships.py
```
`audit_clusters.py` is the labelling tool used for the audit and does not need rerunning.