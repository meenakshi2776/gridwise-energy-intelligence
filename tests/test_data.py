import numpy as np
import pandas as pd
import pytest
from conftest import make_bills

from gridwise import config
from gridwise.data_processing import bills, clients, household
from gridwise.data_processing.imports import CsvError, read_csv


def csv(text):
    return read_csv(text.encode())


# Dataset preparation

def test_household_file_is_read_with_missing_values(tmp_path):
    path = tmp_path / "raw.txt"
    path.write_text(
        "Date;Time;Global_active_power;Sub_metering_1\n16/12/2006;17:24:00;4.2;0\n16/12/2006;17:25:00;?;?\n"
    )
    frame = household.load_minutes(path)
    assert frame.index[0] == pd.Timestamp("2006-12-16 17:24")
    assert frame["Global_active_power"].isna().sum() == 1


def test_daily_total_and_coverage_rule():
    index = pd.date_range("2024-01-01", periods=2 * 1440, freq="min")
    minutes = pd.DataFrame({c: 1.0 for c in ["Global_active_power", "Sub_metering_1", "Sub_metering_2", "Sub_metering_3"]}, index)
    minutes.iloc[1440:1700] = np.nan  # 18% of the second day
    result = household.to_daily(minutes)
    assert result["units_kwh"].iloc[0] == pytest.approx(24)
    assert np.isnan(result["units_kwh"].iloc[1])


def test_client_calendar_check_detects_a_shift():
    index = pd.date_range(clients.FIRST_HOUR, periods=26304, freq="h")
    frame = pd.DataFrame(1.0, index, ["a", "b"])
    frame.loc[pd.to_datetime(clients.SPRING_CLOCK_CHANGES)] = 0
    assert clients.calendar_is_aligned(frame)
    assert not clients.calendar_is_aligned(frame.shift(1, fill_value=1.0))


def test_processed_files_match_documented_shape():
    daily = pd.read_csv(config.HOUSEHOLD_DAILY)
    monthly = pd.read_csv(config.CLIENTS_MONTHLY)
    assert len(daily) == 1442
    assert monthly["client"].nunique() == 321
    assert len(monthly) == 321 * 36


# Bill table

def test_days_are_inclusive_and_use_is_per_day():
    table = make_bills([5.0], start="2024-02-01")
    assert table["days"].iloc[0] == 29
    assert table["kwh_per_day"].iloc[0] == pytest.approx(5)


@pytest.mark.parametrize(("change", "message"), [
    ({"units_kwh": -1}, "negative"),
    ({"units_kwh": None}, "units"),
    ({"period_end": None}, "start and end"),
    ({"period_end": "2023-12-01"}, "ends before"),
    ({"period_end": "2025-01-01"}, "longer than"),
    ({"bill_amount": -5}, "amount"),
])
def test_invalid_bills_are_rejected(change, message):
    record = {"period_start": "2024-01-01", "period_end": "2024-01-31", "units_kwh": 100, **change}
    with pytest.raises(bills.BillError, match=message):
        bills.add_bill(bills.empty(), record)


def test_overlap_is_rejected_but_a_shared_reading_date_is_allowed():
    table = bills.add_bill(bills.empty(), {"period_start": "2024-01-05", "period_end": "2024-02-05", "units_kwh": 100})
    table = bills.add_bill(table, {"period_start": "2024-02-05", "period_end": "2024-03-05", "units_kwh": 90})
    assert len(table) == 2
    with pytest.raises(bills.BillError, match="overlaps"):
        bills.add_bill(table, {"period_start": "2024-01-20", "period_end": "2024-02-20", "units_kwh": 90})


def test_months_with_few_measured_days_are_left_out(daily):
    result = bills.from_daily(daily.iloc[:40], "x")
    assert len(result) == 1
    assert result["period_start"].iloc[0] == pd.Timestamp("2025-01-01")


# CSV import

def test_bill_csv_with_aliases_and_thousands_separator():
    result = csv('Start Date,End Date,Units,Amount\n2026-01-01,2026-01-31,182,"1,240.50"\n')
    assert result.bills["bill_amount"].iloc[0] == 1240.5


def test_template_can_be_imported():
    from gridwise.reporting.exports import TEMPLATE
    assert len(csv(TEMPLATE).bills) == 2


@pytest.mark.parametrize("month", ["2026-02", "Feb 2026", "February 2026"])
def test_month_formats(month):
    row = csv(f"month,units_kwh\n{month},100\n").bills.iloc[0]
    assert (row["period_start"], row["days"]) == (pd.Timestamp("2026-02-01"), 28)


def test_ambiguous_dates_are_read_day_first():
    result = csv("date,units_kwh\n03/04/2026,5\n04/04/2026,6\n")
    assert result.daily.index[0] == pd.Timestamp("2026-04-03")


def test_mixed_date_formats_are_refused_rather_than_guessed():
    with pytest.raises(CsvError, match="Could not read the dates"):
        csv("date,units_kwh\n2026-04-01,5\n04/13/2026,6\n")


def test_missing_values_are_dropped_not_filled():
    result = csv("date,units_kwh\n2026-01-01,5\n2026-01-02,\n,7\n2026-01-04,6\n")
    assert np.isnan(result.daily["2026-01-02"])
    assert any("Left out 2 rows" in note for note in result.notes)


def test_exact_duplicates_removed_and_conflicts_refused():
    result = csv("date,units_kwh\n2026-01-01,5\n2026-01-01,5\n2026-01-02,6\n")
    assert result.daily.count() == 2
    with pytest.raises(CsvError, match="more than once"):
        csv("date,units_kwh\n2026-01-01,5\n2026-01-01,9\n")


def test_meter_readings_become_consumption():
    result = csv("date,meter_reading\n2026-01-01,100\n2026-01-02,105\n2026-01-03,112\n")
    assert result.daily.tolist() == [5, 7]


def test_monthly_meter_readings_become_bills():
    result = csv("date,meter_reading\n2026-01-01,100\n2026-02-01,410\n2026-03-01,690\n")
    assert result.kind == "bills"
    assert result.bills["days"].tolist() == [31, 28]
    assert result.bills["units_kwh"].tolist() == [310, 280]


@pytest.mark.parametrize(("text", "message"), [
    ("", "empty"),
    ("date,units_kwh\n", "no rows"),
    ("name,value\na,1\n", "columns are missing"),
    ("date,units_kwh\n2026-01-01,-5\n", "negative on row 2"),
    ("date,units_kwh\n2026-01-01,abc\n", "not a number"),
    ("date,meter_reading\n2026-01-01,100\n2026-01-02,90\n", "goes down"),
    ("units,kwh,date\n1,2,2026-01-01\n", "More than one column"),
    ("period_start,period_end,units_kwh\n2026-01-01,2026-01-31,1\n2026-01-15,2026-02-15,2\n", "overlaps"),
])
def test_unusable_csv_files_get_a_clear_message(text, message):
    with pytest.raises(CsvError, match=message):
        csv(text)


def test_binary_file_is_not_a_csv():
    with pytest.raises(CsvError):
        read_csv(b"\xff\xfe\x00\x01\x89PNG" * 10)
