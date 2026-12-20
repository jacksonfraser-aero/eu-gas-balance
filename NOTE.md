# EU gas storage, winter 2026-27

## Headline
On 13 December 2026, EU gas storage held 650 TWh, 57.4% of capacity: the lowest mid-December level in data going back to 2017. Replaying 35 winters of weather from that starting point, my model puts end-of-March storage at a median of 13.9% (1-in-10 cold: 3.5%, 1-in-10 mild: 20.4%), below the previous low of 18.7% in 2018 in most weather years.

## Why storage is low
Storage is low mainly because Europe started winter low, not because it has been drawn down unusually fast. On 1 October storage was 72% full, against 83 to 96% in the previous years in the data, and it has fallen by 14.6 percentage points since, in line with the last two winters. That is despite weather since 1 October being 13% colder than the 2017-25 average: record LNG send-out of 4.37 TWh/d has absorbed the extra demand.

## Method
I built a daily model of EU storage withdrawal driven by weather (heating degree days and wind), the calendar, how full storage is, and LNG send-out. Each winter has its own level, which captures pipeline supply; that level has risen steadily as Russian flows stopped, Groningen closed and Ukraine transit ended. To forecast, I replay the weather of every winter from 1991-92 to 2025-26, adjusted for a warming trend of -0.56 heating degree days per day per decade, from today's storage to 31 March.

Alongside this, I built a shipping module to track LNG cargoes directly. Using Danish Maritime Authority AIS data (ship position broadcasts), I took 378 days across three winters for all ships of 200 m or longer. To identify LNG carriers without labelling ships by hand, I clustered them with a Gaussian mixture model on shape and behaviour (length, beam, draught range, speed and days seen), with nine clusters chosen by BIC. One cluster was the LNG carriers: an audit of 40 ships, after excluding one floating import terminal, found 27 correct with no false positives and no misses, giving a fleet of 146 vessels.

To count cargoes into the Baltic, I set a gate across the Danish straits that records entries and exits, and used the draught reported in AIS to tell laden ships from empty ones. This gave 290 passages, of which 130 were laden imports and 8 laden exports.

I checked this against ALSI terminal data for Poland, Lithuania and Finland. The gas the ships carried in matches what the terminals received to within 11% in each winter, and 91% of crossings match a terminal unloading within 10 days, typically 2 to 5 days later. A placebo test confirms the timing is real: random dates match within 3 days only 52% of the time, against 80% for the actual crossings. The module currently covers only the Baltic, a small share of EU LNG, and is not yet fed into the forecast.

## Backtest
Tested on seven past winters, standing on 15 December each time, the model forecasts withdrawal to 31 March with an average error of about 60 TWh (around 5 points of storage), against 94 TWh for averaging previous winters and 106 TWh for extending the early-winter rate. It leans towards over-forecasting withdrawal, by about 42 TWh on average, partly because the test winters were mild, so the 13.9% median is more likely 17 to 18%: still a record low. Its biggest misses were 2019-20, when early winter was a poor guide to the rest, and 2021-22, when LNG surged and high prices cut demand, which are exactly the effects the model does not yet capture.

## So what and risks
Refilling to 80% by autumn would need about 750 TWh of injection, against about 500 TWh last summer, which supports summer 2027 prices and means Europe will be competing for LNG cargoes all summer. LNG is as important as the weather: 0.5 TWh/d more or less, about 3 cargoes a week, moves end-of-March storage by about 3 points. In a very cold winter storage would not actually run down to zero, because prices, demand cuts and slower withdrawal from near-empty reservoirs would adjust first. The main risks to this view are a sustained cold spell in January and LNG being diverted to Asia; on the upside, a mild finish or higher LNG would leave storage closer to 20%.