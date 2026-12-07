from __future__ import annotations

import importlib.util
import io
from pathlib import Path
from typing import Any

import pytest

from docshape import DocumentLoadError, extract, load_document
from docshape.cli import main
from docshape.ocr import layout_lines, looks_like_image, needs_ocr
from docshape.testing import fake_llm, fake_ocr, make_scan, make_text_pdf

from .conftest import GOOD_REPLY, INVOICE_PAGES

pytest.importorskip("PIL")
pytest.importorskip("pypdfium2")

HAS_RAPIDOCR = importlib.util.find_spec("rapidocr") is not None


def box(x0: float, y0: float, x1: float, y1: float) -> list[list[float]]:
    return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]


# --- layout -----------------------------------------------------------------


def test_layout_joins_boxes_on_one_line_left_to_right() -> None:
    items = [
        (box(400, 102, 520, 122), "34,000.00"),
        (box(10, 100, 200, 120), "Office Chair"),
        (box(210, 101, 230, 121), "4"),
    ]
    assert layout_lines(items) == "Office Chair 4   34,000.00"


def test_layout_orders_lines_top_to_bottom_and_skips_blanks() -> None:
    items = [
        (box(10, 200, 120, 220), "Total: 22.00"),
        (box(10, 100, 120, 120), "Invoice INV-1"),
        (box(10, 150, 120, 170), "   "),
    ]
    assert layout_lines(items) == "Invoice INV-1\nTotal: 22.00"


def test_layout_empty() -> None:
    assert layout_lines([]) == ""


def test_helpers() -> None:
    assert needs_ocr("") and needs_ocr("  Page 1  ")
    assert not needs_ocr("Invoice Number: INV-2026-001")
    assert looks_like_image(b"\x89PNG\r\n\x1a\n...")
    assert looks_like_image(b"\xff\xd8\xff\xe0")
    assert looks_like_image(b"RIFF\x00\x00\x00\x00WEBPVP8 ")
    assert not looks_like_image(b"RIFF\x00\x00\x00\x00WAVEfmt ")
    assert not looks_like_image(b"%PDF-1.4")


# --- load_document ------------------------------------------------------------


def test_scanned_pdf_is_ocred() -> None:
    engine = fake_ocr(*INVOICE_PAGES)
    doc = load_document(make_scan(["x", "y"]), ocr_engine=engine)
    assert [p.text for p in doc.pages] == INVOICE_PAGES
    assert doc.ocr_pages == (1, 2)
    assert len(engine.images) == 2  # type: ignore[attr-defined]


def test_only_selected_pages_are_ocred() -> None:
    engine = fake_ocr("page two text from OCR")
    doc = load_document(make_scan(["x", "y", "z"]), pages="2", ocr_engine=engine)
    assert [p.number for p in doc.pages] == [2]
    assert doc.ocr_pages == (2,)
    assert len(engine.images) == 1  # type: ignore[attr-defined]


def test_pages_with_a_text_layer_are_not_ocred() -> None:
    engine = fake_ocr("should not be used")
    doc = load_document(make_text_pdf(INVOICE_PAGES), ocr_engine=engine)
    assert doc.ocr_pages == ()
    assert engine.images == []  # type: ignore[attr-defined]


def test_mixed_pdf_ocrs_only_the_scanned_page() -> None:
    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter()
    for source in (make_text_pdf([INVOICE_PAGES[0]]), make_scan(["x"])):
        writer.append(PdfReader(io.BytesIO(source)))
    buf = io.BytesIO()
    writer.write(buf)

    doc = load_document(buf.getvalue(), ocr_engine=fake_ocr(INVOICE_PAGES[1]))
    assert doc.ocr_pages == (2,)
    assert "INV-2026-001" in doc.page(1).text
    assert doc.page(2).text == INVOICE_PAGES[1]


def test_ocr_always_replaces_a_text_layer() -> None:
    doc = load_document(
        make_text_pdf(["garbled l4yer text here, long enough"]),
        ocr="always",
        ocr_engine=fake_ocr("Clean OCR text"),
    )
    assert doc.page(1).text == "Clean OCR text"
    assert doc.ocr_pages == (1,)


def test_ocr_never_reports_that_ocr_is_off() -> None:
    with pytest.raises(DocumentLoadError, match="OCR is off"):
        load_document(make_scan(["x"]), ocr="never", ocr_engine=fake_ocr("text"))


def test_ocr_that_finds_nothing_says_so() -> None:
    with pytest.raises(DocumentLoadError, match="OCR found no text"):
        load_document(make_scan(["x"]), ocr_engine=fake_ocr(""))


