from __future__ import annotations

import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import fitz
import httpx
import pdfplumber
from ruamel.yaml import YAML

ROOT = Path(__file__).resolve().parents[3]
PARSER_DIR = ROOT / "parser"
DATA_DIR = PARSER_DIR / "data"
STAGE_VERSION = "analyze-v1"


def load_domains() -> dict[str, list[str]]:
    with (ROOT / "shared" / "allowed-domains.json").open(encoding="utf-8") as stream:
        return json.load(stream)


def allowed_url(url: str, *, sample_mode: bool = False) -> bool:
    try:
        host = (urlparse(url).hostname or "").lower().rstrip(".")
    except ValueError:
        return False
    if not host:
        return False
    domains = load_domains()
    sample = any(host == d or host.endswith("." + d) for d in domains["sampleOnly"])
    if sample:
        return sample_mode
    return any(host == d or host.endswith("." + d) for d in domains["explicit"]) or any(
        host.endswith(suffix) and len(host) > len(suffix) for suffix in domains["suffixes"]
    )


def _scripts(text: str) -> dict[str, float]:
    counts = {"latin": 0, "devanagari": 0, "other": 0}
    for char in text:
        if char.isspace():
            continue
        code = ord(char)
        if 0x0900 <= code <= 0x097F or 0xA8E0 <= code <= 0xA8FF:
            counts["devanagari"] += 1
        elif char.isascii() and char.isalpha():
            counts["latin"] += 1
        else:
            counts["other"] += 1
    total = max(1, sum(counts.values()))
    return {name: round(count / total, 4) for name, count in counts.items()}


def _quality(text: str) -> float:
    chars = [char for char in text if not char.isspace()]
    if not chars:
        return 0.0
    latin_words = re.findall(r"[A-Za-z]{2,}", text)
    alpha = sum(char.isalpha() for char in chars)
    if not alpha:
        return 0.0
    printable_ratio = sum(char.isprintable() for char in chars) / len(chars)
    word_score = 0.5 + min(1.0, len(latin_words) / 80) * 0.5
    return round(printable_ratio * word_score, 3)


def _looks_legacy_font(text: str) -> bool:
    words = re.findall(r"[A-Za-z]{2,}", text.lower())
    if len(words) < 20:
        return False
    wordlist = (PARSER_DIR / "assets" / "english_words.txt").read_text(encoding="utf-8").splitlines()
    known = set(wordlist)
    latin_ratio = _scripts(text)["latin"]
    english_hit_rate = sum(word in known for word in words) / len(words)
    return latin_ratio > 0.75 and english_hit_rate < 0.12


def _extract_urls(text: str, annotations: list[dict]) -> list[str]:
    found = re.findall(r"https?://[^\s<>\]\[(){}\"']+", text, flags=re.I)
    found.extend(link.get("uri", "") for link in annotations)
    return sorted({url.rstrip(".,;:") for url in found if url.startswith(("http://", "https://"))})


