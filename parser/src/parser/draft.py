from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap

from parser.core import DATA_DIR, PARSER_DIR, allowed_url
from parser.match import match_notification
from parser.schema_validation import validate_draft

_DATE_FIELDS = {
    "notification_date": ("Notification released", "notification"),
    "application_start": ("Online application starts", "application-start"),
    "application_end": ("Last date to apply", "application-end"),
    "fee_end": ("Last date to pay fee", "fee-end"),
    "correction_start": ("Correction window", "correction"),
    "correction_end": ("Correction window", "correction"),
    "exam_date": ("Exam date", "exam"),
    "admit_card_date": ("Admit card", "admit-card"),
    "answer_key_date": ("Answer key", "answer-key"),
    "result_date": ("Result", "result"),
}
_YAML = YAML()
_YAML.indent(mapping=2, sequence=4, offset=2)
_YAML.default_flow_style = False


def _value(report: dict, group: str, *keys: str) -> object | None:
    fields = report.get("groups", {}).get(group, {}).get("fields", {})
    for key in keys:
        entry = fields.get(key)
        if entry and entry.get("status") == "verified":
            return entry.get("value")
    return None


def _slug(*parts: str | None) -> str:
    text = "-".join(part for part in parts if part)
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:80].strip("-")


def _urls(analysis: dict) -> list[dict]:
    unique: set[str] = set()
    links: list[dict] = []
    for page in analysis.get("pages", []):
        for url in page.get("urls", []):
            if url in unique or not allowed_url(url):
                continue
            unique.add(url)
            path = urlparse(url).path.lower()
            if any(term in path for term in ("apply", "registration")):
                stage = "apply"
            elif "correction" in path or "edit" in path:
                stage = "correction"
            elif "admit" in path or "hall-ticket" in path:
                stage = "admit-card"
            elif "answer" in path and "key" in path:
                stage = "answer-key"
            elif "result" in path:
                stage = "result"
            elif "syllabus" in path:
                stage = "syllabus"
            elif "login" in path:
                stage = "login"
            elif "notification" in path or path.endswith(".pdf"):
                stage = "notification"
            else:
                stage = "other"
            links.append({"label": f"PDF link (page {page['page']})" if path.endswith(".pdf") else f"Official link (page {page['page']})",
                          "stage": stage, "url": url, "lastVerified": None})
    return links


def build_job(analysis: dict, verification: dict, ingest_meta: dict | None = None,
              related_cycle_id: str | None = None) -> dict:
    class_fields = verification.get("classification", {}).get("fields", {})
    def classified(name: str):
        field = class_fields.get(name, {})
        return field.get("value") if field.get("status") == "verified" else None

    organization = classified("organization")
    title = classified("recruitment_name")
    cycle = classified("cycle")
    job_id = (_slug(organization, title, cycle) if organization and title and cycle
              else f"draft-{analysis['pdf_sha256'][:12]}")
    source_url = (ingest_meta or {}).get("source_url")
    if source_url and not allowed_url(source_url):
        source_url = None

    important_dates = []
    correction_event = None
    for key, (label, date_type) in _DATE_FIELDS.items():
        value = _value(verification, "dates", key)
        if value is None:
            continue
        if date_type == "correction":
            if correction_event is None:
                correction_event = {"label": label, "type": date_type}
                important_dates.append(correction_event)
            if isinstance(value, dict):
                correction_event.update({"start": value.get("start"), "end": value.get("end")})
            else:
                correction_event["start" if key.endswith("start") else "end"] = value
            continue
        event = {"label": label, "type": date_type}
        if isinstance(value, dict):
            event.update({"start": value.get("start"), "end": value.get("end")})
        else:
            event["date"] = value
        important_dates.append(event)

    vacancy = _value(verification, "vacancies", "vacancies", "total_vacancies")
    age_min = _value(verification, "eligibility", "age_min")
    age_max = _value(verification, "eligibility", "age_max")
    eligibility: dict = {"ageMin": age_min, "ageMax": age_max,
                         "ageAsOn": _value(verification, "eligibility", "age_as_on"),
                         "education": _value(verification, "eligibility", "education"),
                         "nationality": _value(verification, "eligibility", "nationality")}
    if all(value is None for value in eligibility.values()):
        eligibility = {}

    selection = verification.get("groups", {}).get("selection", {}).get("fields", {})
    selection_process = [item.get("value") for key, item in sorted(selection.items())
                         if key.startswith("stage.") and item.get("status") == "verified" and item.get("value")]
    fee_fields = verification.get("groups", {}).get("fees", {}).get("fields", {})
    fees = []
    for key, item in fee_fields.items():
        if key.startswith("fee.") and item.get("status") == "verified":
            category = key.split(".", 1)[1].replace("_", " ").title()
            fees.append({"category": category, "amount": item.get("value")})
    job = {
        "id": job_id,
        "title": title,
        "shortTitle": title,
        "cycle": cycle,
        "organization": organization,
        "department": None,
        "category": [],
        "state": None,
        "qualification": [],
        "vacancies": vacancy,
        "status": "auto",
        "summary": None,
        "importantDates": important_dates,
        "links": _urls(analysis),
        "eligibility": eligibility,
        "selectionProcess": selection_process,
        "fees": fees,
        "sources": [source_url] if source_url else [],
        "sample": False,
        "lastReviewed": None,
    }
    if related_cycle_id:
        job["relatedCycles"] = [related_cycle_id]
    return job


