from __future__ import annotations

import json
import re
import tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import fitz
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, Response
from jinja2 import Environment, FileSystemLoader, select_autoescape
from rapidfuzz.fuzz import partial_ratio
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap

from parser.core import DATA_DIR, PARSER_DIR, ROOT
from parser.draft import _draft_field_status, _make_yaml, build_job
from parser.schema_validation import validate_draft

app = FastAPI(title="Sarkari Saaf draft review", docs_url=None, redoc_url=None)
REVIEW_DIR = Path(__file__).parent
TEMPLATES = Environment(loader=FileSystemLoader(REVIEW_DIR / "templates"),
                         autoescape=select_autoescape(("html", "xml")))
ROUNDTRIP_YAML = YAML()
SAFE_YAML = YAML(typ="safe")


def _safe_id(draft_id: str) -> str:
    if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", draft_id):
        raise HTTPException(status_code=400, detail="Invalid draft id")
    return draft_id


def _draft_dir(draft_id: str) -> Path:
    return PARSER_DIR / "drafts" / _safe_id(draft_id)


def _report_path(draft_id: str) -> Path:
    path = _draft_dir(draft_id) / f"{draft_id}.report.json"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Draft not found")
    return path


def _load_report(draft_id: str) -> dict:
    return json.loads(_report_path(draft_id).read_text(encoding="utf-8"))


def _load_job(draft_id: str) -> dict:
    path = _draft_dir(draft_id) / f"{draft_id}.yaml"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="This draft has no full YAML job")
    data = SAFE_YAML.load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise HTTPException(status_code=422, detail="Draft YAML is not a mapping")
    return data


def _save_yaml(path: Path, job: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        ROUNDTRIP_YAML.dump(CommentedMap(job), stream)


def _audit(draft_id: str, action: str, details: dict) -> None:
    audit_file = DATA_DIR / "audit.jsonl"
    audit_file.parent.mkdir(parents=True, exist_ok=True)
    record = {"timestamp": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds"),
              "draft_id": draft_id, "action": action, "details": details}
    with audit_file.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(record, ensure_ascii=False) + "\n")


def _all_review_fields(report: dict):
    verification = report.get("verification", {})
    classification = verification.get("classification", {})
    for name, field in classification.get("fields", {}).items():
        yield "classification", name, field
    for group, payload in verification.get("groups", {}).items():
        for name, field in payload.get("fields", {}).items():
            yield group, name, field


def _counts(report: dict) -> dict[str, int]:
    result = {"verified": 0, "needs_review": 0, "missing": 0}
    for _, _, field in _all_review_fields(report):
        status = field.get("status")
        if status in result:
            result[status] += 1
    if report.get("draft_fields", {}).get("id", {}).get("status") == "needs_review":
        result["needs_review"] += 1
    return result


def _analysis_for(report: dict) -> tuple[dict, Path]:
    sha = report.get("source_pdf_sha256")
    if not sha or not re.fullmatch(r"[a-f0-9]{64}", sha):
        raise HTTPException(status_code=404, detail="Source PDF hash is missing")
    work = DATA_DIR / "work" / sha
    cache = work / "pages.json"
    if not cache.is_file():
        raise HTTPException(status_code=404, detail="Page analysis cache is missing")
    return json.loads(cache.read_text(encoding="utf-8")), work


def _render_evidence(draft_id: str, page_number: int, quote: str | None) -> bytes:
    report = _load_report(draft_id)
    _analysis, _ = _analysis_for(report)
    pdf_path = DATA_DIR / "pdfs" / f"{report['source_pdf_sha256']}.pdf"
    if not pdf_path.is_file():
        raise HTTPException(status_code=404, detail="Stored source PDF is missing")
    try:
        pdf = fitz.open(pdf_path)
        if page_number < 1 or page_number > len(pdf):
            raise HTTPException(status_code=404, detail="Page number is outside the PDF")
        page = pdf[page_number - 1]
        rectangles = page.search_for(quote, quads=False) if quote else []
        if quote and not rectangles:
            candidates = []
            for block in page.get_text("dict").get("blocks", []):
                for line in block.get("lines", []):
                    text = " ".join(span["text"] for span in line.get("spans", []))
                    score = partial_ratio(re.sub(r"\s+", " ", quote).casefold(),
                                          re.sub(r"\s+", " ", text).casefold())
                    if score >= 65:
                        candidates.append((score, fitz.Rect(line["bbox"])))
            rectangles = [rect for _, rect in sorted(candidates, key=lambda item: item[0], reverse=True)[:2]]
        for rect in rectangles:
            page.draw_rect(rect, color=(0.75, 0.05, 0.05), fill=(1, 0.85, 0.2),
                           fill_opacity=0.35, width=1.5, overlay=True)
        return page.get_pixmap(matrix=fitz.Matrix(1.8, 1.8), alpha=False).tobytes("png")
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Could not render PDF evidence: {exc}") from exc


