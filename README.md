# EU gas balance: winter 2026-27 storage forecast

![End-March 2027 EU storage forecast](figures/forecast_fan.png)

EU gas storage stood at 650 TWh (57.4% full) on 13 December 2026, the lowest mid-December level since at least 2017. Replaying 35 winters of weather, adjusted to today's climate, my model puts end-of-March storage at a median of **13.9%** (1-in-10 cold: 3.5%, 1-in-10 mild: 20.4%), below the previous low of 18.7% in 2018 in most weather years. Allowing for the model's backtest bias, the median is more likely 17 to 18%: still a record low.

The full write-up is in [NOTE.md](NOTE.md).

## Results

### Why storage is low
| | 1 Oct | 13 Dec | Drawn down |
|---|---|---|---|
| 2024 | 94.3% | 78.8% | 15.5 pp |
| 2025 | 82.6% | 70.0% | 12.5 pp |
| **2026** | **72.0%** | **57.4%** | **14.6 pp** |

Europe started this winter low rather than drawing down unusually fast. Weather since 1 October has been 13% colder than the 2017-25 average (by heating degree days), and record LNG send-out of 4.37 TWh/d absorbed the extra demand.

### What drives withdrawal
Daily EU net withdrawal (TWh/d), regressed on weather, calendar, storage fullness and LNG over winters 2017-18 to 2025-26 (R² 0.90):

| Driver | Effect |
|---|---|
| Heating degree day (today + yesterday) | +0.63 TWh/d per HDD |
| LNG send-out | -0.72 TWh/d per TWh/d |
| Storage fullness | +0.03 TWh/d per percentage point |
| Weekend / Christmas holiday | -1.6 / -2.1 TWh/d |

The LNG coefficient is close to -1, which is what the gas balance says it should be: each extra unit of LNG displaces most of a unit of storage withdrawal. It comes out below 1 in size because LNG arrives when it is cold and prices are high.

### How good the forecast is
Backtest on seven winters (2019-20 to 2025-26). Each winter the model is trained only on earlier winters, stands on 15 December, and forecasts total withdrawal to 31 March. Error in TWh equals error in end-March storage (11 TWh is about 1 point).

| Method | Knows about 16 Dec to 31 Mar | Mean absolute error | Mean error |
|---|---|---|---|
| **Model, fair** | **nothing (normal weather, LNG held flat)** | **60 TWh** | **+42** |
| Model, LNG known | actual LNG | 52 TWh | +37 |
| Model, weather known | actual weather | 73 TWh | -18 |
| Model, perfect | actual weather and LNG | 44 TWh | -23 |
| Average of prior winters | nothing | 94 TWh | +10 |
| Persistence (early-winter rate) | nothing | 106 TWh | -81 |

The fair model beats both naive benchmarks by a third or more. Its biggest misses were 2019-20, when November to mid-December was a poor guide to the rest of the winter, and 2021-22, when LNG jumped from 2.4 to 3.2 TWh/d after mid-December and record prices cut demand.

### LNG matters as much as weather
Holding the weather at its median, LNG send-out 0.5 TWh/d higher or lower (about 3 cargoes a week) moves end-March storage by ±35 TWh, about 3 points: roughly half the gap between median and 1-in-10 cold weather.

## Shipping module: tracking LNG cargoes from AIS

LNG is the input that moves the forecast most, and terminal data only reports a cargo once it has unloaded. To see cargoes earlier, I tracked LNG carriers into the Baltic using Danish Maritime Authority AIS data (378 days across three winters, ships of 200 m or longer).

**Identifying LNG carriers without hand-labelling.** A Gaussian mixture model on ship shape and behaviour (length, beam, draught range, speed, days seen), with nine clusters chosen by BIC, isolated the LNG fleet. An audit of 40 ships found 27 of 27 LNG carriers correctly identified with no false positives, after excluding one floating import terminal. Final fleet: 146 vessels.

**Counting cargoes.** A gate across the Danish straits records entries and exits; AIS draught separates laden from empty. Result: 290 passages, 130 laden imports, 8 laden exports.

