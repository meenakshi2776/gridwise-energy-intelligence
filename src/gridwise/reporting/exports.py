"""CSV and PDF downloads."""

import io
from datetime import date
from xml.sax.saxutils import escape

import pandas as pd
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from gridwise.bill_analysis import compare
from gridwise.config import ROOT

FONT_DIR = ROOT / "app" / "static"
INK, BLUE, RULE = colors.HexColor("#16323E"), colors.HexColor("#1F6F9E"), colors.HexColor("#C9D3D6")
EXPORT_COLUMNS = [
    "period_start", "period_end", "days", "units_kwh", "kwh_per_day", "bill_amount",
    "fixed_charges", "energy_charges", "other_charges", "due_date", "source",
]
TEMPLATE = (
    "period_start,period_end,units_kwh,bill_amount,fixed_charges,energy_charges,other_charges,due_date\n"
    "2026-01-01,2026-01-31,182,1240,60,1130,50,2026-02-15\n"
    "2026-02-01,2026-02-28,171,1165,60,1055,50,2026-03-15\n"
)


def bills_csv(bills: pd.DataFrame) -> bytes:
    table = bills[EXPORT_COLUMNS].copy()
    table["kwh_per_day"] = table["kwh_per_day"].round(3)
    return table.to_csv(index=False, date_format="%Y-%m-%d").encode("utf-8")


def daily_csv(daily: pd.Series) -> bytes:
    return daily.rename("units_kwh").rename_axis("date").to_csv(date_format="%Y-%m-%d").encode("utf-8")


def _fonts() -> None:
    if "Barlow" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("Barlow", FONT_DIR / "Barlow-Regular.ttf"))
        pdfmetrics.registerFont(TTFont("Barlow-Bold", FONT_DIR / "Barlow-SemiBold.ttf"))


def _chart(bills: pd.DataFrame) -> Drawing:
    recent = bills.tail(13)
    drawing = Drawing(170 * mm, 55 * mm)
    chart = VerticalBarChart()
    chart.x, chart.y, chart.width, chart.height = 28, 28, 170 * mm - 34, 55 * mm - 38
    chart.data = [recent["kwh_per_day"].round(2).tolist()]
    chart.categoryAxis.categoryNames = [f"{d:%b %y}" for d in recent["period_start"]]
    chart.categoryAxis.labels.fontName = chart.valueAxis.labels.fontName = "Barlow"
    chart.categoryAxis.labels.fontSize = chart.valueAxis.labels.fontSize = 7
    chart.valueAxis.valueMin = 0
    chart.valueAxis.valueMax = max(1.0, recent["kwh_per_day"].max() * 1.1)
    chart.valueAxis.strokeColor = None
    chart.valueAxis.visibleGrid = True
    chart.valueAxis.gridStrokeColor = RULE
    chart.categoryAxis.strokeColor = RULE
    chart.bars[0].fillColor, chart.bars[0].strokeColor = BLUE, None
    chart.barWidth, chart.groupSpacing = 8, 6
    drawing.add(chart)
    return drawing


def _table(rows: list[list[str]], widths: list[float]) -> Table:
    table = Table(rows, colWidths=[w * mm for w in widths], repeatRows=1)
    table.setStyle(TableStyle([
        ("FONT", (0, 0), (-1, -1), "Barlow", 9), ("FONT", (0, 0), (-1, 0), "Barlow-Bold", 9),
        ("TEXTCOLOR", (0, 0), (-1, -1), INK), ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"), ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return table


def summary_pdf(bills: pd.DataFrame, money, forecast=None, forecast_cost=None, findings=(), suggestions=()) -> bytes:
    """A short report built only from the figures passed in."""
    if bills.empty:
        raise ValueError("There are no bills to report on.")
    _fonts()
    body = ParagraphStyle("body", fontName="Barlow", fontSize=10, leading=14, textColor=INK, spaceAfter=4)
    head = ParagraphStyle("head", parent=body, fontName="Barlow-Bold", fontSize=13, leading=17, spaceBefore=12, spaceAfter=5)
    title = ParagraphStyle("title", parent=head, fontSize=20, leading=24, spaceBefore=0)
    small = ParagraphStyle("small", parent=body, fontSize=8.5, leading=11.5)

    latest = bills.iloc[-1]
    highest, lowest = compare.extremes(bills)
    story = [
        Paragraph("Electricity summary", title),
        Paragraph(f"{bills['period_start'].iloc[0]:%d %b %Y} to {latest['period_end']:%d %b %Y}, {len(bills)} billing periods. Prepared {date.today():%d %b %Y}.", body),
        Paragraph("At a glance", head),
        _table([
            ["Measure", "Units (kWh)", "Per day"],
            ["Latest bill", f"{latest['units_kwh']:,.0f}", f"{latest['kwh_per_day']:.1f}"],
            [f"Highest ({highest['period_start']:%b %Y})", f"{highest['units_kwh']:,.0f}", f"{highest['kwh_per_day']:.1f}"],
            [f"Lowest ({lowest['period_start']:%b %Y})", f"{lowest['units_kwh']:,.0f}", f"{lowest['kwh_per_day']:.1f}"],
            ["All periods", f"{bills['units_kwh'].sum():,.0f}", f"{compare.average_per_day(bills):.1f}"],
        ], [80, 45, 45]),
        Paragraph("Average daily use by billing period (kWh)", head),
        _chart(bills),
    ]
    if forecast:
        cost = f" Estimated bill: {money(forecast_cost)}." if forecast_cost is not None else ""
        story += [
            Paragraph("Next period", head),
            Paragraph(escape(f"{forecast.period_start:%d %b} to {forecast.period_end:%d %b %Y}: about {forecast.units:,.0f} kWh, likely between {forecast.low:,.0f} and {forecast.high:,.0f}.{cost} This is an estimate, not a bill. Method: {forecast.method}."), body),
        ]
    if findings:
        story.append(Paragraph("Periods worth checking", head))
        story += [Paragraph(escape(f"{f.when}: {f.what_changed} {f.how_unusual}"), body) for f in list(findings)[-5:]]
    if suggestions:
        story.append(Paragraph("Suggestions", head))
        story += [Paragraph(f"<font name='Barlow-Bold'>{escape(s.title)}.</font> {escape(s.evidence)} {escape(s.action)}", body) for s in suggestions]
    recent = bills.tail(24)
    rows = [["Period", "Days", "Units", "Per day", "Bill"]] + [
        [f"{r.period_start:%d %b %Y} to {r.period_end:%d %b %Y}", str(int(r.days)), f"{r.units_kwh:,.0f}", f"{r.kwh_per_day:.1f}",
         money(r.bill_amount) if pd.notna(r.bill_amount) else "not given"]
        for r in recent.itertuples()
    ]
    story += [
        Paragraph("Billing periods" + (" (latest 24)" if len(bills) > 24 else ""), head),
        _table(rows, [68, 18, 26, 26, 32]),
        Spacer(1, 8),
        Paragraph("Figures come from the bills and readings entered in GridWise. Unusual periods are prompts to check, not proof of a fault. Forecasts and cost estimates can differ from the official bill.", small),
    ]
    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, leftMargin=20 * mm, rightMargin=20 * mm, topMargin=18 * mm,
                      bottomMargin=18 * mm, title="GridWise electricity summary", author="GridWise").build(story)
    return buffer.getvalue()
