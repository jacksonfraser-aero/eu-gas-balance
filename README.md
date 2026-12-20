# eu-gas-balance

Daily European gas supply/demand balance and end-of-winter storage forecast,
with an LNG shipping signal from AIS tanker transits through Danish waters.

Work in progress (winter 2026-27).

## Data sources
- Gas storage and LNG send-out: GIE AGSI+ / ALSI (Gas Infrastructure Europe)
- Vessel positions: Danish Maritime Authority historical AIS data
- Weather: Open-Meteo

Raw and processed data are not stored in this repository; scripts in `src/`
rebuild them.

## Results so far: Baltic LNG shipping signals

![End-March 2027 EU storage forecast](figures/forecast_fan.png)

** Vessel Identification ** 4483 vessels seen in Danish waters over three winters. A Gaussian mixture on size, draught range, residence time and speed isolates LNG carriers without labels. Audit against MarineTraffic Vessel types: 40 Vessels, 27 true positives, 0 false positives, 0 false negatives, after excluding one FSRU found in out-of-sample checks. Final cargo fleet: 146 vessels.

** Energy Balance ** Laden carriers entering the Baltic via the Danish straits, with cargo estimated from hull size at 6.6 MWh/m3 (calibrated from ALSI), against ALSI unloading (stock change plus send-out) for PL, LT, and FI:

| Winter | Tracked cargoes | Tracked TWh | ALSI TWh | Ratio |
|---|---|---|---|---|
| 2024-25 | 39 | 42.4 | 47.9 | 0.89 |
| 2025-26 | 59 | 63.1 | 59.4 | 1.06 |
| 2026-27 to date | 23 | 25.1 | 25.5 | 0.98 |

** Timing ** 80% of tracked cargos are followed by a discharge at the stated terminal within 3 days, against 52% when the cargos are placed on random dates.

** Limitations ** AIS draught is entered manually and often stale, so voyages are classified from the whole passage, not single readings. Destination strings are free text. Cargo size is estimated from length, not reported. Coverage is limited to Danish shore stations.

** Weather Normals ** 15-year daily averages shifted by a linear winter warming trend (-0.56 HDD/day per decade, 1991-2025), estimated on prior winters only. All seven test winteres were warmer than their normals. The trend explains about a third of the gap and the rest is unforecastable (2019-20 and 2023-24 were exceptionally mild). I did not tune further to a seven winter sample.