def test_ocr_always_without_extra_fails_clearly(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("docshape.ocr.ocr_available", lambda: False)
    with pytest.raises(DocumentLoadError, match=r"docshape\[ocr\]"):
        load_document(make_text_pdf(INVOICE_PAGES), ocr="always")


def test_engine_errors_become_document_errors() -> None:
    def broken(image: Any) -> str:
        raise RuntimeError("model crashed")

    with pytest.raises(DocumentLoadError, match=r"OCR failed on page 1.*model crashed"):
        load_document(make_scan(["x"]), ocr_engine=broken)


def test_invalid_mode() -> None:
    with pytest.raises(ValueError, match="ocr must be one of"):
        load_document(make_text_pdf(["x"]), ocr="sometimes")  # type: ignore[arg-type]


@pytest.mark.parametrize(("suffix", "fmt"), [(".png", "PNG"), (".jpg", "JPEG")])
def test_image_files(tmp_path: Path, suffix: str, fmt: str) -> None:
    path = tmp_path / f"receipt{suffix}"
    path.write_bytes(make_scan(["x"], fmt=fmt))
    doc = load_document(path, ocr_engine=fake_ocr("Total: 9.99"))
    assert doc.name == f"receipt{suffix}"
    assert doc.page(1).text == "Total: 9.99"
    assert doc.ocr_pages == (1,)


def test_image_bytes_are_detected() -> None:
    doc = load_document(make_scan(["x"], fmt="PNG"), ocr_engine=fake_ocr("Total: 9.99"))
    assert doc.name == "image"
    assert doc.ocr_pages == (1,)


def test_multipage_tiff() -> None:
    doc = load_document(make_scan(["a", "b"], fmt="TIFF"), ocr_engine=fake_ocr("one", "two"))
    assert [p.text for p in doc.pages] == ["one", "two"]


def test_corrupt_image(tmp_path: Path) -> None:
    path = tmp_path / "broken.png"
    path.write_bytes(b"\x89PNG not really")
    with pytest.raises(DocumentLoadError, match="could not read image"):
        load_document(path, ocr_engine=fake_ocr("x"))


# --- extract and CLI ----------------------------------------------------------


def test_extract_from_scan_reports_ocr_pages_and_tells_the_model() -> None:
    llm = fake_llm(GOOD_REPLY)
    result = extract(make_scan(["x", "y"]), "invoice", llm=llm, ocr_engine=fake_ocr(*INVOICE_PAGES))
    assert result.data.total == 22.0
    assert result.ocr_pages == [1, 2]
    assert result.to_dict()["meta"]["ocr_pages"] == [1, 2]
    assert result.ungrounded_fields == []
    _, prompt = llm.calls[0]  # type: ignore[attr-defined]
    assert '<page number="1" source="ocr">' in prompt


def test_text_pdf_result_has_no_ocr_pages(invoice_pdf: Path) -> None:
    llm = fake_llm(GOOD_REPLY)
    result = extract(invoice_pdf, "invoice", llm=llm)
    assert result.ocr_pages == []
    _, prompt = llm.calls[0]  # type: ignore[attr-defined]
    assert 'source="ocr"' not in prompt


def test_cli_text_marks_ocr_pages(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr("docshape.ocr.ocr_available", lambda: True)
    monkeypatch.setattr("docshape.ocr.default_engine", lambda: fake_ocr("Total: 9.99"))
    path = tmp_path / "receipt.png"
    path.write_bytes(make_scan(["x"], fmt="PNG"))
    assert main(["text", str(path)]) == 0
    out = capsys.readouterr().out
    assert "===== page 1 (OCR) =====" in out
    assert "Total: 9.99" in out


# --- real engine ----------------------------------------------------------------


@pytest.mark.skipif(not HAS_RAPIDOCR, reason='needs pip install "docshape[ocr]"')
def test_rapidocr_reads_a_real_scan() -> None:
    doc = load_document(make_scan(["Invoice Number: INV-2026-001", "Total Due: 22.00"]))
    assert doc.ocr_pages == (1, 2)
    assert "INV-2026-001" in doc.page(1).text
    assert "22.00" in doc.page(2).text


def test_grounding_tolerates_ocr_spacing() -> None:
    reply = {
        "data": {"invoice_date": "2026-11-14", "total": 22.0},
        "evidence": {
            "invoice_date": {"page": 1, "quote": "Invoice Date: 14 Nov 2026"},
            "total": {"page": 1, "quote": "Total Due: 99.00"},
        },
    }
    ocr_text = "Invoice Date:14Nov 2026\nTotal Due: 22.00"
    result = extract(
        make_scan(["x"]), "invoice", llm=fake_llm(reply), ocr_engine=fake_ocr(ocr_text)
    )
    assert result.evidence["invoice_date"].grounded
    assert result.ungrounded_fields == ["total"]
