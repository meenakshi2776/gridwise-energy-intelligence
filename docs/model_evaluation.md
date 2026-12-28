# Model evaluation

Every figure here comes from `models/evaluation_results.json` and `models/anomaly_evaluation.json`, written by the scripts.

## Metrics

| Metric | Good for | Watch out for |
|---|---|---|
| MAE | Typical miss, easy to read | Says nothing about rare large misses |
| RMSE | Exposing large misses | One extreme case can dominate it |
| MAPE | Comparing customers of any size | Undefined at zero, and harsh on very low months |
| Median error | The usual case | Hides the bad cases |
| WAPE | Total error over total use | Reflects the largest customers |
| R² | Share of variation explained | Unstable when one value is extreme |

For clients, MAE, RMSE and R² are measured relative to each client's average over the last three months. An MAE of 5% means 5% of recent daily use.

## Monthly, with over a year of history

**Validation**, January to June 2014, refitted before each month, 1,914 forecasts:

| Model | MAE | RMSE | MAPE | Median error | WAPE | R² |
|---|---|---|---|---|---|---|
| Naive | 6.2% | 11.4% | 6.2% | 4.0% | 6.4% | 0.41 |
| Moving average | 9.0% | 14.8% | 9.7% | 6.2% | 9.9% | 0.00 |
| Same month last year | 30.1% | 415.4% | 41.9% | 5.3% | 5.7% | -789.37 |
| Linear regression | 5.5% | 10.2% | 5.8% | 3.4% | 4.7% | 0.52 |
| Random forest | 5.7% | 11.1% | 5.8% | 3.6% | 3.9% | 0.44 |
| Gradient boosting | 5.5% | 10.6% | 5.6% | 3.6% | 3.9% | 0.49 |
| XGBoost | 5.6% | 10.8% | 5.7% | 3.6% | 4.1% | 0.47 |

**Test**, July to December 2014, fitted once on 5,421 earlier rows, 1,914 forecasts for 319 clients:

| Model | MAE | RMSE | MAPE | Median error | WAPE | R² |
|---|---|---|---|---|---|---|
| Naive | 13.1% | 202.7% | 8.6% | 5.4% | 10.1% | 0.00 |
| Moving average | 16.4% | 203.1% | 12.3% | 8.2% | 16.6% | 0.00 |
| Same month last year | 13.0% | 143.8% | 10.1% | 5.5% | 6.4% | 0.50 |
| Linear regression | 10.9% | 201.1% | 6.5% | 3.5% | 6.2% | 0.02 |
| Random forest | 10.7% | 202.0% | 6.1% | 3.5% | 4.8% | 0.01 |
| Gradient boosting | 10.6% | 202.9% | 6.0% | 3.3% | 4.5% | 0.00 |
| XGBoost | 10.5% | 201.8% | 6.1% | 3.4% | 4.6% | 0.01 |

**Chosen: Linear regression**, on validation MAE. On the test months, boosting and random forest were slightly better.

RMSE near 200% is caused by one client restarting after a shutdown. Its daily use rose from 35 to 3,084, which no model could foresee. It stays in the results, and the median error shows the usual case.

"Same month last year" has an extreme validation error for a similar reason: one client's figure a year earlier was close to zero.

## Monthly, with under a year of history

**Validation**, 1,916 forecasts:

| Model | MAE | RMSE | MAPE | Median error | WAPE | R² |
|---|---|---|---|---|---|---|
| Naive | 6.2% | 11.4% | 6.2% | 4.0% | 6.4% | 0.41 |
| Moving average | 9.0% | 14.8% | 9.8% | 6.3% | 9.9% | 0.00 |
| Linear regression | 6.2% | 11.0% | 6.3% | 4.0% | 6.4% | 0.44 |
| Random forest | 6.7% | 11.9% | 6.9% | 4.5% | 6.5% | 0.35 |
| Gradient boosting | 6.3% | 11.5% | 6.3% | 3.9% | 6.3% | 0.40 |
| XGBoost | 6.3% | 11.8% | 6.6% | 3.9% | 6.3% | 0.36 |

