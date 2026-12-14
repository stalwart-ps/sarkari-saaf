from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import httpx
import typer
from rich.console import Console
from rich.table import Table

from parser.classify import classify_document
from parser.core import DATA_DIR, PARSER_DIR, analyze_pdf, ingest, ocr_pdf, read_config
from parser.extract import extract_groups
from parser.draft import write_draft
from parser.pipeline import run_pipeline
from parser.match import match_notification
from parser.route import route_pages
from parser.verify import verify_extractions
from parser.evaluate import evaluate as run_evaluation
from parser.watch import watch as run_watch

app = typer.Typer(no_args_is_help=True, help="Local evidence-first notification parser")
console = Console()


@app.command("ingest")
def ingest_pdf(source: str = typer.Argument(str(PARSER_DIR / "inbox"), help="PDF, folder, or allowlisted PDF URL")) -> None:
    """Hash and store a PDF or ingest every PDF in a folder (defaults to parser/inbox)."""
    folder = Path(source).expanduser()
    if not source.lower().startswith(("http://", "https://")) and folder.is_dir():
        files = sorted(folder.glob("*.pdf"))
        if not files:
            console.print(f"No PDF files found in {folder}")
            raise typer.Exit(code=1)
        for pdf in files:
            console.print(f"Stored: {ingest(str(pdf))}")
        return
    console.print(f"Stored: {ingest(source)}")


@app.command("analyze")
def analyze(source: Path = typer.Argument(..., exists=True, readable=True)) -> None:
    """Extract page text, tables, links, script stats, and preview renders."""
    result = analyze_pdf(source)
    console.print(f"Analyzed {len(result['pages'])} pages ({result['pdf_sha256'][:12]}…)")
    console.print(f"Cache: {PARSER_DIR / 'data' / 'work' / result['pdf_sha256'] / 'pages.json'}")


@app.command()
def ocr(source: Path = typer.Argument(..., exists=True, readable=True)) -> None:
    """OCR only scanned or legacy-font pages using installed eng+hin Tesseract data."""
    result = ocr_pdf(source)
    pages = [p["page"] for p in result["pages"] if p.get("text_source") == "ocr"]
    console.print(f"OCR completed for pages: {', '.join(map(str, pages)) if pages else 'none needed'}")


def _work_dir(source: Path) -> tuple[dict, Path]:
    analysis = analyze_pdf(source)
    work = DATA_DIR / "work" / analysis["pdf_sha256"]
    return analysis, work


@app.command("classify")
def classify(source: Path = typer.Argument(..., exists=True, readable=True)) -> None:
    """Classify a notification using evidence from its first two pages."""
    analysis, work = _work_dir(source)
    result, metadata = classify_document(analysis)
    destination = work / "classification.json"
    destination.write_text(json.dumps({"result": result.model_dump(mode="json"), "metadata": metadata},
                                      ensure_ascii=False, indent=2), encoding="utf-8")
    console.print(f"Document type: {result.document_type.value}; saved {destination}")


@app.command("route")
def route(source: Path = typer.Argument(..., exists=True, readable=True)) -> None:
    """Show the highest scoring pages for each extraction group."""
    analysis, _ = _work_dir(source)
    routed = route_pages(analysis, limit=read_config()["max_pages_per_call"])
    table = Table("Field group", "Pages")
    for group, pages in routed.items():
        table.add_row(group, ", ".join(str(page["page"]) for page in pages) or "none")
    console.print(table)


@app.command("extract")
def extract(
    source: Path = typer.Argument(..., exists=True, readable=True),
    groups: list[str] | None = typer.Option(None, "--group", help="Field group; repeat to select multiple"),
) -> None:
    """Run schema-constrained local LLM extraction by field group."""
    analysis, work = _work_dir(source)
    result = extract_groups(analysis, groups)
    destination = work / "extraction.json"
    destination.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    console.print(f"Extracted {len(result['groups'])} groups; saved {destination}")


