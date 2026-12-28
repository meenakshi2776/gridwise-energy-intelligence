import json

import numpy as np
import pandas as pd
import pytest
from conftest import make_bills

from gridwise import config
from gridwise.anomaly_detection.billing import find_unusual_bills
from gridwise.anomaly_detection.daily import find_unusual_days, rolling_scores
from gridwise.evaluation import backtest, metrics
from gridwise.feature_engineering import daily as daily_features
from gridwise.feature_engineering.monthly import RECENT, build_training_table, features_from_history
from gridwise.forecasting.daily import forecast_week
from gridwise.forecasting.predict import NotEnoughHistory, align_history, forecast_next
from gridwise.forecasting.selection import choose

SEASON = [10, 11, 14, 18, 22, 20, 16, 15, 14, 12, 10, 10]


# Metrics

def test_metrics_against_hand_worked_values():
    actual, predicted = [10, 20, 30], [12, 18, 33]
    assert metrics.mae(actual, predicted) == pytest.approx(7 / 3)
    assert metrics.rmse(actual, predicted) == pytest.approx(np.sqrt(17 / 3))
    assert metrics.mape(actual, predicted) == pytest.approx(100 * (0.2 + 0.1 + 0.1) / 3)
    assert metrics.wape(actual, predicted) == pytest.approx(100 * 7 / 60)
    assert metrics.r2(actual, predicted) == pytest.approx(1 - 17 / 200)


def test_metrics_edge_cases():
    assert np.isnan(metrics.mape([0, 1], [1, 1]))
    assert np.isnan(metrics.r2([5, 5], [4, 6]))
    with pytest.raises(ValueError, match="empty"):
        metrics.mae([], [])


# Features

def test_monthly_features_do_not_depend_on_size():
    small = features_from_history(np.array(SEASON + [10.0]))
    large = features_from_history(np.array(SEASON + [10.0]) * 500)
    for name in [*RECENT, "last_year_level", "last_year_step"]:
        assert small[name] == pytest.approx(large[name])


def test_last_year_features_use_the_right_month():
    row = features_from_history(np.arange(1.0, 14.0))
    assert row["last_year_step"] == pytest.approx(np.log(2 / 1))


def test_monthly_table_never_uses_the_target_or_later():
    months = pd.date_range("2020-01-01", periods=16, freq="MS")
    frame = pd.DataFrame({"client": "a", "month": months, "use_per_day": np.linspace(5, 9, 16)})
    changed = frame.copy()
    changed.loc[changed["month"] >= months[14], "use_per_day"] *= 10
    before, after = (build_training_table(f).set_index("month") for f in (frame, changed))
    columns = [*RECENT, "level", "last_year_level", "last_year_step"]
    pd.testing.assert_frame_equal(before.loc[: months[14], columns], after.loc[: months[14], columns])


def test_daily_features_are_at_least_seven_days_old(daily):
    changed = daily.copy()
    changed.iloc[-7:] *= 100
    columns = daily_features.FEATURES
    end = daily.index[-1]
    pd.testing.assert_frame_equal(
        daily_features.build(daily).loc[:end, columns], daily_features.build(changed).loc[:end, columns]
    )
    assert len(daily_features.build(daily)) == len(daily) + 7


def test_empty_daily_series_is_refused():
    with pytest.raises(ValueError, match="empty"):
        daily_features.build(pd.Series(dtype=float, index=pd.DatetimeIndex([])))


# Forecasting

@pytest.mark.parametrize("count", [0, 1, 2])
def test_short_history_is_refused(count):
    with pytest.raises(NotEnoughHistory, match="at least 3"):
        forecast_next(make_bills([10.0] * count))


def test_short_history_carries_daily_use_forward():
    result = forecast_next(make_bills([10, 11, 12], start="2025-12-01"))
    assert result.period_start == pd.Timestamp("2026-03-01")
    assert result.units == pytest.approx(12 * 31)
    assert result.low < result.units < result.high


def test_full_year_uses_last_years_change():
    bills = make_bills([*SEASON, *SEASON[:3]])  # the coming month rose by 18/14 last year
    result = forecast_next(bills)
    assert result.method == "Linear regression"
    assert result.per_day > bills["kwh_per_day"].iloc[-1] * 1.1


def test_missing_bill_leaves_a_gap_in_the_history():
    bills = make_bills(np.arange(1.0, 15.0)).drop(index=5).reset_index(drop=True)
    history = align_history(bills, pd.Timestamp("2025-03-16"))
    assert np.isnan(history[4])
    assert history[-1] == 14