**Test**, 1,917 forecasts:

| Model | MAE | RMSE | MAPE | Median error | WAPE | R² |
|---|---|---|---|---|---|---|
| Naive | 13.1% | 202.6% | 8.7% | 5.4% | 10.1% | 0.00 |
| Moving average | 16.4% | 202.9% | 12.4% | 8.2% | 16.6% | 0.00 |
| Linear regression | 13.1% | 202.5% | 8.5% | 5.3% | 9.7% | 0.00 |
| Random forest | 12.9% | 202.6% | 8.4% | 5.0% | 8.9% | 0.00 |
| Gradient boosting | 12.7% | 202.6% | 8.2% | 4.6% | 8.7% | 0.00 |
| XGBoost | 12.9% | 202.6% | 8.5% | 4.7% | 8.9% | 0.00 |

**Chosen: Naive.** Linear regression ties with it on validation, so the simpler method is used.

## An unseen household

The finished forecaster was run on the French house, one month ahead, for 34 months from 2008-02 to 2010-11. Nothing was tuned on it. MAE and RMSE are in kWh a month.

| Model | MAE | RMSE | MAPE | Median error | WAPE | R² |
|---|---|---|---|---|---|---|
| Naive | 125.61 | 162.10 | 21.3% | 12.8% | 16.3% | 0.25 |
| Moving average | 183.53 | 210.25 | 30.1% | 23.4% | 23.8% | -0.27 |
| Model | 99.35 | 142.28 | 17.7% | 8.2% | 12.9% | 0.42 |

This is the fairest guide for a home user: a typical miss of about 8%, but an average near 18%, because of a few bad months. The worst were August 2008, when the house was nearly empty, and August 2009, when the model expected the same again.

![Forecasts for the unseen household](figures/household_transfer.png)

## Range coverage

| | Aimed for | Reached |
|---|---|---|
| Clients, over a year of history | 80% | 76% |
| Clients, under a year | 80% | 69% |
| French household | 80% | 74% |

The ranges are a little too narrow. The app states the measured figure.

## Would calendar month have helped?

Validation MAE for linear regression goes from 5.45% to 5.29% with it. It was left out because the gain is specific to Portugal's climate.

## Daily, up to a week ahead

One household, tested on December 2009 to November 2010 (307 usable days). MAE and RMSE are in kWh a day.

| Model | MAE | RMSE | MAPE | Median error | WAPE | R² |
|---|---|---|---|---|---|---|
| Naive | 5.95 | 8.05 | 26.0% | 17.6% | 23.1% | 0.04 |
| Moving average | 5.25 | 6.74 | 23.7% | 16.3% | 20.4% | 0.33 |
| Linear regression | 4.86 | 6.36 | 23.0% | 14.9% | 18.9% | 0.40 |
| Random forest | 4.14 | 5.74 | 17.9% | 11.2% | 16.1% | 0.51 |
| Gradient boosting | 4.20 | 5.74 | 18.5% | 13.1% | 16.3% | 0.51 |
| XGBoost | 4.22 | 5.73 | 18.8% | 12.4% | 16.4% | 0.51 |

In the app each user's data picks its own method, so this shows what to expect and does not fix a choice.

## Daily anomaly checks

No labelled anomalies exist for this data. Real ordinary days were multiplied by a known factor, 20 at a time over 10 runs, to see how many were caught. **The disturbances are synthetic.**

| Day multiplied by | Rolling median | Isolation Forest |
|---|---|---|
| 1.5 | 10% | 5% |
| 2.0 | 60% | 36% |
| 2.5 | 80% | 58% |
| 3.0 | 92% | 75% |

On untouched data the rolling check flags 3.6% of days. Some of those may be truly unusual. Days 50% above normal are mostly missed, because this house varies that much anyway.
