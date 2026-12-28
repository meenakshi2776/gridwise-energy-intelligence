from datetime import date

import pandas as pd
import streamlit as st
from components.layout import flash, sample_notice, show_flash
from utils import state

from gridwise.bill_analysis.extract import BillFileError, extract_text
from gridwise.bill_analysis.parse import parse_bill
from gridwise.data_processing import bills as bill_table
from gridwise.data_processing.imports import CsvError, read_csv
from gridwise.reporting import exports

FIELDS = {
    "consumer_id": "Connection number",
    "period_start": "Period start",
    "period_end": "Period end",
    "previous_reading": "Previous reading",
    "current_reading": "Current reading",
    "units_kwh": "Units consumed",
    "bill_amount": "Bill amount",
    "fixed_charges": "Fixed charges",
    "energy_charges": "Energy charges",
    "other_charges": "Other charges",
    "due_date": "Due date",
}
METHODS = ["Upload a bill", "Type it in", "Import a CSV"]


def show_value(value) -> str:
    if isinstance(value, date):
        return f"{value:%d %b %Y}"
    return f"{value:,.2f}".rstrip("0").rstrip(".") if isinstance(value, float) else str(value)


def bill_form(found: dict, key: str) -> None:
    """Review form. Fields that were not found start empty."""

    def value(name):
        return found[name].value if name in found else None

    with st.form(f"bill_{key}", border=True):
        a, b, c = st.columns(3)
        start = a.date_input("Period start", value("period_start"), format="DD/MM/YYYY", key=f"start_{key}")
        end = b.date_input("Period end", value("period_end"), format="DD/MM/YYYY", key=f"end_{key}")
        due = c.date_input("Due date (optional)", value("due_date"), format="DD/MM/YYYY", key=f"due_{key}")
        previous = a.number_input("Previous reading (optional)", 0.0, value=value("previous_reading"), key=f"prev_{key}")
        current = b.number_input("Current reading (optional)", 0.0, value=value("current_reading"), key=f"curr_{key}")
        units = c.number_input(
            "Units consumed (kWh)", 0.0, value=value("units_kwh"), key=f"units_{key}",
            help="Leave blank to use current reading minus previous reading.",
        )
        amount = a.number_input("Bill amount", 0.0, value=value("bill_amount"), key=f"amount_{key}")
        fixed = b.number_input("Fixed charges (optional)", 0.0, value=value("fixed_charges"), key=f"fixed_{key}")
        energy = c.number_input("Energy charges (optional)", 0.0, value=value("energy_charges"), key=f"energy_{key}")
        other = a.number_input("Other charges (optional)", 0.0, value=value("other_charges"), key=f"other_{key}")
        saved = st.form_submit_button("Save bill", type="primary")
    if not saved:
        return
    if units is None and previous is not None and current is not None:
        if current < previous:
            st.error("The current reading is lower than the previous one. Enter the units consumed instead.")
            return
        units = current - previous
    record = {
        "period_start": start, "period_end": end, "units_kwh": units, "bill_amount": amount,
        "fixed_charges": fixed, "energy_charges": energy, "other_charges": other, "due_date": due,
        "source": "Uploaded bill" if found else "Typed in",
    }
    existing = bill_table.empty() if state.is_sample() else state.bills()
    try:
        updated = bill_table.add_bill(existing, record)
    except bill_table.BillError as error:
        st.error(str(error))
        return
    state.drop_sample()
    st.session_state["bills"] = updated
    st.session_state["draft"] = None
    st.session_state["draft_number"] += 1
    flash(f"Bill saved: {units:,.0f} units from {start:%d %b} to {end:%d %b %Y}.")
    st.rerun()


def upload_section() -> None:
    st.write("PDF, JPG or PNG, up to 5 MB. The file is read in memory and is not stored.")
    number = st.session_state["draft_number"]
    file = st.file_uploader("Bill file", ["pdf", "jpg", "jpeg", "png"], key=f"bill_file_{number}")
    draft = st.session_state["draft"]
    if file and (draft is None or draft["id"] != file.file_id):
        try:
            with st.spinner("Reading the bill. Photos and scans can take up to a minute."):
                extracted = extract_text(file.getvalue())
        except BillFileError as error:
            st.session_state["draft"] = None
            st.error(f"{error}")
            st.write("You can still add this bill with **Type it in**.")
            return
        found, notes = parse_bill(extracted.text)
        draft = {"id": file.file_id, "found": found, "notes": notes, "ocr": extracted.used_ocr}
        st.session_state["draft"] = draft
    if not file or not draft:
        return

    found = draft["found"]
    st.subheader("Check what was read")
    if draft["ocr"]:
        st.warning("This was read from an image, where digits are easily mistaken. Compare every figure with the bill.")
    else:
        st.write("Bill layouts vary, so compare these with the bill before saving.")
    rows = [
        {
            "Field": label,
            "Read as": show_value(found[name].value) if name in found else "Not found",
            "Confidence": ("Compare with bill" if draft["ocr"] and found[name].sure else "Clear" if found[name].sure else "Check this") if name in found else "Enter it below",
            "Taken from": found[name].evidence if name in found else "",
        }
        for name, label in FIELDS.items()
    ]
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch", height="content")
    for note in draft["notes"]:
        st.warning(note)
    bill_form(found, f"{number}_{draft['id']}")


