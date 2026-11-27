from __future__ import annotations

from pathlib import Path

from parser.core import DATA_DIR, read_config
from parser.llm import generate_json, prompt_text
from parser.route import route_pages
from parser.schemas import ExtractionResult


def _vision_needed(page: dict) -> bool:
    if page.get("classification") in {"scanned", "legacy_font"}:
        return True
    for table in page.get("tables_markdown", []):
        rows = [row for row in table.splitlines() if row.startswith("|")]
        if len(rows) >= 2 and any("||" in row or "|  |" in row for row in rows):
            return True
    return False


def extract_groups(analysis: dict, groups: list[str] | None = None, model_override: str | None = None) -> dict:
    config = read_config()
    selected_groups = groups or list(route_pages(analysis, limit=1).keys())
    routed = route_pages(analysis, limit=config["max_pages_per_call"])
    results: dict = {"pdf_sha256": analysis["pdf_sha256"], "groups": {}}
    render_root = DATA_DIR / "work" / analysis["pdf_sha256"]
    for group in selected_groups:
        pages = routed.get(group, [])
        excerpts = []
        images: list[Path] = []
        for page in pages:
            text = page.get("ocr_text") or page.get("text", "")
            tables = "\n".join(page.get("tables_markdown", []))
            excerpts.append(f"[PAGE {page['page']}]\n{text}\nTABLES:\n{tables}")
            if _vision_needed(page):
                image = render_root / page["render"]
                if image.is_file():
                    images.append(image)
        prompt = prompt_text(group) + "\n\nProvided pages:\n" + "\n\n".join(excerpts)
        result, metadata = generate_json(
            pdf_hash=analysis["pdf_sha256"], stage=f"extract-{group}-v1",
            model=ExtractionResult, prompt=prompt, images=images or None, model_override=model_override,
        )
        results["groups"][group] = {
            "pages": [page["page"] for page in pages],
            "used_vision": bool(images), "result": result.model_dump(mode="json"),
            "metadata": metadata,
        }
    return results
