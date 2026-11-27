from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from ruamel.yaml import YAML

from parser.classify import classify_document
from parser.core import PARSER_DIR, analyze_pdf, ocr_pdf
from parser.extract import extract_groups
from parser.verify import verify_extractions


def _norm(value: object) -> str:
    if isinstance(value, dict):
        return json.dumps(value, sort_keys=True, ensure_ascii=False)
    if isinstance(value, str):
        return re.sub(r"\s+", " ", value).strip().casefold()
    return str(value).casefold()


def evaluate(model_tag: str | None = None) -> dict:
    cases_root = PARSER_DIR / "eval" / "cases"
    yaml = YAML(typ="safe")
    scored: list[dict] = []
    for expected_path in sorted(cases_root.glob("*/expected.yaml")):
        case_dir = expected_path.parent
        pdf = case_dir / "input.pdf"
        if not pdf.is_file():
            continue
        expected = yaml.load(expected_path.read_text(encoding="utf-8")) or {}
        analysis = analyze_pdf(pdf)
        if any(p.get("classification") in {"scanned", "legacy_font"} for p in analysis["pages"]):
            try:
                analysis = ocr_pdf(pdf)
            except RuntimeError:
                pass
        classification, _ = classify_document(analysis, model_tag)
        classification_data = classification.model_dump(mode="json")
        extraction = extract_groups(analysis, model_override=model_tag)
        report = verify_extractions(analysis, extraction, classification_data)
        fields: list[dict] = []
        expected_items: list[tuple[str, str, object]] = []
        for name, value in expected.get("classification", {}).items():
            expected_items.append(("classification", name, value))
        for group, group_fields in expected.get("groups", {}).items():
            for name, value in group_fields.items():
                expected_items.append((group, name, value))
        for group, name, wanted in expected_items:
            if group == "classification" and name == "document_type":
                predicted = report.get("classification", {}).get("document_type")
                outcome = "correct" if _norm(predicted) == _norm(wanted) else "flagged_review"
                fields.append({"group": group, "field": name, "expected": wanted,
                               "actual": predicted, "verification": "unverified_classification",
                               "outcome": outcome})
                continue
            actual = (report.get("classification", {}).get("fields", {}).get(name, {}) if group == "classification"
                      else report.get("groups", {}).get(group, {}).get("fields", {}).get(name, {}))
            status = actual.get("status", "missing")
            value = actual.get("value")
            if status == "verified":
                outcome = "correct" if _norm(value) == _norm(wanted) else "wrong_verified"
            elif status == "needs_review":
                outcome = "flagged_review"
            else:
                outcome = "missing"
            fields.append({"group": group, "field": name, "expected": wanted, "actual": value,
                           "verification": status, "outcome": outcome})
        counts = {name: sum(item["outcome"] == name for item in fields)
                  for name in ("correct", "wrong_verified", "missing", "flagged_review")}
        scored.append({"case": case_dir.name, "fields": fields, "counts": counts,
                       "sanity_warnings": report.get("sanity_warnings", [])})
    totals = {name: sum(case["counts"][name] for case in scored)
              for name in ("correct", "wrong_verified", "missing", "flagged_review")}
    totals["expected_fields"] = sum(totals.values())
    totals["accuracy"] = round(totals["correct"] / totals["expected_fields"], 4) if totals["expected_fields"] else None
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    tag = re.sub(r"[^A-Za-z0-9._-]+", "_", model_tag or "configured")
    result = {"created_at": now.isoformat(timespec="seconds"), "model": model_tag or "configured",
              "totals": totals, "cases": scored}
    destination = PARSER_DIR / "eval" / "results" / f"{now:%Y%m%d-%H%M%S-%f}-{tag}.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"result": result, "path": destination}