def _field_entry(report: dict, group: str, field: str) -> dict:
    verification = report.setdefault("verification", {})
    if group == "classification":
        entry = verification.setdefault("classification", {}).setdefault("fields", {}).get(field)
    else:
        entry = verification.setdefault("groups", {}).setdefault(group, {}).setdefault("fields", {}).get(field)
    if entry is None:
        raise HTTPException(status_code=404, detail="Evidence field not found")
    return entry


def _rewrite_from_review(report: dict, current_job: dict, group: str) -> dict:
    analysis, _ = _analysis_for(report)
    verification = report.get("verification", {})
    meta_path = DATA_DIR / "pdfs" / f"{analysis['pdf_sha256']}.meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else None
    related = current_job.get("relatedCycles")
    generated = build_job(analysis, verification, meta, related[0] if related else None)
    mapping = {
        "classification": ("title", "shortTitle", "cycle", "organization"),
        "dates": ("importantDates",), "vacancies": ("vacancies",),
        "eligibility": ("eligibility",), "selection": ("selectionProcess",), "fees": ("fees",),
    }
    for key in mapping.get(group, ()):
        if key in generated:
            current_job[key] = generated[key]
    report["draft_fields"] = _draft_field_status(current_job, verification)
    return current_job


def _write_report(draft_id: str, report: dict) -> None:
    _report_path(draft_id).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")


def _has_review_needed(report: dict) -> bool:
    return (any(field.get("status") == "needs_review" for _, _, field in _all_review_fields(report)) or
            report.get("draft_fields", {}).get("id", {}).get("status") == "needs_review")


@app.get("/", response_class=HTMLResponse)
def queue_page() -> HTMLResponse:
    drafts = []
    root = PARSER_DIR / "drafts"
    if root.exists():
        for path in sorted(root.glob("*/*.report.json")):
            try:
                report = json.loads(path.read_text(encoding="utf-8"))
                drafts.append({"id": report.get("job_id", path.parent.name),
                               "kind": report.get("match", {}).get("kind", "new"),
                               "published": bool(report.get("published")),
                               "title": report.get("verification", {}).get("classification", {}).get("fields", {}).get("recruitment_name", {}).get("value") or report.get("job_id"),
                               "counts": _counts(report)})
            except (OSError, ValueError):
                continue
    template = TEMPLATES.get_template("queue.html")
    return HTMLResponse(template.render(drafts=drafts, total=len(drafts)))


@app.get("/draft/{draft_id}", response_class=HTMLResponse)
def draft_page(draft_id: str) -> HTMLResponse:
    report = _load_report(draft_id)
    patch_path = _draft_dir(draft_id) / f"{draft_id}.patch.json"
    patch = json.loads(patch_path.read_text(encoding="utf-8")) if patch_path.is_file() else None
    patch_pending = bool(patch and any(not value.get("accepted") for value in patch.get("changes", {}).values()))
    job = None if patch else _load_job(draft_id)
    fields = [{"group": group, "name": name, **item} for group, name, item in _all_review_fields(report)]
    group_order = {group: index for index, group in enumerate(dict.fromkeys(item["group"] for item in fields))}
    status_order = {"needs_review": 0, "missing": 1, "verified": 2}
    fields.sort(key=lambda item: (group_order[item["group"]], status_order.get(item.get("status"), 3)))
    analysis, _ = _analysis_for(report)
    first_page, first_quote = 1, ""
    for item in fields:
        if item.get("evidence"):
            first_page = item["evidence"].get("page", 1)
            first_quote = item["evidence"].get("quote", "")
            break
    template = TEMPLATES.get_template("draft.html")
    return HTMLResponse(template.render(draft_id=draft_id, report=report, fields=fields,
                                       counts=_counts(report), patch=patch,
                                       patch_pending=patch_pending,
                                       job_json=json.dumps(job, ensure_ascii=False, indent=2, default=str) if job else "",
                                       first_page=first_page, first_quote=first_quote,
                                       page_count=len(analysis.get("pages", []))))


