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