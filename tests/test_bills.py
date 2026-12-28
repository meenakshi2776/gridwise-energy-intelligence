import io
from datetime import date

import pandas as pd
import pypdfium2
import pytest
from make_specimen_bill import LABELLED, TABULAR, make_pdf
from PIL import Image
from pypdf import PdfReader, PdfWriter

from gridwise.bill_analysis import appliances, extract
from gridwise.bill_analysis.parse import mask_identifier, parse_bill, parse_date
from gridwise.bill_analysis.tariff import Slab, Tariff, TariffError, estimate_bill, saving_to_next_slab

needs_ocr = pytest.mark.skipif(not extract.ocr_available(), reason="tesseract is not installed")


def values(text):
    found, notes = parse_bill(text)
    return {name: item.value for name, item in found.items()}, notes


# Extraction

def test_labelled_pdf_layout():
    result = extract.extract_text(make_pdf(LABELLED))
    assert not result.used_ocr
    found, notes = values(result.text)
    assert found == {
        "consumer_id": "••••••••3456", "period_start": date(2026, 11, 1), "period_end": date(2026, 11, 30),
        "previous_reading": 10452, "current_reading": 10698, "units_kwh": 246, "energy_charges": 1476,
        "fixed_charges": 90, "other_charges": 74.5, "bill_amount": 1640.5, "due_date": date(2026, 12, 15),
    }
    assert notes == []


def test_tabular_pdf_layout():
    found, _ = values(extract.extract_text(make_pdf(TABULAR)).text)
    assert (found["previous_reading"], found["current_reading"], found["units_kwh"]) == (8120, 8391, 271)
    assert (found["period_start"], found["period_end"]) == (date(2026, 10, 3), date(2026, 11, 2))
    assert found["energy_charges"] == 1680.2
    assert found["bill_amount"] == 1790.2  # not the late-payment amount
    assert found["due_date"] == date(2026, 11, 20)


@needs_ocr
@pytest.mark.parametrize("kind", ["PNG", "JPEG"])
def test_picture_is_read_with_ocr(kind):
    picture = pypdfium2.PdfDocument(make_pdf(LABELLED))[0].render(scale=2).to_pil().convert("RGB")
    buffer = io.BytesIO()
    picture.save(buffer, kind)
    result = extract.extract_text(buffer.getvalue())
    found, _ = values(result.text)
    assert result.used_ocr
    assert found["units_kwh"] == 246
    assert found["bill_amount"] == 1640.5


@needs_ocr
def test_scanned_pdf_falls_back_to_ocr():
    picture = pypdfium2.PdfDocument(make_pdf(LABELLED))[0].render(scale=2).to_pil().convert("RGB")
    buffer = io.BytesIO()
    picture.save(buffer, "PDF")
    result = extract.extract_text(buffer.getvalue())
    assert result.used_ocr
    assert values(result.text)[0]["current_reading"] == 10698


def test_locked_pdf_has_its_own_message():
    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(make_pdf(LABELLED))))
    writer.encrypt("secret", algorithm="RC4-128")
    buffer = io.BytesIO()
    writer.write(buffer)
    with pytest.raises(extract.BillFileError, match="password"):
        extract.extract_text(buffer.getvalue())


@pytest.mark.parametrize(("content", "message"), [
    (b"", "empty"),
    (b"hello, this is text", "not a PDF"),
    (b"%PDF-1.4 broken", "damaged"),
    (b"\x89PNG\r\n\x1a\nbroken", "damaged"),
    (b"%PDF-" + b"0" * (6 * 1024 * 1024), "larger than"),
])
def test_unusable_files_get_a_clear_message(content, message):
    with pytest.raises(extract.BillFileError, match=message):
        extract.extract_text(content)


def test_missing_fields_are_absent_not_invented():
    found, _ = values("Some Power Company\nThank you for your payment")
    assert found == {}


def test_labels_without_values_are_not_filled_from_elsewhere():
    found, _ = values("Units Consumed:\nBill Amount: 500")
    assert "units_kwh" not in found


def test_reading_date_is_not_mistaken_for_a_reading():
    found, _ = values("Previous Reading Date: 01/11/2026\nCurrent Reading Date: 30/11/2026\nPrevious Reading: 500\nCurrent Reading: 620")
    assert (found["previous_reading"], found["current_reading"]) == (500, 620)
    assert (found["period_start"], found["period_end"]) == (date(2026, 11, 1), date(2026, 11, 30))


