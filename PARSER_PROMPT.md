# Phase 6: Notification PDF parser (local LLM, human-reviewed)

> This is an addition to the existing website in this repo. Read the repo first (`AGENTS.md`/spec, `src/content.config.ts`, `src/config/allowedDomains.ts`, the sample job YAMLs, and the `scripts/` folder) so the parser produces exactly what the website expects. Work in the phases at the bottom, and stop after each one to report.

## 1. Goal

Build a tool in a new top-level folder, **`parser/`**, that turns official Indian government recruitment notification PDFs into **draft job YAML files** for the website, using a **local LLM running on my machine** (6 GB VRAM GPU, via Ollama).

The flow: **PDF in → text/OCR → structured extraction with evidence → automatic verification → draft YAML + report → I review in a local web UI → approved file is published to `src/content/jobs/`.**

## 2. Rules that are NOT negotiable

1. **Never publish automatically.** The parser only writes drafts to `parser/drafts/`. Files reach `src/content/jobs/` only when I approve them in the review UI (or with an explicit `publish` command).
2. **Every extracted value needs evidence**: the page number and the exact quote from the PDF it came from. Values without verifiable evidence are set to `null` and flagged `NEEDS REVIEW`. Never guess, infer from general knowledge, or "fill in typical values".
3. **The LLM does not produce URLs or final dates.** URLs come from the PDF itself (link annotations + regex on the text) and must pass the allowlist. For dates, the model returns the **raw date text as written** (e.g. `15.03.2027`, `15th March, 2027`); Python code parses it into ISO. Numbers (fees, vacancies, ages) must appear as digits inside the quote.
4. **Everything runs locally.** No cloud APIs, no telemetry. PDFs and outputs stay on my disk.
5. **The website build must not be affected.** The parser is Python, lives in `parser/`, is excluded from the Astro build, and Cloudflare Pages never runs it.
6. Ask before adding any dependency not listed here.

## 3. Hardware reality: design for a small model

My GPU has **6 GB VRAM**. That means a ~4–8B model at 4-bit quantization and a **small context window** (assume a 4k–8k token budget per call). Design around that:

- **Never send a whole notification in one call.** Notifications are 20–60 pages. Split extraction into **field groups** (see §6) and send each call only the few pages relevant to that group.
- **Keep one model loaded.** Prefer a single multimodal model for both text and image calls so Ollama doesn't swap models in and out of VRAM. Make text and vision model names separate config values anyway.
- **Temperature 0**, JSON-schema-constrained output via Ollama's `format` parameter (pass the Pydantic model's `model_json_schema()`), and also include the schema in the prompt. Still validate with Pydantic and retry once with the validation error if parsing fails.
- **Cache every stage** by PDF hash + stage version, so re-running after a code change only redoes what changed.
- Process PDFs one at a time with clear progress output. Speed matters less than accuracy.

**Model config** lives in `parser/config.yaml`:
```yaml
ollama_host: http://localhost:11434
text_model: qwen3.5:4b        # placeholder; verify with `ollama list`
vision_model: qwen3.5:4b      # same model if multimodal, to avoid swapping
num_ctx: 8192
temperature: 0
request_timeout_s: 300
max_pages_per_call: 3
```
Do **not** assume these tags exist. The `doctor` command (below) must check what is installed and tell me what to `ollama pull`. Good candidates to suggest for 6 GB: a Qwen 3.5 4B multimodal build, Qwen3-VL 8B at Q4 (tight fit; keep context small), and Gemma or MiniCPM-V small vision models. Make swapping models a one-line config change, and let the eval harness (§9) compare them.

## 4. Stack

- **Python 3.11+**, managed with **uv** (`parser/pyproject.toml`). Must work on **Windows and Linux**.
- **PyMuPDF** (text, page rendering, link annotations, text search with bounding boxes)
- **pdfplumber** (table extraction)
- **ocrmypdf** + **Tesseract** with `eng` and `hin` language data (system dependencies; document install steps for Windows and Linux in `parser/README.md`)
- **Pydantic v2** (extraction schemas and validation)
- **ollama** Python client
- **rapidfuzz** (quote verification)
- **ruamel.yaml** (write YAML with comments)
- **httpx** (fetching listing pages/PDFs)
- **typer** (CLI), **rich** (progress/output)
- **FastAPI** + **Jinja2** + a little vanilla JS for the local review UI (no React, no build step)
- **pytest**; **reportlab** only for generating synthetic test PDFs

## 5. Shared config with the website

