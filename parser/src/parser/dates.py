from __future__ import annotations

import re
from datetime import date

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3,
    "apr": 4, "april": 4, "may": 5, "jun": 6, "june": 6, "jul": 7,
    "july": 7, "aug": 8, "august": 8, "sep": 9, "sept": 9, "september": 9,
    "oct": 10, "october": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}
_ORDINAL = re.compile(r"(?i)(\d{1,2})(?:st|nd|rd|th)\b")
_NUMERIC = re.compile(r"^(\d{1,2})[./-](\d{1,2})[./-](\d{2,4})$")


def _year(value: str) -> int:
    year = int(value)
    if year < 100:
        return 2000 + year if year <= 68 else 1900 + year
    return year


def parse_date(raw: str, *, day_first: bool | None = None) -> date:
    """Parse common Indian notification dates. Ambiguous numeric dates require an explicit convention."""
    text = _ORDINAL.sub(r"\1", raw.strip()).replace(",", " ")
    text = re.sub(r"\s+", " ", text)
    numeric = _NUMERIC.fullmatch(text)
    if numeric:
        first, second, year = (int(numeric.group(1)), int(numeric.group(2)), _year(numeric.group(3)))
        if first <= 12 and second <= 12 and first != second and day_first is None:
            raise ValueError(f"Ambiguous numeric date: {raw}")
        day, month = (first, second) if day_first is not False else (second, first)
        return date(year, month, day)

    words = text.lower().split()
    if len(words) == 3 and words[1].rstrip(".") in _MONTHS:
        day, month, year = int(words[0]), _MONTHS[words[1].rstrip(".")], _year(words[2])
    elif len(words) == 3 and words[0].rstrip(".") in _MONTHS:
        month, day, year = _MONTHS[words[0].rstrip(".")], int(words[1]), _year(words[2])
    else:
        raise ValueError(f"Unrecognized date: {raw}")
    return date(year, month, day)


def parse_date_range(raw: str) -> tuple[date, date] | None:
    match = re.fullmatch(r"\s*(.+?)\s+(?:to|through|–|—|-)\s+(.+?)\s*", raw, flags=re.I)
    if not match:
        return None
    start_raw, end_raw = match.groups()
    start = parse_date(start_raw)
    end = parse_date(end_raw)
    if start > end:
        raise ValueError(f"Date range starts after it ends: {raw}")
    return start, end