@app.command("verify")
def verify(source: Path = typer.Argument(..., exists=True, readable=True)) -> None:
    """Verify extraction quotes, dates, numeric evidence, and sanity checks."""
    analysis, work = _work_dir(source)
    extraction_path = work / "extraction.json"
    if not extraction_path.is_file():
        console.print(f"Missing {extraction_path}; run `parse extract` first")
        raise typer.Exit(code=1)
    classification_path = work / "classification.json"
    classification = None
    if classification_path.is_file():
        classification = json.loads(classification_path.read_text(encoding="utf-8"))["result"]
    report = verify_extractions(
        analysis, json.loads(extraction_path.read_text(encoding="utf-8")), classification,
    )
    destination = work / "verification.json"
    destination.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    counts = {status: 0 for status in ("verified", "needs_review", "missing")}
    for group in report["groups"].values():
        for field in group["fields"].values():
            counts[field["status"]] += 1
    console.print(f"Verified: {counts['verified']} | Needs review: {counts['needs_review']} | Missing: {counts['missing']}")
    console.print(f"Report: {destination}")


@app.command("draft")
def draft(source: Path = typer.Argument(..., exists=True, readable=True)) -> None:
    """Write a reviewed-data draft using cached extraction and verification results."""
    analysis, work = _work_dir(source)
    extraction_path = work / "extraction.json"
    verification_path = work / "verification.json"
    if not extraction_path.is_file() or not verification_path.is_file():
        console.print("Missing extraction/verification cache; run `parse extract` then `parse verify` first")
        raise typer.Exit(code=1)
    extraction = json.loads(extraction_path.read_text(encoding="utf-8"))
    verification = json.loads(verification_path.read_text(encoding="utf-8"))
    meta_path = DATA_DIR / "pdfs" / f"{analysis['pdf_sha256']}.meta.json"
    ingest_meta = json.loads(meta_path.read_text(encoding="utf-8")) if meta_path.is_file() else None
    destination = write_draft(analysis, extraction, verification, ingest_meta)
    console.print(f"Draft artifacts: {destination}")


@app.command("match")
def match(source: Path = typer.Argument(..., exists=True, readable=True)) -> None:
    """Compare verified document metadata with jobs and existing drafts."""
    _, work = _work_dir(source)
    verification_path = work / "verification.json"
    if not verification_path.is_file():
        console.print("Missing verification cache; run `parse verify` first")
        raise typer.Exit(code=1)
    verification = json.loads(verification_path.read_text(encoding="utf-8"))
    classification = verification.get("classification", {})
    result = match_notification(classification, classification.get("document_type"))
    console.print_json(json.dumps(result, ensure_ascii=False))


@app.command("run")
def run(source: Path = typer.Argument(..., exists=True, readable=True)) -> None:
    """Run analyze → classify → extract → verify → match → draft for one PDF."""
    try:
        destination = run_pipeline(source)
    except RuntimeError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    console.print(f"Draft artifacts: {destination}")


@app.command("review")
def review(port: int = typer.Option(4400, min=1024, max=65535, help="Local review UI port")) -> None:
    """Start the local review and explicit publish UI on loopback only."""
    from parser.review.server import serve
    serve(port)


@app.command("eval")
def eval_command(model: str | None = typer.Option(None, "--model", help="Override both configured Ollama models")) -> None:
    """Score local synthetic evaluation cases against their expected fields."""
    try:
        result = run_evaluation(model)
    except RuntimeError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1) from exc
    totals = result["result"]["totals"]
    console.print(f"Model: {result['result']['model']} | correct {totals['correct']} | "
                  f"verified wrong {totals['wrong_verified']} | missing {totals['missing']} | "
                  f"flagged {totals['flagged_review']} | accuracy {totals['accuracy']}")
    console.print(f"Results: {result['path']}")


@app.command("watch")
def watch_command(
    run: bool = typer.Option(False, "--run", help="Run the parser pipeline on newly downloaded PDFs"),
    delay: float = typer.Option(2.0, min=0.0, help="Seconds between polite requests"),
) -> None:
    """Check configured official listing pages and save unseen PDFs to parser/inbox."""
    found = run_watch(run_new=run, delay=delay)
    console.print(f"Watcher finished; {len(found)} new PDF(s)")