- Move the allowed-domain list into **`shared/allowed-domains.json`** and update `src/config/allowedDomains.ts` to read from it, so the website and parser use one source of truth. Keep the website's validation behavior identical.
- Export the website's job schema to **`shared/job.schema.json`** (use Zod's built-in JSON Schema export if the installed Zod version supports it, otherwise `zod-to-json-schema`) via `npm run export-schema`, and run it as part of `validate`. The parser validates every draft against this file, and its final-step check also runs the website's `npm run validate` on the draft.
- Make sure Astro ignores `parser/` and `shared/` paths that aren't imported, and add parser data folders to `.gitignore` (see §10).

## 6. Pipeline (each stage is a CLI subcommand; `parse run <pdf>` does them all)

All commands are run as `uv run parse <command>` from `parser/`, plus convenience npm scripts at the repo root (`npm run parse -- <args>`).

### 6.1 `ingest`
- Input: a PDF path, a folder (default `parser/inbox/`), or a URL.
- Compute SHA-256, copy to `parser/data/pdfs/<sha>.pdf`, write `meta.json` (source URL if known, original filename, ingest time). Skip duplicates.

### 6.2 `analyze`: per-page understanding
For each page, record in `parser/data/work/<sha>/pages.json`:
- extracted text (PyMuPDF), character count, and a **text quality score**
- **script detection**: proportion of Latin, Devanagari Unicode, and other characters
- **legacy Hindi font detection**: pages whose text is Latin-script gibberish with a low English-word hit rate (from Kruti Dev and similar fonts) are marked `legacy_font`. Use a small English wordlist bundled in the repo.
- classification: `text_ok` / `scanned` (little or no text) / `legacy_font`
- language: `en` / `hi` / `mixed`. Many notifications have a Hindi half and an English half; **prefer the English pages** for extraction when both exist, and record the pairing if detectable.
- tables found by pdfplumber, converted to Markdown
- link annotations and URLs found by regex (with page numbers)
- rendered PNG at 200 DPI (for the review UI and vision calls), cached

### 6.3 `ocr`
- OCR only pages marked `scanned` or `legacy_font`, using Tesseract `eng+hin` (via ocrmypdf on those pages, or Tesseract on the rendered image at 300 DPI). Store OCR text separately and mark the page's text source as `ocr`.
- Expect OCR text to be imperfect. Verification thresholds (§6.7) are slightly looser for OCR pages, and the report says which values came from OCR.

### 6.4 `classify`: what kind of document is this?
One small LLM call on the first 2 pages (plus title-like text) → one of: `new_notification`, `corrigendum` (date extension, vacancy revision, correction), `admit_card_notice`, `answer_key_notice`, `result_notice`, `other`. Also extract organization, recruitment name, cycle/year, and advertisement number, each with evidence.

### 6.5 `route`: pick pages for each field group
Build a keyword index over pages, in **English and Hindi**. Score pages per field group and send only the top `max_pages_per_call` pages to each extraction call (table Markdown included). Starter keywords (put them in `parser/keywords.yaml` so I can edit them):

| Field group | Example keywords |
|---|---|
| dates | important dates, schedule, last date, closing date, महत्वपूर्ण तिथि, अंतिम तिथि |
| vacancies | vacancy, posts, number of posts, category-wise, रिक्ति, पदों |
| eligibility | age limit, as on, relaxation, educational qualification, आयु सीमा, शैक्षणिक योग्यता |
| fees | application fee, fee, exempted, payment, शुल्क |
| selection | selection process, stages, physical, medical, चयन प्रक्रिया |
| exam_pattern | scheme of examination, marks, duration, negative marking, परीक्षा योजना |
| syllabus | syllabus, topics, पाठ्यक्रम |
| documents_uploads | documents, photograph, signature, KB, pixels, upload |
| how_to_apply | how to apply, online application, registration, correction, edit |
| helpline | helpline, contact, email, phone |

### 6.6 `extract`: one LLM call per field group
- Each field group has its own Pydantic model in `parser/schemas/`, mirroring the corresponding part of the website schema, but with **every leaf value wrapped**:
  ```python
  class Evidence(BaseModel):
      page: int            # 1-based page number in the PDF
      quote: str           # exact text copied from the page, short (≤ 300 chars)

  class Field[T](BaseModel):
      value: T | None      # None if the document doesn't say
      raw: str | None      # raw text as written (required for dates and numbers)
      evidence: Evidence | None
  ```
