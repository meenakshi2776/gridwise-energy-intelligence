# Data sources

| | Household | Clients |
|---|---|---|
| Dataset | [Individual Household Electric Power Consumption](https://doi.org/10.24432/C58K54) | [ElectricityLoadDiagrams20112014](https://doi.org/10.24432/C58C86) |
| Authors | Georges Hebrail, Alice Berard | Artur Trindade |
| Publisher | UCI Machine Learning Repository, no. 235 | UCI Machine Learning Repository, no. 321 |
| Licence | CC BY 4.0 | CC BY 4.0 |
| Place | Sceaux, France | Portugal |
| Period | 16 Dec 2006 to 26 Nov 2010 | 2012 to 2014 in the version used |
| Interval | 1 minute | 1 hour in the version used |
| Size | 2,075,259 rows, 9 columns | 26,304 rows, 321 clients |
| Missing | 25,979 rows (1.25%) | None marked. 1.09% of values are zero |
| Used for | EDA, daily models, anomaly checks, outside test, in-app sample | Training and testing the monthly model |

## Copies used

The UCI site could not be reached from the build environment, so the scripts download copies hosted on GitHub and check them against fixed SHA-256 sums.

- **Household:** `jbrownlee/Datasets`, the original text file in a zip. Its row count, period and missing share match UCI's description.
- **Clients:** `laiguokun/multivariate-time-series-data`, prepared for Lai et al., [Modeling Long- and Short-Term Temporal Patterns with Deep Neural Networks](https://arxiv.org/abs/1703.07015). They dropped 2011, kept 321 of 370 clients and converted 15-minute values to hourly.

## Checks on the client file

- It has no timestamps. Its 26,304 rows equal the hours in 2012 to 2014. UCI says all clients read zero for one hour at each spring clock change, and the three rows with the most zeros fall exactly on those hours, so the calendar is right. `prepare_data.py` stops if that ever fails.
- It has no client names or types, and its unit is uncertain: the hourly values may be sums of four kW readings. Neither affects the model, which uses ratios only. Even at a quarter of the stated values, nearly all clients use far more than a home.
- Three clients have months of zero use in the middle of their history. Those months are skipped as targets.

## Considered and not used

- **London smart meter data** would have been a better match for homes, but the files could not be downloaded from the build environment.
- **Open Power System Data** covers national grids and was not reachable either.
- **Weather** was left out. A forecast for next month would need next month's weather.

No suitable open dataset of Indian household bills was found. Accuracy for Indian users is untested.
