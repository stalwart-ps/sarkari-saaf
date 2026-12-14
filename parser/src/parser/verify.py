from __future__ import annotations

import re
import unicodedata

from rapidfuzz.fuzz import partial_ratio

from parser.dates import parse_date, parse_date_range


_QUOTE_DASH_SPACE_MAP = str.maketrans({
    "\u201c": '"',
    "\u201d": '"',
    "\u201e": '"',
    "\u201f": '"',
    "\u2018": "'",
    "\u2019": "'",
    "\u201a": "'",
    "\u201b": "'",
    "\u2013": "-",
    "\u2014": "-",
    "\u2212": "-",
    "\u00a0": " ",
    "\u2007": " ",
    "\u202f": " ",
})


def _normalize_text(value: str) -> str:
    normalized = value.translate(_QUOTE_DASH_SPACE_MAP)
    normalized = unicodedata.normalize("NFKC", normalized).casefold()
    return re.sub(r"\s+", " ", normalized).strip()


def _normalize(value: str) -> str:
    normalized = _normalize_text(value)
    return normalized.translate(str.maketrans({"0": "o", "1": "l", "|": "l", "m": "m"}))


def _quote_score(quote: str, page_text: str) -> float:
    # OCR can swap 0/O, 1/l/I, and rn/m. Fold these only for the fuzzy match.
    def fold(text: str) -> str:
        return re.sub(r"rn", "m", _normalize(text)).replace("0", "o").replace("1", "l").replace("i", "l")
    return max(partial_ratio(_normalize(quote), _normalize(page_text)),
               partial_ratio(fold(quote), fold(page_text)))


def verify_extractions(analysis: dict, extraction: dict, classification: dict | None = None) -> dict:
    pages = {page["page"]: page for page in analysis.get("pages", [])}
    report: dict = {"pdf_sha256": analysis["pdf_sha256"], "groups": {}, "sanity_warnings": []}
    flat_values: dict[str, object] = {}
    for group, payload in extraction.get("groups", {}).items():
        fields: dict = {}
        for name, original in payload["result"].get("fields", {}).items():
            value = original.get("value")
            evidence = original.get("evidence")
            state = "verified" if value is not None else "missing"
            reasons: list[str] = []
            score = None
            if value is not None:
                if not evidence:
                    state, value = "needs_review", None
                    reasons.append("missing evidence")
                else:
                    page = pages.get(evidence.get("page"))
                    if not page:
                        state, value = "needs_review", None
                        reasons.append("cited page does not exist")
                    else:
                        text = page.get("ocr_text") or page.get("text", "")
                        score = _quote_score(evidence.get("quote", ""), text)
                        threshold = 85 if page.get("text_source") == "ocr" else 92
                        if score < threshold:
                            state, value = "needs_review", None
                            reasons.append(f"quote similarity {score:.1f} below {threshold}")
                        raw = original.get("raw")
                        numeric_name = re.search(r"vacanc|age|fee|amount|count|mark|question|year|year|duration", name, re.I)
                        numeric_source = original.get("raw") or original.get("value")
                        if numeric_name and numeric_source is not None:
                            digits = re.sub(r"\D", "", str(numeric_source))
                            quote_digits = re.sub(r"\D", "", evidence.get("quote", ""))
                            if not digits or digits not in quote_digits:
                                state, value = "needs_review", None
                                reasons.append("numeric digits not present in evidence quote")
                        if (group == "dates" or "date" in name.casefold()) and raw:
                            if _normalize_text(raw) not in _normalize_text(evidence.get("quote", "")):
                                state, value = "needs_review", None
                                reasons.append("raw date text not present in evidence quote")
                            elif state == "verified":
                                try:
                                    date_range = parse_date_range(raw)
                                    parsed = ({"start": date_range[0].isoformat(), "end": date_range[1].isoformat()}
                                              if date_range else parse_date(raw).isoformat())
                                    value = parsed
                                except ValueError as exc:
                                    state, value = "needs_review", None
                                    reasons.append(str(exc))
            fields[name] = {
                "status": state, "value": value, "raw": original.get("raw"),
                "evidence": evidence, "quote_score": round(score, 1) if score is not None else None,
                "reasons": reasons,
            }
            if value is not None:
                flat_values[f"{group}.{name}".casefold()] = value
        report["groups"][group] = {"pages": payload.get("pages", []), "used_vision": payload.get("used_vision", False),
                                   "metadata": payload.get("metadata", {}), "fields": fields}
    if classification is not None:
        report["classification"] = verify_classification(analysis, classification)
        cycle = report["classification"]["fields"]["cycle"]
        if cycle["status"] == "verified" and cycle["value"] is not None:
            flat_values["classification.cycle"] = cycle["value"]
    _sanity_checks(flat_values, report["sanity_warnings"])
    return report