**Validation against terminal data (ALSI, Poland, Lithuania, Finland).**
| Winter | Ship-implied energy / terminal unloading |
|---|---|
| 2024-25 | 0.89 |
| 2025-26 | 1.06 |
| 2026-27 (to date) | 0.98 |

91% of crossings match a terminal unloading within 10 days, typically 2 to 5 days later. A placebo test with random dates matches within 3 days only 52% of the time (95% range 46 to 60%), against 80% for real crossings, so the timing link is not chance.

## Decisions
- **Clustering instead of labelling.** Labelling hundreds of ships by hand was not practical; clustering plus a small audit gives a measured error rate instead of an assumed one.
- **Placebo test on the timing match.** Terminals unload often, so a 91% match rate could be luck. Comparing with random dates showed how much is real.
- **Winter-specific levels.** European supply changed completely in 2022. Giving each winter its own level lets the weather effect be estimated across regimes; the levels themselves trace the loss of pipeline supply.
- **Fair backtest.** The headline test uses only what was known on 15 December: normal weather and LNG held flat. The perfect-information version is reported separately as a ceiling, not a result.
- **Trend-adjusted weather normals, and no further tuning.** All seven test winters were milder than their 15-year normals. A warming trend (-0.56 HDD/day per decade, fitted on earlier winters only) explains about a third of that; the rest is luck, and I did not tune to a seven-winter sample.

## Limitations
- The forecast band shows weather uncertainty only. Model error (44 TWh even with perfect information) and LNG uncertainty come on top.
- The cold tail is not physical: storage would not run to zero, because prices, demand cuts and slower withdrawal from near-empty reservoirs would respond first. Price is not in the model.
- The storage-fullness effect is linear and fitted on winters that never got very low, so it understates how withdrawal slows near empty.
- The shipping module covers only the Baltic, a small share of EU LNG, and is not yet fed into the forecast. Wider coverage needs global AIS.
- Seven backtest winters is a small sample.

## Next steps
1. Feed tracked cargoes into the LNG assumption instead of holding it flat.
2. Add a price response (TTF) to capture demand destruction in tight markets.
3. Model withdrawal capacity as a function of fullness, non-linearly.

## Data
| Source | Used for |
|---|---|
| [GIE AGSI+](https://agsi.gie.eu) | Daily storage, injection and withdrawal, 18 EU countries, from 2015 |
| [GIE ALSI](https://alsi.gie.eu) | Daily LNG terminal send-out and inventory, 12 EU countries, from 2017 |
| [Open-Meteo archive](https://open-meteo.com) | Daily temperature and wind, 15 cities weighted by storage capacity, from 1991 |
| [Danish Maritime Authority AIS](http://aisdata.ais.dk) | Ship positions in Danish waters |

Data quality notes: the summed AGSI series is within 0.7% of GIE's published EU total; a handful of reporting glitches in spring 2019 are avoided by modelling reported flows rather than stock changes; short gaps in ALSI send-out are filled forward and longer ones interpolated.

## Repository
| Path | What it does |
|---|---|
| `src/fetch_agsi.py`, `fetch_alsi.py`, `fetch_weather.py` | Download storage, LNG terminal and weather data |
| `src/dma_index.py`, `dma_pipeline.py` | List and stream-process daily AIS files |
| `src/vessel_register.py`, `cluster_vessels.py`, `audit_clusters.py`, `lng_fleet.py` | Build the vessel register, cluster, audit, final LNG fleet |
| `src/baltic_passages.py`, `validate_alsi.py` | Count Baltic LNG cargoes and validate against terminals |
| `src/demand_model.py` | Withdrawal model and backtest |
| `src/forecast.py`, `plot_forecast.py` | Weather-ensemble forecast and chart |
| `src/run_all.py` | Refresh all data and rerun the forecast |
| `labels/` | Audit labels and exclusions (hand-made, so committed) |

## Running it
```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
export AGSI_KEY=your_key   # free from agsi.gie.eu; also used for ALSI
.venv/bin/python src/run_all.py
```
The AIS pipeline is separate and slow (about 0.6 GB downloaded per day, processed and deleted): `src/dma_pipeline.py --start YYYY-MM-DD --end YYYY-MM-DD`.