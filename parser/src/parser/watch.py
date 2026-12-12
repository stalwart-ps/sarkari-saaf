from __future__ import annotations

import hashlib
import json
import time
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlparse

import httpx
from ruamel.yaml import YAML

from parser.core import PARSER_DIR, allowed_url


class _Links(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text = ""

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() == "a":
            self._href = dict(attrs).get("href")
            self._text = ""

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text += data

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a" and self._href:
            self.hrefs.append((self._href, self._text.strip()))
            self._href = None


def _pdf_links(body: bytes, base: str) -> list[str]:
    parser = _Links()
    parser.feed(body.decode("utf-8", errors="replace"))
    links = []
    for href, label in parser.hrefs:
        absolute = urljoin(base, href)
        path = urlparse(absolute).path.casefold()
        pdf_endpoint = path.endswith(".pdf") or any(
            handler in path for handler in ("viewpdf.aspx", "cmsfileview", "viewftpfile")
        )
        if pdf_endpoint and allowed_url(absolute):
            links.append(absolute)
    return sorted(set(links))


def watch(*, run_new: bool = False, delay: float = 2.0) -> list[Path]:
    config_path = PARSER_DIR / "sources.yaml"
    sources = (YAML(typ="safe").load(config_path.read_text(encoding="utf-8")) or {}).get("sources", [])
    inbox = PARSER_DIR / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    known = {p.stem for p in inbox.glob("*.pdf")}
    downloaded: list[Path] = []
    headers = {"User-Agent": "SarkariSaafLocalWatcher/1.0 (polite notification index fetcher)"}
    with httpx.Client(follow_redirects=True, timeout=25, headers=headers) as client:
        def get_polite(url: str) -> httpx.Response:
            for attempt in range(3):
                try:
                    response = client.get(url)
                    response.raise_for_status()
                    return response
                except httpx.HTTPError:
                    if attempt == 2:
                        raise
                    time.sleep(max(1.0, delay) * (attempt + 1))
            raise RuntimeError("unreachable")

        for source in sources:
            url = source.get("url", "")
            if not url.startswith("https://") or not allowed_url(url):
                print(f"Skipped non-allowlisted source: {source.get('name', '(unnamed)')}")
                continue
            try:
                response = get_polite(url)
                if not allowed_url(str(response.url)):
                    print(f"Skipped source redirected outside allowlist: {source.get('name', url)}")
                    continue
                if not str(response.url).startswith("https://"):
                    print(f"Skipped source redirected away from HTTPS: {source.get('name', url)}")
                    continue
                for pdf_url in _pdf_links(response.content, str(response.url)):
                    try:
                        pdf_response = get_polite(pdf_url)
                        final_url = str(pdf_response.url)
                        content = pdf_response.content
                        if not final_url.startswith("https://") or not allowed_url(final_url) or not content.startswith(b"%PDF-"):
                            continue
                        digest = hashlib.sha256(content).hexdigest()
                        if digest in known:
                            continue
                        original_filename = Path(urlparse(final_url).path).name or f"{digest}.pdf"
                        target = inbox / f"{digest}.pdf"
                        target.write_bytes(content)
                        target.with_suffix(".meta.json").write_text(json.dumps({
                            "sha256": digest, "source_url": final_url, "listing": url,
                            "source_name": source.get("name", ""),
                            "original_filename": original_filename,
                        }, ensure_ascii=False, indent=2), encoding="utf-8")
                        known.add(digest)
                        downloaded.append(target)
                        print(f"New PDF: {source.get('name', url)} → {target.name}")
                        time.sleep(max(0.0, delay))
                    except (httpx.HTTPError, OSError, ValueError) as exc:
                        print(f"Could not fetch a PDF from {url}: {exc}")
            except httpx.HTTPError as exc:
                print(f"Could not fetch source {url}: {exc}")
            time.sleep(max(0.0, delay))
    if run_new and downloaded:
        from parser.pipeline import run_pipeline
        for pdf in downloaded:
            try:
                destination = run_pipeline(pdf)
                print(f"Draft ready: {destination}")
            except RuntimeError as exc:
                print(f"Pipeline skipped for {pdf.name}: {exc}")
    return downloaded
