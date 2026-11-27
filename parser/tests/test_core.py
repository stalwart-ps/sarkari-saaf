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
