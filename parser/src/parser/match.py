from __future__ import annotations

from pathlib import Path

from rapidfuzz.fuzz import token_set_ratio
from ruamel.yaml import YAML

from parser.core import PARSER_DIR, ROOT

_YAML = YAML(typ="safe")


def _verified(classification_report: dict | None, field: str) -> str | None:
    entry = (classification_report or {}).get("fields", {}).get(field, {})
    value = entry.get("value") if entry.get("status") == "verified" else None
    return str(value).strip() if value is not None else None


def _read_job(path: Path) -> dict | None:
    try:
        data = _YAML.load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError):
        return None


def match_notification(classification_report: dict | None, document_type: str | None) -> dict:
    organization = _verified(classification_report, "organization")
    recruitment = _verified(classification_report, "recruitment_name")
    cycle = _verified(classification_report, "cycle")
    ad_number = _verified(classification_report, "advertisement_number")
    incoming_name = " ".join(part for part in (organization, recruitment) if part)
    existing: list[dict] = []
    for directory in (ROOT / "src" / "content" / "jobs", PARSER_DIR / "drafts"):
        if directory.exists():
            for path in directory.rglob("*.yaml"):
                job = _read_job(path)
                if job:
                    existing.append({"path": str(path), "job": job})

    ranked: list[tuple[float, dict]] = []
    for item in existing:
        job = item["job"]
        candidate_name = " ".join(str(job.get(key, "")) for key in ("organization", "title", "shortTitle"))
        name_score = token_set_ratio(incoming_name, candidate_name) if incoming_name else 0
        candidate_cycle = str(job.get("cycle", ""))
        cycle_score = 100 if cycle and cycle == candidate_cycle else 0
        candidate_ad = str(job.get("advertisementNumber", ""))
        ad_score = 100 if ad_number and candidate_ad and ad_number == candidate_ad else 0
        score = max(name_score, (name_score * 0.7 + cycle_score * 0.2 + ad_score * 0.1))
        ranked.append((score, item))
    ranked.sort(key=lambda item: item[0], reverse=True)

    if not ranked or ranked[0][0] < 65:
        return {"kind": "new", "matched_id": None, "score": round(ranked[0][0], 1) if ranked else 0,
                "needs_human_choice": bool(ranked and ranked[0][0] >= 45), "related_cycle_id": None}

    score, winner = ranked[0]
    job = winner["job"]
    matched_id = str(job.get("id", Path(winner["path"]).stem))
    same_recruitment = score >= 82
    candidate_cycle = str(job.get("cycle", ""))
    if same_recruitment and cycle and candidate_cycle and cycle != candidate_cycle:
        return {"kind": "new_cycle", "matched_id": matched_id, "score": round(score, 1),
                "needs_human_choice": False, "related_cycle_id": matched_id}
    if (document_type == "corrigendum" and same_recruitment) or (same_recruitment and cycle == candidate_cycle):
        return {"kind": "patch", "matched_id": matched_id, "matched_path": winner["path"],
                "score": round(score, 1), "needs_human_choice": False, "related_cycle_id": None}
    return {"kind": "uncertain", "matched_id": matched_id, "matched_path": winner["path"],
            "score": round(score, 1), "needs_human_choice": True, "related_cycle_id": None}
