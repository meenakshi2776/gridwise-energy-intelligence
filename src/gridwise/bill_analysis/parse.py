"""Find bill fields in extracted text.

Layouts vary by provider, so nothing here depends on one provider's template. Each
field has a list of label patterns, tried in order. A value is looked for after the
label, then on the next line, then in a header row with a row of values under it.
Fields that are not found stay empty for the user to fill in.
"""

import re
from dataclasses import dataclass
from datetime import date, datetime

NUMBER = r"(?<![\w.])-?\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|(?<![\w.])-?\d+(?:\.\d+)?"
DATE = (
    r"\d{4}-\d{2}-\d{2}"
    r"|\d{1,2}[-/. ]\d{1,2}[-/. ]\d{4}"
    r"|\d{1,2}[-/. ]\d{1,2}[-/. ]\d{2}(?!\d)"
    r"|\d{1,2}(?:st|nd|rd|th)?[-/. ]?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*[-/., ]*\d{2,4}"
)
DATE_FORMATS = ["%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%d/%b/%Y", "%d/%b/%y"]

LABELS: dict[str, list[str]] = {
    "previous_reading": [r"prev(?:ious)?\.?\s*(?:meter\s*)?(?:reading|rdg)", r"(?:opening|last|initial)\s*(?:meter\s*)?reading"],
    "current_reading": [r"(?:curr(?:ent)?|present|pres|closing|final)\.?\s*(?:meter\s*)?(?:reading|rdg)"],
    "units_kwh": [
        r"(?:total\s*)?units?\s*(?:consumed|billed|used)",
        r"(?:net|billed|total)\s*(?:units|consumption|kwh)",
        r"consumption\s*(?:\(\s*(?:kwh|units)\s*\)|in\s*(?:kwh|units))?",
        r"(?:kwh|units)\s*(?:used|consumed)",
        r"\bunits\b",
    ],
    "bill_amount": [
        r"(?:net|total)\s*(?:(?:amount|amt)\.?\s*)?(?:payable|due)",
        r"amount\s*(?:payable|due)",
        r"(?:net|total|current)?\s*bill\s*(?:amount|amt)",
        r"(?:net|total)\s*(?:amount|amt)",
        r"(?:grand\s*)?total\b(?!\s*(?:units|consumption|kwh))",
    ],
    "fixed_charges": [r"(?:fixed|demand|standing)\s*(?:/\s*demand\s*)?(?:charges?|chgs?)"],
    "energy_charges": [r"(?:energy|unit|electricity)\s*(?:charges?|chgs?)"],
    "other_charges": [r"(?:other|additional|misc(?:ellaneous)?|customer)\s*(?:charges?|chgs?)"],
    "due_date": [r"due\s*date", r"(?:pay(?:ment)?\s*(?:by|before)|last\s*(?:date|dt)(?:\s*(?:of|for)\s*payment)?)"],
    "consumer_id": [
        r"(?:unique\s*)?(?:service|consumer|customer|connection|account|contract)\s*(?:connection\s*)?(?:no|number|id|acc(?:oun)?t\s*no)\b\.?",
        r"\b(?:usc|ca)\s*no\b\.?",
    ],
}
PERIOD_LABELS = r"bill(?:ing)?\s*(?:period|cycle)|period\s*(?:of\s*supply|from)?|consumption\s*period"
START_LABELS = r"(?:previous|prev|last)\.?\s*(?:meter\s*)?reading\s*(?:date|dt)|(?:period\s*)?from(?:\s*date)?"
END_LABELS = r"(?:curr(?:ent)?|present|pres)\.?\s*(?:meter\s*)?reading\s*(?:date|dt)|to\s*date"
LATE = re.compile(r"after\s*(?:the\s*)?due|late|arrears|previous\s*balance|last\s*(?:payment|paid)", re.I)
DATE_FIELDS = {"due_date"}


@dataclass
class Found:
    value: object
    evidence: str
    sure: bool


def parse_date(text: str) -> date | None:
    cleaned = re.sub(r"(?<=\d)(st|nd|rd|th)", "", text.strip(), flags=re.I)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", cleaned):
        cleaned = re.sub(r"[-/., ]+", "/", cleaned)
        cleaned = re.sub(r"(?<=\d)(?=[A-Za-z])|(?<=[A-Za-z])(?=\d)", "/", cleaned)
        cleaned = re.sub(r"[A-Za-z]+", lambda m: m.group()[:3], cleaned)
    for pattern in DATE_FORMATS:
        try:
            parsed = datetime.strptime(cleaned, pattern).date()
        except ValueError:
            continue
        if 1990 <= parsed.year <= 2100:
            return parsed
    return None


def parse_number(text: str) -> float:
    return float(text.replace(",", ""))


def _numbers(text: str) -> list[float]:
    without_dates = re.sub(DATE, " ", text, flags=re.I)
    without_units = re.sub(r"(?i)rs\.?|inr|[₹$€£]|kwh|units?", " ", without_dates)
    return [parse_number(match) for match in re.findall(NUMBER, without_units)]


def _dates(text: str) -> list[date]:
    return [d for d in (parse_date(m) for m in re.findall(DATE, text, flags=re.I)) if d]