def csv_section() -> None:
    st.write("The file needs one of these sets of columns. Other columns are ignored, except the optional ones listed.")
    st.table(
        {
            "What you have": ["Bills", "Monthly totals", "Daily units", "Meter readings"],
            "Columns": ["period_start, period_end, units_kwh", "month, units_kwh", "date, units_kwh", "date, meter_reading"],
            "Example row": ["2026-01-01, 2026-01-31, 182", "2026-01, 182", "2026-01-01, 5.8", "2026-01-01, 10452"],
        }
    )
    st.write(
        "Bills and monthly totals can also have bill_amount, fixed_charges, energy_charges, other_charges and due_date. "
        "Units are in kWh. Dates work best as YYYY-MM-DD. Dates like 03/04/2026 are read as 3 April."
    )
    st.download_button("Download a template", exports.TEMPLATE, "gridwise_template.csv", "text/csv")
    file = st.file_uploader("CSV file", ["csv"], key=f"csv_{st.session_state['draft_number']}")
    if not file:
        return
    try:
        imported = read_csv(file.getvalue())
    except CsvError as error:
        st.error(str(error))
        return
    for note in imported.notes:
        st.info(note)
    if imported.daily is not None:
        st.write(f"Found {imported.daily.notna().sum()} days, {imported.daily.index[0]:%d %b %Y} to {imported.daily.index[-1]:%d %b %Y}.")
    else:
        st.write(f"Found {len(imported.bills)} billing periods.")
    preview = imported.bills[["period_start", "period_end", "units_kwh", "bill_amount"]].dropna(axis=1, how="all")
    if not preview.empty:
        st.dataframe(preview, hide_index=True, column_config=COLUMN_CONFIG, width="stretch", height=240)
    own = not state.bills().empty and not state.is_sample()
    if own:
        st.warning("Importing replaces the bills and readings already in this session.")
    if st.button("Replace and import" if own else "Import", type="primary"):
        st.session_state["bills"], st.session_state["daily"] = imported.bills, imported.daily
        st.session_state["draft_number"] += 1
        flash(f"Imported {len(imported.bills)} billing periods.")
        st.rerun()


COLUMN_CONFIG = {
    "period_start": st.column_config.DateColumn("From", format="DD MMM YYYY"),
    "period_end": st.column_config.DateColumn("To", format="DD MMM YYYY"),
    "days": st.column_config.NumberColumn("Days"),
    "units_kwh": st.column_config.NumberColumn("Units (kWh)", format="%.0f"),
    "kwh_per_day": st.column_config.NumberColumn("kWh a day", format="%.1f"),
    "bill_amount": st.column_config.NumberColumn("Bill amount", format="%.2f"),
    "source": st.column_config.TextColumn("Source"),
}


NEXT_STEPS = [
    (1, "dashboard", "See your dashboard", "Daily average, totals and charts"),
    (2, "comparison", "Compare your bills", "What changed between periods"),
    (3, "prediction", "Estimate the next bill", "Expected units and cost"),
    (4, "anomalies", "Check for unusual bills", "Periods that do not fit your pattern"),
]


def next_steps(count: int) -> None:
    """Lead from the saved table to the pages that analyse it."""
    st.subheader("Analyse your bills")
    for column, (needed, page, label, detail) in zip(st.columns(len(NEXT_STEPS)), NEXT_STEPS):
        ready = count >= needed
        if column.button(label, key=f"next_{page}", type="primary" if page == "dashboard" else "secondary", disabled=not ready, width="stretch"):
            st.switch_page(f"pages/{page}.py")
        short = needed - count
        column.caption(detail if ready else f"Add {short} more {'bill' if short == 1 else 'bills'} to use this")


def saved_bills() -> None:
    bills = state.bills()
    st.subheader("Sample household bills" if state.is_sample() else "Your bills")
    if bills.empty:
        st.write("Bills you save appear here, where you can remove or download them.")
        return
    sample_notice()
    st.dataframe(bills[list(COLUMN_CONFIG)], hide_index=True, column_config=COLUMN_CONFIG, width="stretch")
    next_steps(len(bills))
    st.subheader("Keep a copy")
    left, right = st.columns(2)
    left.download_button("Download as CSV", exports.bills_csv(bills), "gridwise_bills.csv", "text/csv", width="stretch")
    if state.daily() is not None:
        right.download_button("Download daily readings", exports.daily_csv(state.daily()), "gridwise_daily.csv", "text/csv", width="stretch")
    if state.is_sample():
        return
    with st.expander("Remove a bill"):
        choice = st.selectbox(
            "Bill", bills.index, format_func=lambda i: f"{bills['period_start'][i]:%d %b %Y} to {bills['period_end'][i]:%d %b %Y}"
        )
        if st.button("Remove this bill"):
            st.session_state["bills"] = bill_table.finalise(bills.drop(index=choice))
            flash("Bill removed.")
            st.rerun()


st.title("Bill Analyzer")
show_flash()
method = st.segmented_control("How do you want to add it?", METHODS, default=None if "entry_method" in st.session_state else METHODS[0], key="entry_method")
if method == "Type it in":
    bill_form({}, f"typed_{st.session_state['draft_number']}")
elif method == "Import a CSV":
    csv_section()
else:
    upload_section()
saved_bills()