def verify_classification(analysis: dict, classification: dict) -> dict:
    """Check evidence returned for document type metadata using the same cited-page thresholds."""
    pages = {page["page"]: page for page in analysis.get("pages", [])}
    output: dict = {"document_type": classification.get("document_type"), "fields": {}}
    for name in ("organization", "recruitment_name", "cycle", "advertisement_number"):
        original = classification.get(name, {})
        value = original.get("value")
        evidence = original.get("evidence")
        status = "verified" if value is not None else "missing"
        reasons: list[str] = []
        score = None
        if value is not None:
            page = pages.get(evidence.get("page")) if evidence else None
            if not page:
                status, value = "needs_review", None
                reasons.append("missing evidence or cited page does not exist")
            else:
                text = page.get("ocr_text") or page.get("text", "")
                score = _quote_score(evidence.get("quote", ""), text)
                threshold = 85 if page.get("text_source") == "ocr" else 92
                if score < threshold:
                    status, value = "needs_review", None
                    reasons.append(f"quote similarity {score:.1f} below {threshold}")
                if name in {"cycle", "advertisement_number"}:
                    digits = re.sub(r"\D", "", str(original.get("raw") or original.get("value")))
                    quote_digits = re.sub(r"\D", "", evidence.get("quote", ""))
                    if not digits or digits not in quote_digits:
                        status, value = "needs_review", None
                        reasons.append("numeric digits not present in evidence quote")
        output["fields"][name] = {
            "status": status, "value": value, "raw": original.get("raw"), "evidence": evidence,
            "quote_score": round(score, 1) if score is not None else None, "reasons": reasons,
        }
    return output


def _sanity_checks(fields: dict[str, object], warnings: list[str]) -> None:
    def find(suffix: str):
        return next((v for key, v in fields.items() if key.endswith(suffix)), None)

    start, end = find("application_start"), find("application_end")
    if start and end and str(start) >= str(end):
        warnings.append("Application end is not after application start")
    correction_start = find("correction_start")
    if correction_start and end and str(correction_start) <= str(end):
        warnings.append("Correction window does not start after application end")
    age_min, age_max = find("age_min"), find("age_max")
    if isinstance(age_min, (int, float)) and isinstance(age_max, (int, float)):
        if age_min >= age_max or not (14 <= age_min <= 60 and 14 <= age_max <= 60):
            warnings.append("Age range failed sanity checks")
    fee = find("fee")
    if isinstance(fee, (int, float)) and not 0 <= fee <= 5000:
        warnings.append("Fee outside expected sanity range 0–5000")
    vacancies = find("vacancies")
    if isinstance(vacancies, int) and vacancies <= 0:
        warnings.append("Vacancies must be a positive integer")
    cycle = find("cycle")
    if cycle and str(cycle).isdigit():
        from datetime import datetime
        from zoneinfo import ZoneInfo
        current_year = datetime.now(ZoneInfo("Asia/Kolkata")).year
        if abs(int(cycle) - current_year) > 2:
            warnings.append("Cycle year is more than two years from today")