@app.command()
def doctor() -> None:
    """Check Python tooling, Ollama, and OCR executables."""
    config = read_config()
    checks: list[tuple[str, str]] = [
        ("Python", f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"),
        ("uv", "OK" if shutil.which("uv") else "MISSING — install uv"),
        ("Tesseract", "checking"),
        ("ocrmypdf", "OK" if shutil.which("ocrmypdf") else "MISSING — run uv sync"),
        ("Shared allowlist", "OK" if (PARSER_DIR.parent / "shared" / "allowed-domains.json").is_file() else "MISSING — restore shared/allowed-domains.json"),
        ("Shared job schema", "OK" if (PARSER_DIR.parent / "shared" / "job.schema.json").is_file() else "MISSING — run npm run export-schema"),
    ]
    tesseract = shutil.which("tesseract")
    if tesseract:
        try:
            langs = subprocess.run([tesseract, "--list-langs"], capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=10)
            installed_langs = set(langs.stdout.splitlines()[1:])
            missing_langs = {"eng", "hin"} - installed_langs
            tess_info = "OK (eng + hin)" if not missing_langs else f"MISSING language data: {', '.join(sorted(missing_langs))}"
        except (OSError, subprocess.SubprocessError):
            tess_info = "installed; language check failed"
    else:
        tess_info = "MISSING — install Tesseract with eng+hin data"
    checks[2] = ("Tesseract", tess_info)
    npm = shutil.which("npm.cmd") or shutil.which("npm")
    if npm:
        try:
            validation = subprocess.run([npm, "run", "validate"], cwd=PARSER_DIR.parent,
                                        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120)
            checks.append(("Website validation", "OK" if validation.returncode == 0 else "FAILED — run npm run validate"))
        except (OSError, subprocess.TimeoutExpired):
            checks.append(("Website validation", "FAILED — run npm run validate manually"))
    else:
        checks.append(("Website validation", "SKIPPED — npm not found"))
    try:
        response = httpx.get(config["ollama_host"].rstrip("/") + "/api/tags", timeout=3)
        response.raise_for_status()
        installed = {model["name"] for model in response.json().get("models", [])}
        wanted = {config["text_model"], config["vision_model"]}
        missing = wanted - installed
        info = ("reachable; pull: " + ", ".join(f"ollama pull {model}" for model in sorted(missing))) if missing else "reachable; configured models installed"
        if config["text_model"] in installed:
            schema = {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]}
            try:
                generated = httpx.post(
                    config["ollama_host"].rstrip("/") + "/api/generate",
                    json={"model": config["text_model"], "prompt": 'Return JSON {"ok":true}.',
                          "format": schema, "stream": False,
                          "options": {"temperature": 0, "num_ctx": min(config["num_ctx"], 2048)}},
                    timeout=min(config["request_timeout_s"], 90),
                )
                generated.raise_for_status()
                payload = json.loads(generated.json().get("response", "{}"))
                info += "; schema generation OK" if payload.get("ok") is True else "; schema generation returned unexpected JSON"
            except (httpx.HTTPError, ValueError, KeyError):
                info += "; schema generation FAILED — check model support and Ollama logs"
        checks.append(("Ollama", info))
    except (httpx.HTTPError, ValueError):
        checks.append(("Ollama", f"unreachable at {config['ollama_host']} — start Ollama"))
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            gpu = subprocess.run([nvidia_smi, "--query-gpu=name,memory.total", "--format=csv,noheader"],
                                 capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=5, check=True).stdout.strip()
            checks.append(("NVIDIA GPU", gpu or "detected; details unavailable"))
        except (OSError, subprocess.SubprocessError):
            checks.append(("NVIDIA GPU", "detected; VRAM query failed"))
    else:
        checks.append(("NVIDIA GPU", "nvidia-smi not found; VRAM check skipped"))
    table = Table("Check", "Result")
    for label, result in checks:
        table.add_row(label, result)
    console.print(table)


if __name__ == "__main__":
    app()
