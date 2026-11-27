"""Create deterministic, fictional PDF fixtures using only the Python standard library."""
from __future__ import annotations

import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "cases"


def _pdf(path: Path, pages: list[list[str] | bytes]) -> None:
    objects: list[bytes] = []
    def add(value: bytes) -> int:
        objects.append(value)
        return len(objects)
    font = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    page_ids: list[int] = []
    for content in pages:
        if isinstance(content, bytes):
            width, height = 480, 640
            image = add(f"<< /Type /XObject /Subtype /Image /Width {width} /Height {height} /ColorSpace /DeviceGray /BitsPerComponent 8 /Filter /FlateDecode /Length {len(content)} >>\nstream\n".encode() + content + b"\nendstream")
            stream = b"q 480 0 0 640 0 0 cm /Im0 Do Q"
            stream_id = add(f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream")
            resources = f"<< /XObject << /Im0 {image} 0 R >> >>"
        else:
            commands = ["BT", "/F1 12 Tf", "50 790 Td", "15 TL"]
            for line in content:
                # ActualText provides a real Unicode Hindi extraction layer while the fallback
                # glyphs remain readable in standard PDF viewers without an embedded font.
                visible, hindi = line.split("\t", 1) if "\t" in line else (line, None)
                if hindi:
                    encoded = ("FEFF" + hindi.encode("utf-16-be").hex()).upper()
                    commands.append(f"/Span << /ActualText <{encoded}> >> BDC")
                safe = visible.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
                commands.append(f"({safe}) Tj")
                if hindi:
                    commands.append("EMC")
                commands.append("T*")
            commands.append("ET")
            stream = "\n".join(commands).encode("ascii")
            stream_id = add(f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream")
            resources = f"<< /Font << /F1 {font} 0 R >> >>"
        page_id = add(f"<< /Type /Page /Parent PAGES /MediaBox [0 0 595 842] /Resources {resources} /Contents {stream_id} 0 R >>".encode())
        page_ids.append(page_id)
    pages_id = add(("<< /Type /Pages /Kids [" + " ".join(f"{n} 0 R" for n in page_ids) + f"] /Count {len(page_ids)} >>").encode())
    objects = [obj.replace(b"/Parent PAGES", f"/Parent {pages_id} 0 R".encode()) for obj in objects]
    catalog = add(f"<< /Type /Catalog /Pages {pages_id} 0 R >>".encode())
    data = bytearray(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = [0]
    for index, obj in enumerate(objects, 1):
        offsets.append(len(data))
        data.extend(f"{index} 0 obj\n".encode() + obj + b"\nendobj\n")
    xref = len(data)
    data.extend(f"xref\n0 {len(objects)+1}\n0000000000 65535 f \n".encode())
    for offset in offsets[1:]:
        data.extend(f"{offset:010} 00000 n \n".encode())
    data.extend(f"trailer\n<< /Size {len(objects)+1} /Root {catalog} 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def _scanned_bitmap() -> bytes:
    # A small bitmap font keeps the image-only fixture legible without runtime libraries.
    width, height = 480, 640
    rows = bytearray([255]) * (width * height)
    glyphs = {
        "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
        "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
        "D": ("11110", "10001", "10001", "10001", "10001", "10001", "11110"),
        "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
        "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
        "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
        "M": ("10001", "11011", "10101", "10101", "10001", "10001", "10001"),
        "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
        "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
        "P": ("11110", "10001", "10001", "11110", "10000", "10000", "10000"),
        "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
        "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
        "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
        "U": ("10001", "10001", "10001", "10001", "10001", "10001", "01110"),
        "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
        "0": ("01110", "10001", "10011", "10101", "11001", "10001", "01110"),
        "1": ("00100", "01100", "00100", "00100", "00100", "00100", "01110"),
        "2": ("01110", "10001", "00001", "00010", "00100", "01000", "11111"),
        "5": ("11111", "10000", "10000", "11110", "00001", "00001", "11110"),
        "7": ("11111", "00001", "00010", "00100", "01000", "01000", "01000"),
        " ": ("00000",) * 7,
    }
    def draw(text: str, left: int, top: int) -> None:
        x = left
        for char in text:
            for dy, line in enumerate(glyphs[char]):
                for dx, bit in enumerate(line):
                    if bit == "1":
                        rows[(top + dy) * width + x + dx] = 30
            x += 7
    draw("SAMPLE ONLY", 40, 55)
    draw("APPLICATION START", 40, 100)
    draw("01 MAY 2027", 40, 125)
    draw("APPLICATION END", 40, 165)
    draw("20 MAY 2027", 40, 190)
    return zlib.compress(bytes(rows))


def main() -> None:
    bilingual = ROOT / "bilingual_dates_fees"
    _pdf(bilingual / "input.pdf", [[
        "SAMPLE ONLY - FICTIONAL NOTICE	sampleOnly",
        "Example Public Service Board (fictional)	उदाहरण लोक सेवा बोर्ड",
        "Recruitment: Junior Records Assistant	भर्ती: कनिष्ठ अभिलेख सहायक",
        "Cycle 2027; Advertisement EX-27/04	चक्र 2027; विज्ञापन EX-27/04",
        "Application start: 15 March 2027	आवेदन प्रारंभ: 15 मार्च 2027",
        "Application end: 30 March 2027	आवेदन अंतिम तिथि: 30 मार्च 2027",
        "Fee category | Amount: General Rs 100; SC/ST Rs 0	सामान्य शुल्क: 100 रुपये; शुल्क: 0 रुपये",
        "All details are synthetic. example.gov.in	सभी विवरण काल्पनिक हैं।",
    ]])
    (bilingual / "expected.yaml").write_text("classification:\n  document_type: new_notification\n  organization: Example Public Service Board\n  recruitment_name: Junior Records Assistant\n  cycle: '2027'\n  advertisement_number: EX-27/04\ngroups:\n  dates:\n    application_start: '2027-03-15'\n    application_end: '2027-03-30'\n  fees:\n    fee.general: 100\n    fee.sc_st: 0\n", encoding="utf-8")
    corrigendum = ROOT / "corrigendum_extension"
    _pdf(corrigendum / "input.pdf", [["SAMPLE ONLY - FICTIONAL CORRIGENDUM", "Example Public Service Board (fictional)", "Corrigendum to Advertisement EX-27/04", "Recruitment: Junior Records Assistant; cycle 2027", "The application end date is extended to 05 April 2027.", "The application start date remains 15 March 2027.", "This synthetic sample makes no real recruitment announcement."]])
    (corrigendum / "expected.yaml").write_text("classification:\n  document_type: corrigendum\n  organization: Example Public Service Board\n  recruitment_name: Junior Records Assistant\n  cycle: '2027'\n  advertisement_number: EX-27/04\ngroups:\n  dates:\n    application_start: '2027-03-15'\n    application_end: '2027-04-05'\n", encoding="utf-8")
    scanned = ROOT / "scanned_page_uploads"
    _pdf(scanned / "input.pdf", [_scanned_bitmap()])
    (scanned / "expected.yaml").write_text("classification:\n  document_type: new_notification\n  organization: Example Public Service Board\ngroups:\n  dates:\n    application_start: '2027-05-01'\n    application_end: '2027-05-20'\n", encoding="utf-8")


if __name__ == "__main__":
    main()