def test_inconsistent_figures_are_reported():
    found, notes = parse_bill("Previous Reading: 100\nCurrent Reading: 200\nUnits Consumed: 400")
    assert "multiplying factor" in notes[0]
    assert not found["units_kwh"].sure
    _, notes = parse_bill("Previous Reading: 900\nCurrent Reading: 200")
    assert "lower than the previous" in notes[0]


@pytest.mark.parametrize("text", ["05/03/2026", "5-3-2026", "05.03.26", "5 Mar 2026", "05-Mar-26", "5th March 2026", "2026-03-05"])
def test_date_styles(text):
    assert parse_date(text) == date(2026, 3, 5)


def test_impossible_date_is_ignored():
    assert parse_date("45/13/2026") is None


def test_identifier_is_masked():
    assert mask_identifier("AB12345678") == "••••••5678"
    assert "1" not in mask_identifier("1234")


# Tariff

SLABS = Tariff((Slab(100, 2.0), Slab(200, 4.0), Slab(None, 6.0)), fixed=50, other=10, percent=5)


def test_flat_tariff():
    result = estimate_bill(150, Tariff.flat(6, fixed=100))
    assert (result.energy, result.total) == (900, 1000)


def test_slab_tariff_charges_each_part_at_its_rate():
    result = estimate_bill(250, SLABS)
    assert result.energy == 100 * 2 + 100 * 4 + 50 * 6
    assert result.total == pytest.approx(900 + 50 + 10 + 0.05 * 950)


@pytest.mark.parametrize(("units", "energy"), [(0, 0), (100, 200), (101, 204), (200, 600)])
def test_slab_edges(units, energy):
    assert estimate_bill(units, SLABS).energy == pytest.approx(energy)


def test_non_telescopic_tariff_uses_one_rate():
    tariff = Tariff(SLABS.slabs, telescopic=False)
    assert estimate_bill(100, tariff).energy == 200
    assert estimate_bill(150, tariff).energy == 600


def test_two_month_bill_doubles_limits_and_fixed_charge():
    result = estimate_bill(200, SLABS, days=61)
    assert (result.energy, result.fixed) == (400, 100)


@pytest.mark.parametrize("arguments", [
    {"slabs": ()},
    {"slabs": (Slab(None, -1),)},
    {"slabs": (Slab(None, 1),), "fixed": -5},
    {"slabs": (Slab(100, 1),)},
    {"slabs": (Slab(200, 1), Slab(100, 2), Slab(None, 3))},
    {"slabs": (Slab(None, 1), Slab(None, 2))},
])
def test_invalid_tariffs_are_rejected(arguments):
    with pytest.raises(TariffError):
        Tariff(**arguments)


def test_saving_to_next_slab():
    limit, cut, saved = saving_to_next_slab(210, SLABS)
    assert (limit, cut) == (200, 10)
    assert saved == pytest.approx(60 * 1.05)
    assert saving_to_next_slab(290, SLABS) is None


# Appliances

def appliance(**change):
    return {"Appliance": "AC", "Watts": 1500, "Quantity": 1, "Hours per day": 6, "Days per month": 30, **change}


def test_appliance_formula_and_shares():
    result = appliances.estimate(pd.DataFrame([appliance(), appliance(Appliance="Fan", Watts=75, Quantity=2, **{"Hours per day": 10})]))
    assert result["kWh per month"].tolist() == [270, 45]
    assert result["Share"].sum() == pytest.approx(1)


@pytest.mark.parametrize("change", [
    {"Appliance": " "}, {"Watts": 0}, {"Hours per day": 25}, {"Days per month": 32}, {"Quantity": None},
])
def test_invalid_appliances_are_rejected(change):
    with pytest.raises(appliances.ApplianceError):
        appliances.validate(appliance(**change))


def test_cut_off_photo_is_reported():
    buffer = io.BytesIO()
    Image.effect_noise((400, 400), 60).save(buffer, "JPEG")
    with pytest.raises(extract.BillFileError, match="damaged"):
        extract.extract_text(buffer.getvalue()[:5000])


def test_abbreviated_labels():
    found, _ = values(
        "USC No: 104512345\nPrev Rdg 5210 Dt 04/11/2026\nPres Rdg 5398 Dt 04/12/2026\nUnits 188\n"
        "Energy Chgs 812.40\nBill Amt 1012.00\nLast Dt for payment 18/12/2026"
    )
    assert (found["previous_reading"], found["current_reading"], found["units_kwh"]) == (5210, 5398, 188)
    assert found["bill_amount"] == 1012
    assert found["due_date"] == date(2026, 12, 18)
    assert found["consumer_id"].endswith("2345")
