from pathlib import Path

from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from parser.core import _scripts, allowed_url, analyze_pdf


def test_allowed_official_and_sample_domains() -> None:
    assert allowed_url("https://ssc.gov.in/notice.pdf")
    assert allowed_url("https://example.gov.in/demo.pdf", sample_mode=True)
    assert not allowed_url("https://example.gov.in/demo.pdf")
    assert not allowed_url("https://ssc.gov.in.attacker.test/file.pdf")


def test_script_ratios_detect_hindi_and_latin() -> None:
    result = _scripts("Recruitment अधिसूचना")
    assert result["latin"] > 0
    assert result["devanagari"] > 0


def test_analyze_synthetic_notification(tmp_path: Path, monkeypatch) -> None:
    import parser.core as core

    monkeypatch.setattr(core, "DATA_DIR", tmp_path / "parser-data")
    pdf_path = tmp_path / "synthetic-notice.pdf"
    page = canvas.Canvas(str(pdf_path), pagesize=A4)
    page.drawString(72, 780, "Synthetic Recruitment Notice — NOT REAL")
    page.drawString(72, 750, "Last date for application: 15.03.2027")
    page.drawString(72, 720, "Official website: https://ssc.gov.in/sample")
    page.save()

    result = analyze_pdf(pdf_path)
    assert len(result["pages"]) == 1
    assert "15.03.2027" in result["pages"][0]["text"]
    assert "https://ssc.gov.in/sample" in result["pages"][0]["urls"]


def test_verify_normalizes_smart_quotes_dashes_and_whitespace() -> None:
    from parser.verify import _quote_score, verify_extractions

    page_text = "Notice regarding \u201cCorrigendum\u201d\u00a0\u2014\u00a0date   extended  for \u20182026\u2019."
    quote = '"Corrigendum" - date extended for \'2026\''
    assert _quote_score(quote, page_text) == 100.0

    # Hallucinated text must still fall below the strict 92 threshold.
    assert _quote_score("Completely fabricated recruitment clause xyz", page_text) < 92

    analysis = {"pdf_sha256": "a" * 64, "pages": [{"page": 1, "text": page_text, "text_source": "text"}]}
    extraction = {
        "groups": {
            "dates": {
                "pages": [1],
                "used_vision": False,
                "metadata": {},
                "result": {
                    "fields": {
                        "notice_label": {
                            "value": "Corrigendum",
                            "raw": "Corrigendum",
                            "evidence": {"page": 1, "quote": '"Corrigendum"'},
                        }
                    }
                },
            }
        }
    }
    report = verify_extractions(analysis, extraction)
    field = report["groups"]["dates"]["fields"]["notice_label"]
    assert field["status"] == "verified"
    assert field["value"] == "Corrigendum"
    assert field["quote_score"] == 100.0


def test_llm_retries_without_think_on_http_400(tmp_path: Path, monkeypatch) -> None:
    import json
    import httpx
    from pydantic import BaseModel

    import parser.llm as llm

    class Sample(BaseModel):
        ok: bool

    monkeypatch.setattr(llm, "DATA_DIR", tmp_path)
    monkeypatch.setattr(
        llm,
        "read_config",
        lambda: {
            "ollama_host": "http://localhost:11434",
            "text_model": "qwen2.5:7b",
            "vision_model": "qwen2.5:7b",
            "think": False,
            "num_predict": 4096,
            "num_ctx": 16384,
            "temperature": 0,
            "request_timeout_s": 30,
        },
    )

    calls: list[dict] = []

    class FakeResponse:
        def __init__(self, status_code: int, payload: dict) -> None:
            self.status_code = status_code
            self._payload = payload
            self.request = httpx.Request("POST", "http://localhost:11434/api/generate")

        def json(self) -> dict:
            return self._payload

        def raise_for_status(self) -> None:
            if self.status_code >= 400:
                raise httpx.HTTPStatusError("error", request=self.request, response=self)

    def fake_post(url: str, json: dict, timeout: float):
        calls.append(dict(json))
        if len(calls) == 1:
            return FakeResponse(400, {"error": "think not supported"})
        return FakeResponse(
            200,
            {"response": '{"ok": true}', "done_reason": "stop", "prompt_eval_count": 10, "eval_count": 5},
        )

    monkeypatch.setattr(llm.httpx, "post", fake_post)
    result, meta = llm.generate_json(
        pdf_hash="b" * 64, stage="unit-test-think", model=Sample, prompt="return ok"
    )
    assert result.ok is True
    assert len(calls) == 2
    assert calls[0]["think"] is False
    assert "think" not in calls[1]
    assert meta["think"] is None
    assert meta["num_predict"] == 4096


def test_llm_raises_value_error_on_length_truncation(tmp_path: Path, monkeypatch) -> None:
    import httpx
    import pytest
    from pydantic import BaseModel

    import parser.llm as llm

    class Sample(BaseModel):
        ok: bool

    monkeypatch.setattr(llm, "DATA_DIR", tmp_path)
    monkeypatch.setattr(
        llm,
        "read_config",
        lambda: {
            "ollama_host": "http://localhost:11434",
            "text_model": "qwen3.5:4b",
            "vision_model": "qwen3.5:4b",
            "think": False,
            "num_predict": 4096,
            "num_ctx": 16384,
            "temperature": 0,
            "request_timeout_s": 30,
        },
    )

    class FakeResponse:
        status_code = 200
        request = httpx.Request("POST", "http://localhost:11434/api/generate")

        def json(self) -> dict:
            return {"response": '{"ok": tr', "done_reason": "length", "eval_count": 4096}

        def raise_for_status(self) -> None:
            pass

    monkeypatch.setattr(llm.httpx, "post", lambda *a, **kw: FakeResponse())
    with pytest.raises(ValueError, match="extract-dates-v1.*4096"):
        llm.generate_json(
            pdf_hash="c" * 64, stage="extract-dates-v1", model=Sample, prompt="extract dates"
        )
