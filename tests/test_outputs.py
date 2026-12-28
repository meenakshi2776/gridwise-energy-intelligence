import io

import pandas as pd
import pdfplumber
import pytest
from conftest import make_bills

from gridwise.anomaly_detection.billing import find_unusual_bills
from gridwise.bill_analysis import appliances, compare
from gridwise.bill_analysis.tariff import Slab, Tariff
from gridwise.data_processing.bills import empty, finalise
from gridwise.data_processing.imports import read_csv
from gridwise.forecasting.predict import forecast_next
from gridwise.recommendations.engine import recommend
from gridwise.reporting import exports


def titles(bills, **kwargs):
    return [s.title for s in recommend(bills, find_unusual_bills(bills), **kwargs)]


# Comparison

def test_comparison_accounts_for_period_length():
    bills = finalise(pd.DataFrame({
        "period_start": ["2024-01-01", "2024-02-01"], "period_end": ["2024-01-31", "2024-02-29"], "units_kwh": [310, 290],
    }))
    result = compare.previous_period(bills)
    assert result.unit_change == -20
    assert result.percent_change == pytest.approx(0)
    assert result.lengths_differ


def test_year_earlier_is_matched_by_date():
    bills = make_bills(range(1, 15)).drop(index=[4]).reset_index(drop=True)
    assert compare.year_earlier(bills).other["period_start"] == pd.Timestamp("2024-02-01")
    assert compare.year_earlier(bills.iloc[:5]) is None
    assert compare.previous_period(bills.iloc[:1]) is None


def test_average_is_weighted_by_days():
    bills = finalise(pd.DataFrame({
        "period_start": ["2024-01-01", "2024-01-11"], "period_end": ["2024-01-10", "2024-02-09"], "units_kwh": [100, 0],
    }))
    assert compare.average_per_day(bills) == pytest.approx(2.5)


# Recommendations

def test_steady_use_gives_no_suggestions():
    assert titles(make_bills([10, 10, 10, 10, 10])) == []
    assert recommend(empty(), []) == []


def test_spike_comes_first():
    assert titles(make_bills([10, 10, 10, 10, 10, 10, 20]))[0] == "Look into your latest bill first"


def test_rise_against_last_year():
    assert "You are using more than this time last year" in titles(make_bills([10] * 12 + [12]))


def test_heavy_months_leave_out_a_one_off_spike():
    year = [5, 5, 5, 8, 9, 9, 6, 6, 5, 5, 5, 5]
    bills = make_bills([*year, *year[:8], 20])
    item = next(s for s in recommend(bills, find_unusual_bills(bills)) if s.title.startswith("Plan ahead"))
    assert "September" not in item.evidence


def test_higher_unit_cost():
    bills = make_bills([10, 10, 10], amounts=[1550, 1450, 1900])
    assert "Each unit cost more on your latest bill" in titles(bills)


def test_slab_suggestion_needs_a_tariff():
    bills = make_bills([7, 7, 7])  # 217 units in March
    tariff = Tariff((Slab(200, 3), Slab(None, 8)))
    assert "You are just over a slab limit" in titles(bills, tariff=tariff)
    assert "You are just over a slab limit" not in titles(bills)


def test_appliance_named_only_when_listed():
    listed = appliances.estimate(pd.DataFrame([
        {"Appliance": "Refrigerator", "Watts": 400, "Quantity": 1, "Hours per day": 24, "Days per month": 30},
        {"Appliance": "Air conditioner", "Watts": 1500, "Quantity": 1, "Hours per day": 5, "Days per month": 30},
    ]))
    bills = make_bills([16, 16, 16])
    assert not any("conditioner" in t for t in titles(bills))
    assert "Cut one hour a day from: Air conditioner" in titles(bills, appliances=listed)


# Exports

def test_csv_export_can_be_imported_again():
    bills = make_bills([10, 12, 11], amounts=[100, 120, 110])
    again = read_csv(exports.bills_csv(bills)).bills
    pd.testing.assert_series_equal(again["units_kwh"], bills["units_kwh"])
    pd.testing.assert_series_equal(again["period_end"], bills["period_end"])


def test_daily_export(daily):
    again = read_csv(exports.daily_csv(daily)).daily
    assert len(again) == len(daily)


def test_pdf_report_contains_the_figures():
    bills = make_bills([10, 10, 10, 10, 10, 10, 20])
    findings = find_unusual_bills(bills)
    money = lambda value, places=0: f"Rs {value:,.{places}f}"  # noqa: E731
    report = exports.summary_pdf(bills, money, forecast_next(bills), 4321, findings, recommend(bills, findings))
    with pdfplumber.open(io.BytesIO(report)) as pdf:
        text = "\n".join(page.extract_text() for page in pdf.pages)
    assert "620" in text and "Rs 4,321" in text
    assert "Look into your latest bill first" in text
    assert "not a bill" in text


def test_empty_report_is_refused():
    with pytest.raises(ValueError, match="no bills"):
        exports.summary_pdf(empty(), str)
