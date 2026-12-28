"""Create the invented specimen bill used in the documentation and tests.

The supplier, customer and figures are made up. Nothing is copied from a real bill.
"""

import io
import sys
from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

OUTPUT = Path(__file__).resolve().parents[1] / "docs" / "samples" / "specimen_bill.pdf"

LABELLED = [
    "Service Connection No: SPEC00123456",
    "Billing Period: 01/11/2026 to 30/11/2026",
    "Previous Reading: 10452",
    "Present Reading: 10698",
    "Units Consumed: 246",
    "Energy Charges: 1,476.00",
    "Fixed Charges: 90.00",
    "Other Charges: 74.50",
    "Net Amount Payable: Rs. 1,640.50",
    "Due Date: 15-Dec-2026",
]
TABULAR = [
    "Consumer Number SPEC00987654",
    "Bill Period 03 Oct 2026 - 02 Nov 2026",
    "Previous Reading    Current Reading    Units Consumed",
    "8,120    8,391    271",
    "Description    Amount",
    "Fixed Charges    110.00",
    "Energy Charges    271 x 6.20    1,680.20",
    "Total Amount Due    1,790.20",
    "Amount after due date    1,830.20",
    "Pay by 20 Nov 2026",
]


def make_pdf(lines: list[str]) -> bytes:
    buffer = io.BytesIO()
    page = canvas.Canvas(buffer, pagesize=A4)
    page.setTitle("Specimen bill")
    page.setFont("Helvetica-Bold", 15)
    page.drawString(60, 780, "SPECIMEN - NOT A REAL BILL")
    page.setFont("Helvetica", 11)
    page.drawString(60, 760, "Invented supplier, customer and figures, for testing GridWise")
    page.setFont("Helvetica", 13)
    for row, line in enumerate(lines):
        for column, cell in enumerate(line.split("    ")):
            page.drawString(60 + column * 170, 715 - row * 30, cell)
    page.save()
    return buffer.getvalue()


if __name__ == "__main__":
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(make_pdf(LABELLED))
    print(f"Wrote {OUTPUT}", file=sys.stderr)