def _field_comments(verification: dict) -> dict[str, list[str]]:
    comments: dict[str, list[str]] = {}
    classification = verification.get("classification", {}).get("fields", {})
    for name, entry in classification.items():
        root = {"recruitment_name": "title", "organization": "organization", "cycle": "cycle"}.get(name)
        if root:
            comments.setdefault(root, []).append(_comment(entry))
    mapping = {"dates": "importantDates", "vacancies": "vacancies", "eligibility": "eligibility",
               "fees": "fees", "selection": "selectionProcess"}
    for group, fields in verification.get("groups", {}).items():
        for entry in fields.get("fields", {}).values():
            root = mapping.get(group)
            if root:
                comments.setdefault(root, []).append(_comment(entry))
    return comments


def _draft_field_status(job: dict, verification: dict) -> dict:
    statuses: dict = {}
    sources = {
        "title": "classification", "shortTitle": "classification", "cycle": "classification",
        "organization": "classification", "importantDates": "dates", "links": "pdf_urls",
        "vacancies": "vacancies", "eligibility": "eligibility", "fees": "fees", "sources": "pdf_sources",
        "selectionProcess": "selection",
    }
    for name, value in job.items():
        if name in {"status", "sample"}:
            statuses[name] = {"status": "parser_default", "value": value}
            continue
        present = value not in (None, [], {})
        group = sources.get(name)
        if name == "id":
            class_fields = verification.get("classification", {}).get("fields", {})
            complete_identity = all(class_fields.get(key, {}).get("status") == "verified"
                                    for key in ("organization", "recruitment_name", "cycle"))
            statuses[name] = {"status": "verified" if complete_identity and not str(value).startswith("draft-") else "needs_review", "value": value}
            continue
        if group in {"pdf_urls", "pdf_sources"}:
            status = "verified" if present else "missing"
        elif group == "classification":
            class_name = "recruitment_name" if name in {"title", "shortTitle"} else name
            status = verification.get("classification", {}).get("fields", {}).get(class_name, {}).get("status", "missing")
        else:
            fields = verification.get("groups", {}).get(group or "", {}).get("fields", {}).values()
            status = "verified" if present and any(item.get("status") == "verified" for item in fields) else "missing"
        statuses[name] = {"status": status if present else "missing", "value": value}
    return statuses


def _comment(entry: dict) -> str:
    if entry.get("status") != "verified":
        reason = "; ".join(entry.get("reasons", [])) or entry.get("status", "missing")
        return f"NEEDS REVIEW: {reason}"
    evidence = entry.get("evidence") or {}
    quote = json.dumps(evidence.get("quote", ""), ensure_ascii=False)
    return f"p.{evidence.get('page', '?')}: {quote}"


def _make_yaml(job: dict, verification: dict, analysis: dict) -> str:
    document = CommentedMap(job)
    comments = _field_comments(verification)
    class_fields = verification.get("classification", {}).get("fields", {})
    if not all(class_fields.get(key, {}).get("status") == "verified"
               for key in ("organization", "recruitment_name", "cycle")):
        comments.setdefault("id", []).append("NEEDS REVIEW: generated local draft id; confirm before review")
    if job.get("sources") and not comments.get("sources"):
        comments.setdefault("sources", []).append("source URL recorded during PDF ingest")
    for page in analysis.get("pages", []):
        for url in page.get("urls", []):
            if url in {link.get("url") for link in job.get("links", [])}:
                comments.setdefault("links", []).append(f"p.{page['page']}: URL annotation/text: {url}")
                if url in job.get("sources", []):
                    comments.setdefault("sources", []).append(f"p.{page['page']}: source URL: {url}")
    for key, value in job.items():
        if value in (None, [], {}) and key not in {"status", "sample"}:
            comments.setdefault(key, []).append("NEEDS REVIEW: no verified value available")
    for key, notes in comments.items():
        if key in document:
            document.yaml_set_comment_before_after_key(key, before="\n".join(notes))
    from io import StringIO
    buffer = StringIO()
    _YAML.dump(document, buffer)
    return buffer.getvalue()