@app.get("/api/drafts/{draft_id}/pages/{page_number}.png")
def evidence_page(draft_id: str, page_number: int, quote: str = "") -> Response:
    return Response(content=_render_evidence(draft_id, page_number, quote or None), media_type="image/png")


@app.get("/assets/{filename}")
def asset(filename: str) -> FileResponse:
    media_types = {
        "review.css": "text/css; charset=utf-8",
        "review.js": "application/javascript; charset=utf-8",
    }
    media_type = media_types.get(filename)
    if not media_type:
        raise HTTPException(status_code=404, detail="Asset not found")
    return FileResponse(REVIEW_DIR / "static" / filename, media_type=media_type)


@app.post("/api/drafts/{draft_id}/field")
async def update_field(draft_id: str, request: Request):
    payload = await request.json()
    group, name, action = str(payload.get("group")), str(payload.get("field")), payload.get("action")
    report = _load_report(draft_id)
    if report.get("published"):
        raise HTTPException(status_code=409, detail="Published drafts are read-only")
    entry = _field_entry(report, group, name)
    if action == "clear":
        entry.update({"status": "missing", "value": None, "reasons": []})
    elif action in {"accept", "edit"}:
        value = payload.get("value", entry.get("value"))
        if value is None:
            raise HTTPException(status_code=422, detail="Edit a missing value before accepting it")
        entry.update({"status": "verified", "value": value, "reasons": []})
        if action == "edit":
            entry["raw"] = str(value)
    else:
        raise HTTPException(status_code=400, detail="Unknown review action")
    job_path = _draft_dir(draft_id) / f"{draft_id}.yaml"
    patch_path = _draft_dir(draft_id) / f"{draft_id}.patch.json"
    current_job = None
    if job_path.is_file():
        current_job = _rewrite_from_review(report, _load_job(draft_id), group)
        _save_yaml(job_path, current_job)
    elif not patch_path.is_file() or action != "clear":
        raise HTTPException(status_code=409, detail="Patch evidence can only be cleared here; accept proposed changes in the diff above")
    _write_report(draft_id, report)
    _audit(draft_id, action, {"group": group, "field": name, "value": entry.get("value")})
    return JSONResponse({"status": entry["status"], "counts": _counts(report),
                         "job": current_job, "publish_ready": not _has_review_needed(report)})


@app.post("/api/drafts/{draft_id}/job")
async def update_job(draft_id: str, request: Request):
    payload = await request.json()
    job = payload.get("job")
    if not isinstance(job, dict) or not isinstance(job.get("id"), str):
        raise HTTPException(status_code=422, detail="Job must be an object with a valid id")
    new_id = _safe_id(job["id"])
    if new_id != draft_id:
        if (PARSER_DIR / "drafts" / new_id).exists() or (ROOT / "src" / "content" / "jobs" / f"{new_id}.yaml").exists():
            raise HTTPException(status_code=409, detail="That job id is already in use")
    schema = json.loads((ROOT / "shared" / "job.schema.json").read_text(encoding="utf-8"))
    issues = validate_draft(job, schema)
    if issues:
        raise HTTPException(status_code=422, detail="; ".join(issues))
    _save_yaml(_draft_dir(draft_id) / f"{draft_id}.yaml", job)
    report = _load_report(draft_id)
    if report.get("published"):
        raise HTTPException(status_code=409, detail="Published drafts are read-only")
    report["draft_fields"] = _draft_field_status(job, report.get("verification", {}))
    for key, value in job.items():
        if value not in (None, [], {}):
            if key == "id" and str(value).startswith("draft-"):
                continue
            report["draft_fields"].setdefault(key, {})["status"] = "verified"
            report["draft_fields"][key]["value"] = value
            report["draft_fields"][key]["review_source"] = "human-edit"
    report["job_id"] = new_id
    _write_report(draft_id, report)
    _audit(draft_id, "edit_job", {"fields": sorted(job.keys())})
    if new_id != draft_id:
        old_dir = _draft_dir(draft_id)
        for path in list(old_dir.glob(f"{draft_id}.*")):
            suffix = path.name[len(draft_id):]
            path.rename(old_dir / f"{new_id}{suffix}")
        old_dir.rename(PARSER_DIR / "drafts" / new_id)
    return JSONResponse({"saved": True, "draft_id": new_id, "needs_review": _counts(report)["needs_review"],
                         "publish_ready": not _has_review_needed(report)})


