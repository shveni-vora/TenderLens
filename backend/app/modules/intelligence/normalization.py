"""Conservative value parsing for explicit procurement labels."""

import re
from datetime import datetime
from decimal import Decimal

NA = re.compile(r"(?:not applicable|n/?a|not required|nil|exempted|none)[.!]?", re.I)
NUMBER = r"(?:\d{1,3}(?:,\d{3})+|\d{1,2}(?:,\d{2})*,\d{3}|\d+)(?:\.\d+)?"
CURRENCY = r"(?:₹|\uf156|\uf0d6|INR\b|Rs\.?|Rupees\b)"
MONEY = re.compile(
    rf"(?<![\w,.+-])(?:(?:{CURRENCY}\s*)(?P<pref>{NUMBER})|(?P<post>{NUMBER})\s*(?=/-|INR\b|rupees\b))"
    rf"(?:\s*(?P<factor>lakhs?|lacs?|crores?))?(?![\d,.%])", re.I,
)
DATE = re.compile(
    r"\b(?:\d{4}-\d{2}-\d{2}|\d{1,2}([./-])\d{1,2}\1\d{2,4}|"
    r"\d{1,2}[- /][A-Za-z]{3,9}[- /]\d{2,4})\b"
)
TIME = re.compile(r"(?<!\d)(\d{1,2})[:.](\d{2})(?:\s*(AM|PM|HRS?\.?))?(?![\d./-])", re.I)
MEASURE = re.compile(rf"(?<![\w,.\-])({NUMBER})\s*(years?|months?|weeks?|days?|nos?\.?|units?|pieces?|sets?|kg|tonnes?|litres?)\b", re.I)


def decimal_value(value: str) -> Decimal | None:
    compact = value.replace(",", "")
    return Decimal(compact) if len(compact) <= 24 else None


def money(text: str, default_inr: bool) -> dict | None:
    if re.search(r"[$€£]|\b(?:USD|EUR|GBP)\b", text, re.I):
        return None
    if re.search(rf"(?:-\s*{CURRENCY}|{CURRENCY}\s*-)", text, re.I):
        return None
    amounts = set()
    for match in MONEY.finditer(text):
        if re.match(rf"\s*(?:%|percent\b|(?:[–—-]|to\b)\s*(?:{CURRENCY}\s*)?{NUMBER})",
                    text[match.end():], re.I):
            return None
        number = decimal_value(match["pref"] or match["post"])
        unit = (match["factor"] or "").lower()
        if number is not None:
            amounts.add(number * (100_000 if unit.startswith(("lac", "lak")) else 10_000_000 if unit else 1))
    if not amounts and default_inr and re.fullmatch(NUMBER, text):
        number = decimal_value(text)
        if number is not None:
            amounts.add(number)
    if len(amounts) != 1:
        return None
    amount, = amounts
    if amount < 0 or amount > Decimal("9999999999999999.99") or amount != amount.quantize(Decimal("0.01")):
        return None
    return {"currency": "INR", "amount": f"{amount:.2f}"}


def date_value(text: str) -> dict | None:
    text = re.sub(r"(?<=\d)\s*([./:])\s*(?=\d)", r"\1", text)
    matches = list(DATE.finditer(text))
    if len(matches) != 1:
        return None
    match = matches[0]
    raw = match[0].replace(".", "/")
    result = None
    for pattern in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d/%m/%y", "%d-%m-%y",
                    "%d %b %Y", "%d-%b-%Y", "%d-%b-%y", "%d %B %Y"):
        try:
            result = datetime.strptime(raw, pattern).date()
        except ValueError:
            continue
        break
    if result is None or not 1990 <= result.year <= 2100:
        return None
    time = TIME.search(text[match.end():])
    if not time:
        return {"date": result.isoformat(), "precision": "date"}
    hours, minutes = int(time[1]), int(time[2])
    period = (time[3] or "").upper()
    if minutes > 59 or hours > 23 or (period in {"AM", "PM"} and not 1 <= hours <= 12):
        return None
    if period in {"AM", "PM"}:
        hours = hours % 12 + (12 if period == "PM" else 0)
    return {"date": result.isoformat(), "time": f"{hours:02d}:{minutes:02d}", "precision": "minute"}


def measure(text: str, kind: str) -> dict | None:
    if re.search(r"\d\s*(?:[–—-]|\bto\b)\s*\d", text, re.I):
        return None
    words = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
    for number, word in enumerate(words, 1):
        text = re.sub(rf"\b{word}(?=\s+(?:years?|months?|weeks?|days?|units?|sets?)\b)", str(number), text, flags=re.I)
    units = {"year", "month", "week", "day"}
    matches = []
    for number, unit in MEASURE.findall(text):
        value = decimal_value(number)
        unit = unit.lower().rstrip(".").rstrip("s")
        valid_unit = unit == "year" if kind == "experience" else (unit in units) == (kind == "duration")
        if value is not None and valid_unit and 0 < value <= 1_000_000_000:
            if kind == "experience" and (value > 100 or value != value.to_integral_value()):
                continue
            matches.append((format(value.normalize(), "f"), "unit" if unit == "no" else unit))
    if len(matches) != 1:
        return None
    number, unit = matches[0]
    return {"value": number, "unit": unit}


def normalize(text: str, kind: str, label: str) -> dict | None:
    if kind == "money":
        return money(text, bool(re.search(rf"{CURRENCY}|\(\s*inr\s*\)", label, re.I)))
    if kind == "security":
        rate = re.fullmatch(
            r"(\d{1,3}(?:\.\d{1,2})?)\s*%\s+of\s+(?:the\s+)?"
            r"((?:accepted\s+)?(?:contract|tender|bid)\s+(?:value|amount))",
            text, re.I,
        )
        if rate and Decimal(rate[1]) <= 100:
            return {"rate_percent": format(Decimal(rate[1]).normalize(), "f"),
                    "basis": " ".join(rate[2].lower().split())}
        return money(text, bool(re.search(CURRENCY, label, re.I)))
    if kind == "date":
        return date_value(text)
    if kind in {"duration", "experience", "quantity"}:
        if kind == "quantity" and re.fullmatch(NUMBER, text):
            value = decimal_value(text)
            if value is not None and 0 < value <= 1_000_000_000:
                return {"value": format(value.normalize(), "f"), "unit": None}
        if kind == "experience" and "years" in label.casefold() and text.isascii() and text.isdecimal():
            return measure(f"{text} years", kind)
        return measure(text, kind)
    if len(text) < 8 or re.search(r"^(?:refer|see|as per|as specified|details in)\b", text, re.I):
        return None
    return {"text": " ".join(text.split())}
