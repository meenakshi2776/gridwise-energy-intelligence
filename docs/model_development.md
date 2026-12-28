# Model development

## The question

Given someone's past bills, how much will they use in the next billing period? Most people have 3 to 24 bills, which is far too few to train on. So the monthly model learns from many other customers and is applied to the user.

That only works if it does not learn things specific to those customers:

- **Size.** Every input is relative to the customer's own recent average.
- **Season.** Calendar month is not an input. The Portuguese clients peak in July and August, and the French house in winter. Season comes from the user's own figures a year earlier.

The target is the log of next period's daily use over the recent average.

## Two situations

| History | Method in the app | Why |
|---|---|---|
| 13 or more monthly bills | Linear regression | Best on validation |
| 3 to 12 bills, or bills that are not monthly | Same daily use as the last bill | No trained model was better by more than 2% |
| Under 3 | No forecast | A normal month cannot be told from an odd one |

## Choosing

The rule is the **simplest model within 2% of the best validation MAE**. Test results are not used to choose. On the test months, boosting turned out slightly better than linear regression. The choice was kept, since changing it then would make the test meaningless.

XGBoost was no better than scikit-learn's boosting, so it is used only for the comparison and is not installed with the app.

## Range

The range is the 80th percentile of absolute log error on validation. With six or more past forecasts on the user's own bills, that error is used instead if it is larger. In testing the range held 69% to 76% of bills, so the app says "about 3 in 4" and not 80%.

## Seven-day forecast

Daily patterns are personal, so candidates are fitted to the user's own readings and tested on their last 28 days, under the same rule. Under about four months of readings, no forecast is shown.

## Unusual periods

**Bills** use rules that can be explained: robust deviation from the median, the interquartile fence, a sudden change of 40%, and a 35% difference from a year earlier. A bill within 20% of the same period last year is not flagged.

**Days** use a rolling 28-day median. An Isolation Forest gives a second opinion. It found fewer of the added disturbances, so it does not decide alone.

## Retraining

```bash
python scripts/train_models.py        # about 2 minutes on 2 cores
python scripts/evaluate_anomalies.py
```

Results are written to `models/*.json`. A test confirms that the saved choice follows from the saved validation scores.