@app.post("/api/drafts/{draft_id}/patch")
async def update_patch(draft_id: str, request: Request):
    payload = await request.json()
    path = _draft_dir(draft_id) / f"{draft_id}.patch.json"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Patch draft not found")
    report = _load_report(draft_id)
    if report.get("published"):
        raise HTTPException(status_code=409, detail="Published drafts are read-only")
    patch = json.loads(path.read_text(encoding="utf-8"))
    field = str(payload.get("field", ""))
    entry = patch.get("changes", {}).get(field)
    if entry is None:
        raise HTTPException(status_code=404, detail="Patch field not found")
    action = payload.get("action")
    if action == "accept":
        entry["accepted"] = True
    elif action == "edit":
        entry["suggested"] = payload.get("value")
        entry["accepted"] = True
    elif action == "clear":
        entry["accepted"] = False
    else:
        raise HTTPException(status_code=400, detail="Unknown patch action")
    path.write_text(json.dumps(patch, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    _audit(draft_id, f"patch_{action}", {"field": field, "value": entry.get("suggested")})
    return JSONResponse({"accepted": entry.get("accepted", False), "patch": patch})


def _today_ist() -> str:
    return datetime.now(ZoneInfo("Asia/Kolkata")).date().isoformat()


def _website_validate(path: Path) -> dict:
    from parser.draft import _website_validate as run_validator
    return run_validator(path)


def _run_link_check(path: Path) -> dict:
    import os
    import shutil
    import subprocess

    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if not npm:
        return {"status": "failed", "reason": "npm not found"}
    environment = os.environ.copy()
    environment["SARKARI_SAAF_LINK_CHECK_FILE"] = str(path.resolve())
    command = ["cmd.exe", "/d", "/c", "npm", "run", "check-links"] if os.name == "nt" else [npm, "run", "check-links"]
    try:
        result = subprocess.run(command, cwd=ROOT, env=environment, capture_output=True, text=True,
                                encoding="utf-8", errors="replace", timeout=180, check=False)
        if result.returncode:
            return {"status": "failed", "returncode": result.returncode,
                    "stdout": result.stdout, "stderr": result.stderr}
        report_path = ROOT / "reports" / "link-check.json"
        if not report_path.is_file():
            return {"status": "failed", "reason": "link checker did not create its JSON report"}
        data = json.loads(report_path.read_text(encoding="utf-8"))
        return {"status": "passed", "report": data, "stdout": result.stdout}
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "failed", "reason": str(exc)}


def _link_check_results(job: dict, result: dict) -> list[dict]:
    if result.get("status") != "passed":
        raise HTTPException(status_code=502, detail=result.get("reason") or result.get("stderr") or "Link checker failed")
    group = result.get("report", {}).get("jobs", {}).get(job["id"])
    if not group:
        raise HTTPException(status_code=502, detail="Link checker returned no results for this job")
    return group.get("results", [])


def _mark_verified_links(job: dict, results: list[dict]) -> list[str]:
    by_url = {result.get("url"): result for result in results}
    unresolved = [
        f"{result.get('field', 'URL')} {result.get('url')}: {result.get('status')}"
        for result in results
        if result.get("status") not in {"ok", "redirected"} or result.get("redirectOutsideAllowlist")
    ]
    for link in job.get("links", []):
        result = by_url.get(link.get("url"))
        if result and result.get("status") in {"ok", "redirected"} and not result.get("redirectOutsideAllowlist"):
            link["lastVerified"] = _today_ist()
        elif result is None:
            unresolved.append(f"{link.get('url')}: not checked")
    return unresolved


def _validate_related_cycles(job: dict) -> None:
    ids = set()
    for path in (ROOT / "src" / "content" / "jobs").glob("*.yaml"):
        try:
            existing = SAFE_YAML.load(path.read_text(encoding="utf-8"))
            if isinstance(existing, dict):
                ids.add(existing.get("id"))
        except (OSError, ValueError):
            continue
    ids.add(job.get("id"))
    missing = [related for related in job.get("relatedCycles", []) if related not in ids]
    if missing:
        raise HTTPException(status_code=422, detail=f"Unknown related cycle id(s): {', '.join(missing)}")


def _atomic_publish(path: Path, job: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    try:
        _save_yaml(temporary, job)
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def _atomic_publish_batch(updates: list[tuple[Path, dict]]) -> None:
    backups = {path: path.read_bytes() if path.exists() else None for path, _ in updates}
    written: list[Path] = []
    try:
        for path, job in updates:
            _atomic_publish(path, job)
            written.append(path)
    except Exception:
        for path in reversed(written):
            backup = backups[path]
            if backup is None:
                path.unlink(missing_ok=True)
            else:
                restore = path.with_suffix(path.suffix + ".restore")
                restore.write_bytes(backup)
                restore.replace(path)
        raise


@app.post("/api/drafts/{draft_id}/publish")
def publish(draft_id: str):
    report = _load_report(draft_id)
    if report.get("published"):
        raise HTTPException(status_code=409, detail="This draft has already been published")
    if _has_review_needed(report):
        raise HTTPException(status_code=409, detail="Resolve every NEEDS REVIEW field before publishing")
    patch_path = _draft_dir(draft_id) / f"{draft_id}.patch.json"
    is_patch = patch_path.is_file()
    if is_patch:
        patch = json.loads(patch_path.read_text(encoding="utf-8"))
        unaccepted = [name for name, value in patch.get("changes", {}).items() if not value.get("accepted")]
        if unaccepted:
            raise HTTPException(status_code=409, detail=f"Accept every proposed patch change first: {', '.join(unaccepted)}")
        target_id = patch["target_id"]
        _safe_id(target_id)
        target_path = ROOT / "src" / "content" / "jobs" / f"{target_id}.yaml"
        if not target_path.is_file():
            raise HTTPException(status_code=404, detail="Patch target job no longer exists")
        job = SAFE_YAML.load(target_path.read_text(encoding="utf-8"))
        for field, item in patch.get("changes", {}).items():
            job[field] = item.get("suggested")
    else:
        job = _load_job(draft_id)
        target_id = _safe_id(str(job.get("id", "")))
        target_path = ROOT / "src" / "content" / "jobs" / f"{target_id}.yaml"
        if target_path.exists():
            raise HTTPException(status_code=409, detail="A job with this id already exists")
    if job.get("sample") is True:
        raise HTTPException(status_code=422, detail="Sample data cannot be published")
    job["lastReviewed"] = _today_ist()
    _validate_related_cycles(job)

    # Temporary dates let the website schema parse links before check-links verifies them.
    for link in job.get("links", []):
        if not link.get("lastVerified"):
            link["lastVerified"] = _today_ist()
    with tempfile.TemporaryDirectory(prefix=".publish-", dir=_draft_dir(draft_id)) as check_dir:
        temporary_yaml = Path(check_dir) / f"{target_id}.yaml"
        _save_yaml(temporary_yaml, job)
        validation = _website_validate(temporary_yaml)
        if validation.get("status") != "passed":
            raise HTTPException(status_code=422, detail="Website validation failed: " +
                                (validation.get("stdout", "") + validation.get("stderr", "") + validation.get("reason", ""))[-3000:])
        link_run = _run_link_check(temporary_yaml)
        checked = _link_check_results(job, link_run)
        unresolved = _mark_verified_links(job, checked)
        if unresolved:
            raise HTTPException(status_code=422, detail="Links need successful verification: " + "; ".join(unresolved))
        _save_yaml(temporary_yaml, job)
        final_validation = _website_validate(temporary_yaml)
        if final_validation.get("status") != "passed":
            raise HTTPException(status_code=422, detail="Final website validation failed")

    updates = [(target_path, job)]
    reciprocal = report.get("existing_cycle_update_suggestion") if not is_patch else None
    if reciprocal:
        related_id = _safe_id(str(reciprocal["id"]))
        related_path = ROOT / "src" / "content" / "jobs" / f"{related_id}.yaml"
        if not related_path.is_file():
            raise HTTPException(status_code=409, detail="Related cycle disappeared before publish")
        related_job = SAFE_YAML.load(related_path.read_text(encoding="utf-8"))
        related_cycles = related_job.setdefault("relatedCycles", [])
        if target_id not in related_cycles:
            related_cycles.append(target_id)
        with tempfile.TemporaryDirectory(prefix=".related-check-", dir=_draft_dir(draft_id)) as check_dir:
            related_preview = Path(check_dir) / f"{related_id}.yaml"
            _save_yaml(related_preview, related_job)
            related_validation = _website_validate(related_preview)
            if related_validation.get("status") != "passed":
                raise HTTPException(status_code=422, detail="Related cycle validation failed")
        updates.append((related_path, related_job))
    _atomic_publish_batch(updates)
    report["published"] = {"target_id": target_id,
                            "timestamp": datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")}
    _write_report(draft_id, report)
    _audit(draft_id, "publish_patch" if is_patch else "publish_job", {"target_id": target_id})
    return JSONResponse({"published": True, "target": str(target_path), "id": target_id})


@app.get("/health")
def health():
    return {"status": "ok", "bind": "127.0.0.1"}
