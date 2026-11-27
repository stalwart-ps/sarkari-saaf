from __future__ import annotations

import json
import shutil
from pathlib import Path

from parser.classify import classify_document
from parser.core import DATA_DIR, analyze_pdf, ingest, ocr_pdf
from parser.draft import write_draft
from parser.extract import extract_groups
from parser.verify import verify_extractions


def run_pipeline(pdf_path: Path) -> Path:
    stored_pdf = ingest(str(pdf_path))
    analysis = analyze_pdf(stored_pdf)
    if shutil.which("tesseract") and any(
        page.get("classification") in {"scanned", "legacy_font"} for page in analysis["pages"]
    ):
        analysis = ocr_pdf(stored_pdf)
    work = DATA_DIR / "work" / analysis["pdf_sha256"]
    classification_path = work / "classification.json"
    extraction_path = work / "extraction.json"

    if classification_path.is_file():
        classification = json.loads(classification_path.read_text(encoding="utf-8"))["result"]
    else:
        result, metadata = classify_document(analysis)
        classification = result.model_dump(mode="json")
        classification_path.write_text(json.dumps({"result": classification, "metadata": metadata},
                                                  ensure_ascii=False, indent=2), encoding="utf-8")
    if extraction_path.is_file():
        extraction = json.loads(extraction_path.read_text(encoding="utf-8"))
    else:
        extraction = extract_groups(analysis)
        extraction_path.write_text(json.dumps(extraction, ensure_ascii=False, indent=2), encoding="utf-8")

    verification = verify_extractions(analysis, extraction, classification)
    verification_path = work / "verification.json"
    verification_path.write_text(json.dumps(verification, ensure_ascii=False, indent=2), encoding="utf-8")
    meta_path = DATA_DIR / "pdfs" / f"{analysis['pdf_sha256']}.meta.json"
    ingest_meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else None
    return write_draft(analysis, extraction, verification, ingest_meta)
