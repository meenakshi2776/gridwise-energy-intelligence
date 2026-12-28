"""Runs the real app, page by page, without a browser."""

import pytest
from make_specimen_bill import LABELLED, make_pdf
from streamlit.testing.v1 import AppTest

from gridwise.config import ROOT

PAGES = ["home", "bill_analyzer", "tariff", "dashboard", "comparison", "anomalies", "prediction", "appliances", "recommendations", "about"]


def start():
    app = AppTest.from_file(str(ROOT / "app" / "main.py"), default_timeout=60).run()
    assert not app.exception
    return app


def button(app, label):
    return next(b for b in app.button if b.label == label)


def open_page(app, name):
    return app.switch_page(f"pages/{name}.py").run()


@pytest.mark.parametrize("name", PAGES)
def test_page_opens_without_data(name):
    app = open_page(start(), name)
    assert not app.exception
    assert app.title


@pytest.mark.parametrize("name", PAGES)
def test_page_opens_with_the_sample(name):
    app = start()
    button(app, "Explore a sample household").click().run()
    app = open_page(app, name)
    assert not app.exception


def add_bill(app, start_date, end_date, units):
    fields = {d.label: d for d in app.date_input}
    fields["Period start"].set_value(start_date)
    fields["Period end"].set_value(end_date)
    next(n for n in app.number_input if n.label == "Units consumed (kWh)").set_value(units)
    return button(app, "Save bill").click().run()


def test_typed_bill_is_saved_and_can_be_cleared():
    from datetime import date

    app = open_page(start(), "bill_analyzer")
    app.session_state["entry_method"] = "Type it in"
    app.run()
    app = add_bill(app, date(2026, 1, 1), date(2026, 1, 31), 200.0)
    assert "Bill saved" in app.success[0].value
    app = add_bill(app, date(2026, 1, 10), date(2026, 2, 9), 200.0)
    assert "overlaps" in app.error[0].value
    assert len(app.session_state["bills"]) == 1
    button(app, "Clear my data").click().run()
    assert app.session_state["bills"].empty


def test_uploaded_bill_is_reviewed_before_saving():
    app = open_page(start(), "bill_analyzer")
    app.file_uploader[0].upload("bill.pdf", make_pdf(LABELLED), "application/pdf").run()
    assert not app.exception
    assert app.session_state["bills"].empty
    app = button(app, "Save bill").click().run()
    saved = app.session_state["bills"].iloc[0]
    assert (saved["units_kwh"], saved["bill_amount"]) == (246, 1640.5)
    assert "consumer_id" not in app.session_state["bills"]


def test_tariff_feeds_the_prediction():
    app = start()
    button(app, "Explore a sample household").click().run()
    app = open_page(app, "tariff")
    next(n for n in app.number_input if n.label.startswith("Rate per unit")).set_value(7.0)
    app = button(app, "Save tariff").click().run()
    assert not app.exception
    app = open_page(app, "prediction")
    cost = next(m for m in app.metric if m.label == "Estimated bill")
    assert cost.value.startswith("₹")


def test_saved_bills_lead_to_the_analysis():
    from gridwise.data_processing.imports import read_csv
    from gridwise.reporting.exports import TEMPLATE

    app = start()
    app.session_state["bills"] = read_csv(TEMPLATE.encode()).bills
    app = open_page(app, "bill_analyzer")
    assert not button(app, "Compare your bills").disabled
    assert button(app, "Estimate the next bill").disabled
    app = button(app, "See your dashboard").click().run()
    assert not app.exception
    assert app.title[0].value == "Consumption Dashboard"