def test_latest_bill_with_no_use_is_refused():
    with pytest.raises(NotEnoughHistory, match="no consumption"):
        forecast_next(make_bills([10, 10, 0]))


def test_two_month_billing_does_not_use_the_monthly_model():
    starts = pd.date_range("2022-01-01", periods=15, freq="2MS")
    from gridwise.data_processing.bills import finalise
    ends = [*(starts[1:] - pd.Timedelta(days=1)), starts[-1] + pd.Timedelta(days=60)]
    bills = finalise(pd.DataFrame({"period_start": starts, "period_end": ends, "units_kwh": 600.0}))
    assert forecast_next(bills).method == "Same daily use as the last bill"


def test_week_forecast_covers_the_next_seven_days(daily):
    result = forecast_week(daily)
    assert result.forecast.index[0] == daily.index[-1] + pd.Timedelta(days=1)
    assert len(result.forecast) == 7
    weekend = result.forecast[result.forecast.index.dayofweek >= 5].mean()
    assert weekend > result.forecast[result.forecast.index.dayofweek < 5].mean()


def test_week_forecast_needs_history(daily):
    with pytest.raises(NotEnoughHistory):
        forecast_week(daily.iloc[:60])


def test_selection_prefers_the_simpler_model_when_close():
    scores = pd.DataFrame({"mae": {"Naive": 1.01, "Linear regression": 1.0, "Random forest": 1.2}})
    assert choose(scores) == "Naive"
    assert choose(scores, tolerance=0.0) == "Linear regression"


def test_backtest_trains_only_on_earlier_months():
    rng = np.random.default_rng(1)
    months = pd.date_range("2020-01-01", periods=20, freq="MS")
    frame = pd.concat([
        pd.DataFrame({"client": f"c{i}", "month": months, "use_per_day": 10 + rng.normal(0, 1, 20)}) for i in range(10)
    ])
    table = build_training_table(frame)
    late = table.copy()
    late.loc[late["month"] > months[15], "target"] = 50.0
    for source in (table, late):
        _, forecasts = backtest.rolling_origin(source, RECENT, [months[15]], include_xgboost=False)
        if source is table:
            expected = forecasts["Linear regression"]
    np.testing.assert_allclose(forecasts["Linear regression"], expected)


def test_saved_results_support_the_saved_choice():
    results = json.loads((config.MODEL_DIR / "evaluation_results.json").read_text())
    details = json.loads((config.MODEL_DIR / "model_details.json").read_text())
    for key in ("seasonal", "recent"):
        scores = pd.DataFrame(results[key]["validation"]).T
        assert choose(scores) == results[key]["selected"] == details["selected"][key]


# Anomalies

def test_spike_is_flagged_and_explained():
    findings = find_unusual_bills(make_bills([10, 10.5, 9.8, 10.2, 10.1, 10.3, 25]))
    assert len(findings) == 1
    assert findings[0].direction == "high"
    assert "Higher than 6 of the 6" in findings[0].how_unusual
    assert findings[0].why_flagged and findings[0].investigate


def test_repeated_season_is_not_flagged():
    findings = find_unusual_bills(make_bills([*SEASON, *SEASON]))
    assert all(f.start < pd.Timestamp("2025-01-01") for f in findings)


def test_odd_month_does_not_make_the_next_year_look_odd():
    second = SEASON.copy()
    first = SEASON.copy()
    first[7] = 3
    starts = [f.start for f in find_unusual_bills(make_bills([*first, *second]))]
    assert pd.Timestamp("2024-08-01") in starts
    assert pd.Timestamp("2025-08-01") not in starts


def test_sharp_seasonal_rise_is_flagged_only_the_first_time():
    year = [5, 5.2, 5.5, 9, 9.5, 9.4, 8, 7, 7, 6, 5, 5]
    starts = [f.start for f in find_unusual_bills(make_bills([*year, *year]))]
    assert pd.Timestamp("2024-04-01") in starts
    assert pd.Timestamp("2025-04-01") not in starts


def test_steady_and_short_histories_are_quiet():
    assert find_unusual_bills(make_bills([10, 10, 10, 10, 10, 10])) == []
    assert find_unusual_bills(make_bills([10, 40, 10])) == []


def test_unusual_day_is_found(daily):
    daily.iloc[150] = 40
    flagged = find_unusual_days(daily)
    assert daily.index[150] in flagged.index
    assert flagged.loc[daily.index[150], "forest_flag"]


def test_daily_scores_ignore_the_future(daily):
    changed = daily.copy()
    changed.iloc[120:] *= 5
    pd.testing.assert_frame_equal(rolling_scores(daily).iloc[:120], rolling_scores(changed).iloc[:120])
