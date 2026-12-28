# Data processing

## Household minutes to days

1. Dates are parsed as `dd/mm/yyyy hh:mm:ss`. `?` and empty fields become missing values.
2. Daily energy is mean power × 24. A plain sum would understate days with a few missing minutes.
3. Days with under 90% of minutes measured stay blank: 24 of 1,442. About 95% of missing minutes sit in gaps longer than a day, so interpolating would invent consumption.
4. High days are kept. The 32 above the interquartile fence are nearly all winter days, mostly weekends, and look like real use.

## Client hours to months

1. Timestamps are attached and checked against the clock changes.
2. Hours are summed by calendar month and divided by the days in the month.
3. Months where the target or any of the three months before it is zero are left out of training.

## User files

| Problem | What happens |
|---|---|
| Missing date or reading | The row is left out and counted in a message. Nothing is filled in. |
| Exact duplicate row | Removed, with a message. |
| Same date, different values | Refused, naming the date. |
| Negative value | Refused, naming the row. |
| Mixed date formats | Refused. One format must fit the whole column. |
| `03/04/2026` | Read as 3 April. Month-first is used only if day-first cannot fit. |
| Overlapping bills | Refused, unless they share only a reading date. |
| Falling meter reading | Refused. |
| Missing column | Refused, listing the accepted sets and the columns found. |

Bills are compared on kWh a day, because periods differ in length. Daily readings are grouped into calendar months, and months with under 75% of days are left out.

## Features

**Monthly.** Logs of the last three periods relative to their mean, their trend and spread, and the level and change seen a year earlier. All are ratios, so size does not matter.

**Daily.** Same weekday one and two weeks earlier, 7-day mean, 28-day mean, maximum and minimum, weekend flag, and day of year. Every value is at least seven days old, so one model covers the whole week ahead.

Tests change future values and confirm that no earlier feature moves.

## Splits

All splits follow time. See [model_evaluation.md](model_evaluation.md).