def _markdown_report(report: dict) -> str:
    lines = [f"# Extraction report: {report['job_id']}", "", f"Match: {report['match']['kind']} ({report['match']['score']})", "",
             "| Group | Field | Status | Value | Evidence |", "|---|---|---|---|---|"]
    source = report.get("ingest_metadata") or {}
    if source:
        lines[2:2] = [
            f"Source PDF: {source.get('original_filename') or 'unknown filename'}",
            f"PDF URL: {source.get('source_url') or 'local file'}",
            f"Listing page: {source.get('listing') or 'not recorded'}",
            f"Source: {source.get('source_name') or 'not recorded'}",
            "",
        ]
    for group, payload in report["verification"].get("groups", {}).items():
        for field, item in payload.get("fields", {}).items():
            evidence = item.get("evidence") or {}
            quote = str(evidence.get("quote", "")).replace("|", "\\|")
            value = str(item.get("value")) if item.get("value") is not None else "—"
            lines.append(f"| {group} | {field} | {item['status']} | {value} | p.{evidence.get('page', '—')}: {quote} |")
    lines += ["", "## Sanity warnings", ""]
    lines += [f"- {warning}" for warning in report["verification"].get("sanity_warnings", [])] or ["- None"]
    lines += ["", "## Draft schema fields", "", "| Field | Status | Draft value |", "|---|---|---|"]
    for name, item in report.get("draft_fields", {}).items():
        lines.append(f"| {name} | {item['status']} | {item.get('value')!s} |")
    lines += ["", "## Draft schema check", ""]
    issues = report.get("schema_issues", [])
    lines += [f"- {issue}" for issue in issues] or ["- No structural/type issues found in null-tolerant draft mode."]
    validation = report.get("website_validation")
    if validation:
        lines += ["", "## Website validator", "", f"- Status: {validation['status']}"]
        output = (validation.get("stdout", "") + validation.get("stderr", "")).strip()
        if output:
            lines += ["", "```text", output[-3000:], "```"]
    lines += ["", f"Model metadata: `{json.dumps(report.get('model_metadata', {}), ensure_ascii=False)}`", ""]
    return "\n".join(lines)


def _website_validate(yaml_path: Path) -> dict:
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        return {"status": "skipped", "reason": "npm not found"}
    environment = os.environ.copy()
    environment["SARKARI_SAAF_VALIDATE_FILE"] = str(yaml_path.resolve())
    if os.name == "nt":
        command = ["cmd.exe", "/d", "/c", "npm", "run", "validate"]
    else:
        command = [npm, "run", "validate"]
    try:
        result = subprocess.run(command, cwd=PARSER_DIR.parent, env=environment, capture_output=True,
                                text=True, timeout=240, check=False)
        return {"status": "passed" if result.returncode == 0 else "failed",
                "returncode": result.returncode, "stdout": result.stdout, "stderr": result.stderr}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "failed", "reason": str(exc)}


def write_draft(analysis: dict, extraction: dict, verification: dict,
                ingest_meta: dict | None = None) -> Path:
    classification_report = verification.get("classification", {})
    document_type = classification_report.get("document_type")
    match = match_notification(classification_report, document_type)
    related = match.get("related_cycle_id") if match["kind"] == "new_cycle" else None
    job = build_job(analysis, verification, ingest_meta, related)
    job_id = job["id"]
    output_id = match["matched_id"] if match["kind"] == "patch" and match.get("matched_id") else job_id
    destination = PARSER_DIR / "drafts" / output_id
    destination.mkdir(parents=True, exist_ok=True)
    model_metadata = {group: payload.get("metadata", {}) for group, payload in extraction.get("groups", {}).items()}
    report = {"job_id": output_id, "document_type": document_type, "match": match,
              "verification": verification, "model_metadata": model_metadata,
              "ingest_metadata": ingest_meta or {},
              "source_pdf_sha256": analysis["pdf_sha256"], "draft_fields": _draft_field_status(job, verification)}
    if match.get("related_cycle_id"):
        report["existing_cycle_update_suggestion"] = {
            "id": match["related_cycle_id"], "add_related_cycle": job_id,
        }

    if match["kind"] == "patch":
        old_job = None
        if match.get("matched_path"):
            from parser.match import _read_job
            old_job = _read_job(Path(match["matched_path"]))
        changes = {key: {"old": (old_job or {}).get(key), "suggested": value}
                   for key, value in job.items()
                   if key not in {"id", "status", "sample"}
                   and value not in (None, [], {}) and (old_job or {}).get(key) != value}
        patch = {"target_id": match["matched_id"], "match_score": match["score"],
                 "changes": changes, "suggested_update": "Review and describe the verified notice changes."}
        (destination / f"{output_id}.patch.json").write_text(
            json.dumps(patch, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        if old_job:
            preview = dict(old_job)
            preview.update({key: value for key, value in job.items()
                            if key != "id" and value not in (None, [], {})})
            preview["id"] = output_id
            with tempfile.TemporaryDirectory(prefix=".validate-", dir=destination) as preview_dir:
                preview_path = Path(preview_dir) / f"{output_id}.yaml"
                preview_path.write_text(_make_yaml(preview, verification, analysis), encoding="utf-8")
                report["website_validation"] = _website_validate(preview_path)
    else:
        schema = json.loads((PARSER_DIR.parent / "shared" / "job.schema.json").read_text(encoding="utf-8"))
        report["schema_issues"] = validate_draft(job, schema)
        yaml_path = destination / f"{output_id}.yaml"
        yaml_path.write_text(_make_yaml(job, verification, analysis), encoding="utf-8")
        report["website_validation"] = _website_validate(yaml_path)
    (destination / f"{output_id}.report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    (destination / f"{output_id}.report.md").write_text(_markdown_report(report), encoding="utf-8")
    return destination