def _in_table(lines: list[str], i: int, field: str) -> float | None:
    """Read a value from a header row that has its numbers on the next line."""
    positions = []
    for name, patterns in LABELS.items():
        if name in DATE_FIELDS or name == "consumer_id":
            continue
        for pattern in patterns:
            match = re.search(pattern, lines[i], re.I)
            if match and not any(match.start() < end and match.end() > start for start, end, _ in positions):
                positions.append((match.start(), match.end(), name))
                break
    if len(positions) < 2 or i + 1 >= len(lines):
        return None
    values = _numbers(lines[i + 1])
    names = [name for _, _, name in sorted(positions)]
    if len(values) != len(names):
        return None
    return dict(zip(names, values)).get(field)


def _find_number(lines: list[str], field: str) -> Found | None:
    for rank, pattern in enumerate(LABELS[field]):
        for i, line in enumerate(lines):
            match = re.search(pattern, line, re.I)
            if not match or (field == "bill_amount" and LATE.search(line)):
                continue
            rest = line[match.end():]
            if re.match(r"\s*(?:date|dt)\b", rest, re.I):
                continue
            values = _numbers(rest)
            if values:
                # A rate and a quantity may come before the amount, so money takes the last number.
                money = field.endswith("charges") or field == "bill_amount"
                value = values[-1] if money else values[0]
                if value >= 0:
                    return Found(value, line.strip(), sure=rank < 2 and len(values) == 1)
            tabled = _in_table(lines, i, field)
            if tabled is not None and tabled >= 0:
                return Found(tabled, lines[i + 1].strip(), sure=False)
            if not rest.strip(" :.-") and i + 1 < len(lines):
                # A line with other words on it belongs to another field.
                words = re.sub(r"(?i)rs|inr|kwh|units?", "", lines[i + 1])
                below = [] if re.search(r"[A-Za-z]{2,}", words) else _numbers(lines[i + 1])
                if len(below) == 1 and below[0] >= 0:
                    return Found(below[0], lines[i + 1].strip(), sure=False)
    return None


def _find_labelled_date(lines: list[str], pattern: str) -> Found | None:
    for i, line in enumerate(lines):
        match = re.search(pattern, line, re.I)
        if not match:
            continue
        for text, sure in ((line[match.end():], True), (lines[i + 1] if i + 1 < len(lines) else "", False)):
            dates = _dates(text)
            if dates:
                return Found(dates[0], line if sure else text, sure)
    return None


def _find_period(lines: list[str]) -> tuple[Found | None, Found | None]:
    for i, line in enumerate(lines):
        match = re.search(PERIOD_LABELS, line, re.I)
        if not match:
            continue
        for text, sure in ((line[match.end():], True), (lines[i + 1] if i + 1 < len(lines) else "", False)):
            dates = _dates(text)
            if len(dates) >= 2 and dates[0] < dates[1]:
                return Found(dates[0], line.strip(), sure), Found(dates[1], line.strip(), sure)
    return _find_labelled_date(lines, START_LABELS), _find_labelled_date(lines, END_LABELS)


def mask_identifier(value: str) -> str:
    """Keep only the last four characters."""
    kept = value[-4:] if len(value) > 4 else ""
    return "•" * max(4, len(value) - len(kept)) + kept


def _find_identifier(lines: list[str]) -> Found | None:
    for pattern in LABELS["consumer_id"]:
        for line in lines:
            match = re.search(pattern + r"\s*[:#.\-]*\s*([A-Z0-9][A-Z0-9/\-]{4,24})", line, re.I)
            if match and any(c.isdigit() for c in match.group(1)):
                masked = mask_identifier(match.group(1))
                return Found(masked, "Shown masked. The full number is not kept.", True)
    return None


def parse_bill(text: str) -> tuple[dict[str, Found], list[str]]:
    """Return the fields that were found, and notes about anything inconsistent."""
    lines = [re.sub(r"[ \t|]+", " ", line).strip() for line in text.splitlines()]
    lines = [line for line in lines if line]
    found: dict[str, Found] = {}
    notes: list[str] = []

    for name in LABELS:
        if name == "consumer_id":
            result = _find_identifier(lines)
        elif name in DATE_FIELDS:
            result = next((r for r in (_find_labelled_date(lines, p) for p in LABELS[name]) if r), None)
        else:
            result = _find_number(lines, name)
        if result:
            found[name] = result

    start, end = _find_period(lines)
    if start:
        found["period_start"] = start
    if end:
        found["period_end"] = end
    if start and end and start.value >= end.value:
        notes.append("The billing dates found are out of order. Check both.")
        start.sure = end.sure = False

    previous, current, units = (found.get(k) for k in ("previous_reading", "current_reading", "units_kwh"))
    if previous and current:
        difference = current.value - previous.value
        if difference < 0:
            notes.append("The current reading is lower than the previous one. Check both, or the meter may have been replaced.")
            previous.sure = current.sure = False
        elif units and abs(difference - units.value) > 1:
            notes.append(
                f"The readings differ by {difference:g} but the bill shows {units.value:g} units. "
                "This can be a multiplying factor on the meter or a misread number."
            )
            units.sure = False
        elif units:
            previous.sure = current.sure = units.sure = True
    parts = [found[k].value for k in ("fixed_charges", "energy_charges", "other_charges") if k in found]
    amount = found.get("bill_amount")
    if amount and parts and sum(parts) > amount.value * 1.02:
        notes.append("The charges found add up to more than the bill amount. Check them against the bill.")
        amount.sure = False
    return found, notes
