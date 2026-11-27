from __future__ import annotations

from ruamel.yaml import YAML

from parser.core import PARSER_DIR


def route_pages(analysis: dict, *, limit: int | None = None) -> dict[str, list[dict]]:
    keywords = YAML(typ="safe").load((PARSER_DIR / "keywords.yaml").read_text(encoding="utf-8"))
    ranked: dict[str, list[dict]] = {}
    for group, terms in keywords.items():
        scores: list[tuple[tuple[int, int, int], dict]] = []
        for page in analysis.get("pages", []):
            text = page.get("ocr_text") or page.get("text", "")
            lowered = text.casefold()
            score = sum(lowered.count(str(term).casefold()) for term in terms)
            if page.get("tables_markdown"):
                score += sum(str(term).casefold() in " ".join(page["tables_markdown"]).casefold() for term in terms)
            # English pages win ties; OCR/legacy pages stay eligible for vision fallback.
            priority = (score, int(page.get("language") == "en"), -page["page"])
            scores.append((priority, page))
        scores.sort(key=lambda item: item[0], reverse=True)
        positive = [page for score, page in scores if score[0] > 0]
        if not positive:
            positive = [page for _, page in scores[:1]]
        ranked[group] = positive[:limit] if limit else positive
    return ranked