- The prompt for each group (stored in `parser/prompts/<group>.md`, not hardcoded) must state: extract only what the provided pages say; return `null` when not stated; copy quotes exactly; never convert or normalize dates (return raw text); the pages are from an official Indian government recruitment notification.
- **Vision calls**: if a group's top pages are `scanned`, or contain tables that pdfplumber failed to parse cleanly (empty cells, merged-column garbage), send the page image(s) to the vision model *in addition to* the text. Record which calls used vision.
- **Syllabus** can be long: extract it as subject → topics lists in multiple calls if needed (paginate through syllabus pages), then merge.

### 6.7 `verify`: deterministic checks in code (the anti-hallucination layer)
For every extracted field:
1. **Quote check**: normalize whitespace, case, Unicode, and common OCR confusions (`0/O`, `1/l/I`, `rn/m`); then `rapidfuzz.fuzz.partial_ratio(quote, page_text)` must be ≥ 92 for text pages and ≥ 85 for OCR pages, **on the cited page**. Otherwise → `NEEDS REVIEW`, value set to null in the draft (the original model output stays in the report).
2. **Value-in-quote check**: for numbers, the digits must appear in the quote; for dates, `raw` must appear in the quote.
3. **Date parsing in code**: support `dd.mm.yyyy`, `dd/mm/yyyy`, `dd-mm-yyyy`, `dd Month yyyy`, `ddth Month, yyyy`, `Month dd, yyyy`, two-digit years, and date ranges ("17.03.2027 to 20.03.2027"). Ambiguous → `NEEDS REVIEW`. Unit-test this thoroughly.
4. **Sanity rules**: application end after start; correction window after application end (warn, don't fail); age min < age max and both within 14–60; fees 0–5000; vacancies are positive integers; cycle year within ±2 years of today.
5. **URLs**: take only URLs found in the PDF (annotations or text), de-duplicate, and keep only allowlisted domains (others listed in the report as "found but not allowed"). Map URLs to link `stage`s with keyword rules plus a small LLM call if unclear, with evidence. `lastVerified` is **left empty**; it gets set only when the website's `check-links` script verifies the URL.

Each field ends up with a status: `verified`, `needs_review`, or `missing`.

### 6.8 `match`: new job or update to an existing one?
- Compare classify output (organization, recruitment name, cycle, advertisement number) against existing files in `src/content/jobs/` and existing drafts, using fuzzy matching.
- **`new_notification`** with no match → new draft with a suggested `id` like `<org-slug>-<recruitment-slug>-<cycle>`.
- **`corrigendum`** or notices matching an existing job → produce a **patch draft**: field-level diff (old → new) plus a suggested `updates` entry ("Last date extended to 22 Mar 2027"). Never create a duplicate job for a corrigendum.
- A different cycle of an existing recruitment (e.g. 2027 vs 2026) is a **new job**, and both files get each other in `relatedCycles`.
- Uncertain match → ask in the review UI ("Is this an update to X or a new posting?").

### 6.9 `draft`: write outputs
For each PDF, write to `parser/drafts/<id>/`:
- `<id>.yaml`: a draft in the **exact website schema**, with `sample: false`, `status: auto`, `sources:` set to the PDF's official URL (if known), and a ruamel comment on each field like `# p.4: "Last date for online application: 15.03.2027"` or `# NEEDS REVIEW: quote not found on cited page`.
- `<id>.report.json` and `<id>.report.md`: per-field status, evidence, which pages used OCR or vision, rejected values with reasons, URLs found but not allowed, sanity warnings, model name and settings, timings.
- For patches: `<id>.patch.json` with the diff.
Then validate the draft against `shared/job.schema.json` (null-tolerant draft mode) and report any problems.

## 7. Review UI: `parse review`

A local web app at `http://localhost:4400`, styled with the **same bold, flat design tokens as the website** (reuse the CSS custom properties; no gradients, no glassmorphism).

- **Queue page**: drafts waiting for review, with counts of verified / needs-review / missing fields and document type (new / corrigendum).
- **Draft page**: two columns.
  - Left: the PDF page image. Clicking a field jumps to its cited page and **highlights the quote** (find the quote's bounding boxes with PyMuPDF `search_for`, fuzzy fallback, and draw overlay rectangles).
  - Right: fields grouped like the website's job page, each with a status color, editable value, evidence quote, and buttons: ✔ accept, ✎ edit, ✖ clear. `needs_review` fields are listed first.
  - For patches: a diff view of the existing job vs proposed changes, accepting changes one at a time.
- **Publish button**: enabled only when no `needs_review` fields remain (missing fields are fine). It writes the final YAML to `src/content/jobs/<id>.yaml` (or applies the patch), keeps the human-reviewed values, removes parser comments (or keeps a clean `# source: p.N` comment, configurable), runs `npm run validate` and the website link checker for that file only, and shows the results. On failure, nothing is written.
- Keep an audit log in `parser/data/audit.jsonl` (what was accepted, edited, or published, and when).

## 8. Watcher (optional fetching): `parse watch`

- `parser/sources.yaml` lists official "notifications/what's new" pages per organization (I'll fill in real URLs; ship it with commented examples only, **no invented URLs**).
- For each source: fetch politely (realistic User-Agent, 1 request at a time, delays, timeouts, retries), find PDF links, keep only allowlisted domains, download new PDFs (by URL + hash) into `parser/inbox/` with their source URL recorded.
- Prints a summary and can run the full pipeline on new files (`--run`).
- This runs on **my machine**, not in GitHub Actions (the model is local). Document how to schedule it daily with Windows Task Scheduler and with cron.

## 9. Evaluation harness: `parse eval`

Accuracy is the whole point, so measure it.
- `parser/eval/cases/<case-name>/` contains `input.pdf` and `expected.yaml` (correct values that I write by hand for real notifications).
- `parse eval` runs the pipeline on every case and reports, per field group and overall: correct, wrong (the dangerous kind), missing, and flagged-for-review. **Wrong values that passed verification** are reported separately and prominently. That number should be near zero.
- `--model <tag>` to compare models on the same cases, with results saved to `parser/eval/results/<timestamp>-<model>.json` and a summary table.
- Ship **2–3 synthetic cases** generated with reportlab (obviously fake recruitment, bilingual Hindi/English pages, a fee table, a dates table, one scanned-style image page, one corrigendum) so the harness and tests work before I add real ones. Real cases are mine to add.

## 10. Folder layout

```
parser/
  pyproject.toml
  README.md               # install (Ollama, models, Tesseract eng+hin, uv) for Windows + Linux, usage, workflow
  config.yaml
  keywords.yaml
  sources.yaml
  prompts/                # one .md prompt per field group + classify + link-stage
  src/parser/
    cli.py
    ingest.py analyze.py ocr.py classify.py route.py extract.py verify.py match.py draft.py
    dates.py              # Indian date parsing
    llm.py                # Ollama client wrapper: schema format, retries, timeouts, caching
    schemas/              # Pydantic models per field group + Evidence/Field
    review/               # FastAPI app, templates, static css/js
    watch.py
    eval.py
  tests/
  eval/cases/  eval/results/
  inbox/                  # gitignored
  data/                   # gitignored (pdfs, work cache, renders, audit log)
  drafts/                 # gitignored
shared/
  allowed-domains.json
  job.schema.json
```

## 11. `parse doctor`

Checks and prints a clear checklist with fixes:
- Python and uv versions, Ollama reachable, configured models installed (suggest `ollama pull` commands if not), whether the model supports images
- a tiny test generation with schema-constrained output (reports tokens/sec)
- Tesseract installed with `eng` and `hin`, ocrmypdf available
- GPU and VRAM detected if possible (`nvidia-smi`), with a warning if `num_ctx` is likely too large for the VRAM
- `shared/` files present, `npm run validate` works

## 12. Quality bar
- Type hints everywhere, `ruff` + `mypy` clean (add them as dev dependencies).
- Unit tests: date parsing (lots of formats), quote verification, legacy-font detection, URL allowlisting, routing, match logic, YAML draft writing, and a full pipeline test on a synthetic PDF with the LLM **mocked**.
- One optional integration test marked `@pytest.mark.ollama` that runs against the real local model.
- Clear errors: if Ollama is down or a model is missing, say exactly what to run.

## 13. Phases — stop and report after each

**Phase 6.1: Foundation.** `parser/` scaffold with uv, config, `doctor`, `ingest`, `analyze` (text, script/legacy-font detection, tables, links, renders), `ocr`, shared allowlist refactor + schema export, synthetic test PDFs, unit tests.

**Phase 6.2: Extraction + verification.** `classify`, `route`, `extract` (text + vision fallback), `verify`, Indian date parsing, the Ollama wrapper with caching and retries. Show me the extraction results on the synthetic PDFs.

**Phase 6.3: Drafts + matching.** `match` (new vs corrigendum vs new cycle), `draft` (commented YAML, reports, patch files), schema validation of drafts, `parse run` end to end.

**Phase 6.4: Review UI + publish.** FastAPI review app with page images, quote highlighting, editing, patch diff view, and safe publish (validate + link check, audit log).

**Phase 6.5: Eval + watcher.** `parse eval` with model comparison, `parse watch` with `sources.yaml`, scheduling docs, final README.

At each stop, tell me: what was built, exact commands to try it, which models you tested with and how fast/accurate they were, decisions I should know about, and anything you're unsure of.
