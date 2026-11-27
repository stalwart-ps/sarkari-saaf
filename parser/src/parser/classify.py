from __future__ import annotations

from parser.llm import generate_json, prompt_text
from parser.schemas import ClassificationResult


def classify_document(analysis: dict, model_override: str | None = None) -> tuple[ClassificationResult, dict]:
    pages = analysis.get("pages", [])
    selected = pages[:2]
    text = "\n\n".join(f"[PAGE {p['page']}]\n{p.get('ocr_text') or p['text']}" for p in selected)
    prompt = prompt_text("classify") + f"\n\nPDF excerpt:\n{text}"
    return generate_json(pdf_hash=analysis["pdf_sha256"], stage="classify-v1",
                         model=ClassificationResult, prompt=prompt, model_override=model_override)
