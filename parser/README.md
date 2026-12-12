# Sarkari Saaf notification parser

This is a local-only, evidence-first parser. It does not publish drafts to the website. PDF files,
renders, caches, and drafts are stored under `parser/data/` and `parser/drafts/` (gitignored).

## Setup

- Install Python 3.11+.
- Install [Ollama](https://ollama.com/) locally. The configured model tags are placeholders; use
  `ollama list` to inspect installed models and edit `config.yaml` accordingly.
- Install Tesseract OCR with English (`eng`) and Hindi (`hin`) language data, plus OCRmyPDF.
  On Windows, install Tesseract and OCRmyPDF using their official installers/package guidance and
  ensure both executables are on `PATH`. On Linux, install `tesseract-ocr`, `tesseract-ocr-eng`,
  `tesseract-ocr-hin`, and `ocrmypdf` from the distribution packages.
- From this directory, install the package with `python -m pip install -e .`, then run `parse doctor`.

## Current commands

```sh
parse doctor
parse ingest path/to/notification.pdf
parse ingest https://<verified-allowlisted-host>/<notification.pdf>
parse ingest                         # ingest PDFs in parser/inbox/
parse analyze path/to/notification.pdf
parse ocr path/to/notification.pdf
parse classify path/to/notification.pdf
parse route path/to/notification.pdf
parse extract path/to/notification.pdf
parse extract path/to/notification.pdf --group dates --group eligibility
parse verify path/to/notification.pdf
parse match path/to/notification.pdf
parse draft path/to/notification.pdf
parse run path/to/notification.pdf
parse review
```

`analyze` hashes and caches PDF page text, script ratios, a text quality estimate, page language,
classification (`text_ok`, `scanned`, `legacy_font`), extracted tables, discovered URLs, and 200 DPI
page renders. Results are cached by PDF SHA-256 and analysis stage version. `ocr` only invokes
Tesseract on pages classified as scanned or legacy-font and stores its output separately. Nothing
here calls a cloud service or writes into `src/content/jobs/`.

## Phase 6.2 extraction

Classification uses the first two pages. Routing scores pages using editable English and Hindi
keywords in `keywords.yaml`; extraction sends only the top configured number of pages to a separate
schema-constrained Ollama call for each field group. Calls use temperature 0, cache by PDF, stage,
prompt, model, settings, and image content, and retry once when JSON/Pydantic validation fails.
Scanned/legacy-font pages and suspicious tables include their page render in the vision request.

`verify` compares every supplied quote against its cited page, checks number/date evidence, parses
dates in Python, and writes `verification.json` beside the page cache. Values without verified
evidence are set to null and marked `needs_review`. This report is review material, not a job file.
Ollama requests go only to the local host configured in `config.yaml`; model tags remain placeholders
until replaced with installed tags. Extraction reports record model, settings, elapsed time, token
counts when Ollama returns them, attempts, and vision use.

## Phase 6.3 drafts

`run` reuses cached classification and extraction output when available, then verifies, matches, and
writes artifacts only under `parser/drafts/<id>/`. A new notice gets commented YAML plus JSON and
Markdown reports; a likely corrigendum or same-cycle notice gets a field diff patch. Uncertain matches
are marked for human choice. The draft validator reads `shared/job.schema.json` in null-tolerant mode
so missing evidence remains reviewable. It also runs the website `npm run validate` against an
isolated draft path and records the result; incomplete drafts can fail the full website schema until
a reviewer fills required fields. Nothing in this phase writes to `src/content/jobs/`.

## Phase 6.4 review and publish

Start `parse review` to open `http://127.0.0.1:4400`. The UI is bound to loopback only and uses the
Python standard library HTTP bridge for the FastAPI app, so no extra server dependency is needed.
Reviewers can inspect the cited page image, accept/edit/clear extracted values, edit the full job JSON,
and accept patch changes individually. Publish runs `npm run validate` and `npm run check-links` on
an isolated temporary YAML file; a failed check leaves `src/content/jobs/` untouched. Verified links
receive an Asia/Kolkata `lastVerified` date only after a successful check. Actions are appended to
`parser/data/audit.jsonl`.

The shared official-domain list is `../shared/allowed-domains.json`; `example.gov.in` remains sample
only. `sources.yaml` includes the official HPRCA latest notices, HPPSC home/notifications, the HP
Government vacancies page, and the HP Health and Family Welfare notices page. Each fetched PDF keeps
its source URL, original filename, listing page, and source label through ingestion into the draft
metadata. The watcher recognizes direct `.pdf` links and the official HPRCA/HPPSC PDF-viewer
endpoints, then confirms the response body is a PDF before storing it.

OCR is an optional local executable stage. OCRmyPDF is included for the full pipeline, while the
first foundation command uses Tesseract directly on page renders so it can retain per-page results.

## Phase 6.5 evaluation and watcher

`parser/eval/cases/` contains three fictional fixtures: a Hindi/English notice with dates and fees,
a corrigendum extending an application date, and an image-only scanned page. Generate or refresh
the deterministic PDFs from this directory with `python generate_synthetic.py`. Each case has an
`expected.yaml`. All seed content is marked sample and uses only the reserved `example.gov.in`
domain where a domain is shown.

Run `parse eval` to evaluate the configured local model, or `parse eval --model <installed-tag>` to
compare another installed Ollama model. The override is used for both text and vision requests and
does not rewrite `config.yaml`. Results are saved in the ignored `parser/eval/results/` directory.
The summary separates correct, missing, review-flagged, and verified-wrong fields; verified-wrong
values are especially important because they passed evidence checks but differ from the fixture.
Accuracy counts only exact normalized matches as correct. Model evaluation has not been run until
Ollama and the selected models are installed.

### Local listing watcher

Add further verified HTTPS official listing pages to `parser/sources.yaml`, after checking each host
against `../shared/allowed-domains.json`. The watcher fetches sources serially, follows redirects
only while the final host remains allowlisted, checks PDF responses, and stores unseen files in
`parser/inbox/` with source metadata. It does not publish to the website.

```sh
parse watch                  # download unseen PDFs only
parse watch --run            # also run the parser pipeline on new PDFs
parse watch --delay 3        # set a polite inter-request delay in seconds
```

For Windows Task Scheduler, create a basic task with a daily or weekly trigger, set the action to
the installed `parse.exe` (find it with `where parse`), set arguments to `watch`, and set “Start in”
to this `parser` directory. Use `watch --run` only after configuring and installing the local
models. For cron, run `cd /path/to/sarkari-saaf/parser && parse watch` at a chosen interval, for
example `15 8 * * 1-5` for 08:15 on weekdays. Both examples operate on the local machine; keep the
task account and its model/OCR configuration available.