def analyze_pdf(pdf_path: Path) -> dict:
    sha = hashlib.sha256(pdf_path.read_bytes()).hexdigest()
    work = DATA_DIR / "work" / sha
    renders = work / "renders"
    renders.mkdir(parents=True, exist_ok=True)
    cache = work / "pages.json"
    if cache.exists():
        saved = json.loads(cache.read_text(encoding="utf-8"))
        if saved.get("stage_version") == STAGE_VERSION:
            return saved

    output_pages = []
    pdf = fitz.open(pdf_path)
    with pdfplumber.open(pdf_path) as table_pdf:
        for index, page in enumerate(pdf):
            text = page.get_text("text")
            script = _scripts(text)
            legacy = len(text) > 100 and _looks_legacy_font(text)
            classification = "scanned" if len(text.strip()) < 35 else "legacy_font" if legacy else "text_ok"
            extracted_tables = table_pdf.pages[index].extract_tables()
            markdown_tables = [
                "\n".join("| " + " | ".join(cell or "" for cell in row) + " |" for row in table)
                for table in extracted_tables if table
            ]
            page_number = index + 1
            page.get_pixmap(matrix=fitz.Matrix(200 / 72, 200 / 72), alpha=False).save(
                renders / f"page-{page_number:03}.png"
            )
            language = (
                "mixed" if script["latin"] > 0.08 and script["devanagari"] > 0.08
                else "hi" if script["devanagari"] > 0.2 else "en"
            )
            output_pages.append({
                "page": page_number, "text": text, "char_count": len(text),
                "quality": _quality(text), "scripts": script,
                "classification": classification, "language": language,
                "tables_markdown": markdown_tables,
                "urls": _extract_urls(text, page.get_links()),
                "render": f"renders/page-{page_number:03}.png",
            })
    result = {"pdf_sha256": sha, "stage_version": STAGE_VERSION, "pages": output_pages}
    cache.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def ocr_pdf(pdf_path: Path) -> dict:
    """Run Tesseract only for scanned/legacy pages; preserve OCR as a separate layer."""
    executable = shutil.which("tesseract")
    if not executable:
        raise RuntimeError("Tesseract is not installed or is missing from PATH")
    result = analyze_pdf(pdf_path)
    sha = result["pdf_sha256"]
    work = DATA_DIR / "work" / sha
    pdf = fitz.open(pdf_path)
    for record in result["pages"]:
        if record["classification"] not in {"scanned", "legacy_font"}:
            continue
        page = pdf[record["page"] - 1]
        render = work / "renders" / f"ocr-page-{record['page']:03}.png"
        page.get_pixmap(matrix=fitz.Matrix(300 / 72, 300 / 72), alpha=False).save(render)
        completed = subprocess.run(
            [executable, str(render), "stdout", "-l", "eng+hin"],
            check=True, capture_output=True, text=True,
        )
        ocr_text = completed.stdout
        (work / f"page-{record['page']:03}.ocr.txt").write_text(ocr_text, encoding="utf-8")
        record["ocr_text"] = ocr_text
        record["text_source"] = "ocr"
    cache = work / "pages.json"
    cache.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result


def ingest(source: str) -> Path:
    source_url: str | None = None
    path = Path(source).expanduser()
    if source.lower().startswith(("http://", "https://")):
        if not allowed_url(source):
            raise ValueError("PDF source URL is outside the shared official-domain allowlist")
        response = httpx.get(source, timeout=30, follow_redirects=True)
        response.raise_for_status()
        if not allowed_url(str(response.url)):
            raise ValueError(f"PDF download redirected outside the allowlist: {response.url}")
        if not response.content.startswith(b"%PDF-"):
            raise ValueError("URL response is not a PDF file")
        content = response.content
        source_url = str(response.url)
        original_name = Path(urlparse(source).path).name or "download.pdf"
    else:
        if not path.is_file() or path.suffix.lower() != ".pdf":
            raise ValueError("ingest expects a local PDF file or an allowlisted official PDF URL")
        content = path.read_bytes()
        original_name = path.name
        sidecar = path.with_suffix(".meta.json")
        if sidecar.is_file():
            try:
                inherited_metadata = json.loads(sidecar.read_text(encoding="utf-8"))
                source_url = inherited_metadata.get("source_url")
                original_name = inherited_metadata.get("original_filename") or original_name
            except (json.JSONDecodeError, OSError):
                inherited_metadata = {}
        else:
            inherited_metadata = {}
    if source.lower().startswith(("http://", "https://")):
        inherited_metadata = {}
    digest = hashlib.sha256(content).hexdigest()
    destination = DATA_DIR / "pdfs" / f"{digest}.pdf"
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        destination.write_bytes(content)
    metadata_path = destination.with_suffix(".meta.json")
    existing_metadata: dict = {}
    if metadata_path.is_file():
        try:
            existing_metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            existing_metadata = {}
    metadata = {
        **existing_metadata,
        **inherited_metadata,
        "sha256": digest,
        "source_url": source_url or existing_metadata.get("source_url"),
        "original_filename": original_name,
    }
    metadata_path.write_text(json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf-8")
    return destination


def read_config() -> dict:
    return YAML(typ="safe").load((PARSER_DIR / "config.yaml").read_text(encoding="utf-8"))
