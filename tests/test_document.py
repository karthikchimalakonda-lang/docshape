from __future__ import annotations

from pathlib import Path

import pytest

from docshape import Document, DocumentLoadError, load_document
from docshape.document import parse_page_spec
from docshape.testing import make_text_pdf


def test_load_pdf_keeps_pages(invoice_pdf: Path) -> None:
    doc = load_document(invoice_pdf)
    assert doc.name == "invoice.pdf"
    assert doc.page_count == 2
    assert "INV-2026-001" in doc.page(1).text
    assert "Total Due: 22.00" in doc.page(2).text


def test_load_pdf_from_bytes() -> None:
    doc = load_document(make_text_pdf(["hello world"]))
    assert doc.text == "hello world"


def test_page_selection_keeps_original_numbers(invoice_pdf: Path) -> None:
    doc = load_document(invoice_pdf, pages="2")
    assert [p.number for p in doc.pages] == [2]


def test_page_selection_out_of_range(invoice_pdf: Path) -> None:
    with pytest.raises(DocumentLoadError, match="cannot select"):
        load_document(invoice_pdf, pages=[5])


@pytest.mark.parametrize(
    ("spec", "expected"),
    [("1-3,5", {1, 2, 3, 5}), ("4-", {4, 5, 6}), ("2", {2}), (" 1 , 6 ", {1, 6})],
)
def test_parse_page_spec(spec: str, expected: set[int]) -> None:
    assert parse_page_spec(spec, page_count=6) == expected


@pytest.mark.parametrize("spec", ["a", "3-1", "1-x"])
def test_parse_page_spec_invalid(spec: str) -> None:
    with pytest.raises(DocumentLoadError):
        parse_page_spec(spec, page_count=6)


def test_text_file_splits_on_form_feed(tmp_path: Path) -> None:
    path = tmp_path / "notes.txt"
    path.write_text("first\fsecond", encoding="utf-8")
    doc = load_document(path)
    assert [p.text for p in doc.pages] == ["first", "second"]


def test_missing_file() -> None:
    with pytest.raises(DocumentLoadError, match="not found"):
        load_document("nope/missing.pdf")


def test_unsupported_type(tmp_path: Path) -> None:
    path = tmp_path / "letter.docx"
    path.write_bytes(b"PK\x03\x04")
    with pytest.raises(DocumentLoadError, match="unsupported"):
        load_document(path)


def test_empty_pdf_without_ocr_suggests_install(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("docshape.ocr.ocr_available", lambda: False)
    path = tmp_path / "scan.pdf"
    path.write_bytes(make_text_pdf([""]))
    with pytest.raises(DocumentLoadError, match=r"no extractable text.*docshape\[ocr\]"):
        load_document(path)


def test_corrupt_pdf(tmp_path: Path) -> None:
    path = tmp_path / "bad.pdf"
    path.write_bytes(b"%PDF-1.4 garbage")
    with pytest.raises(DocumentLoadError):
        load_document(path)


def test_encrypted_pdf_is_reported() -> None:
    import io

    from pypdf import PdfReader, PdfWriter

    writer = PdfWriter(clone_from=PdfReader(io.BytesIO(make_text_pdf(["secret"]))))
    writer.encrypt("pw", algorithm="RC4-128")
    buffer = io.BytesIO()
    writer.write(buffer)
    with pytest.raises(DocumentLoadError, match="password-protected"):
        load_document(buffer.getvalue())


def test_document_passthrough() -> None:
    doc = Document.from_text("abc", name="x")
    assert load_document(doc) is doc
