from __future__ import annotations

from pathlib import Path

import pytest

from docshape.testing import make_text_pdf

INVOICE_PAGES = [
    "ACME Supplies Ltd\nInvoice Number: INV-2026-001\n"
    "Invoice Date: 2026-11-02\nBill To: Globex Corp",
    "Widget A  2 x 10.00 = 20.00\nSubtotal: 20.00\nTax: 2.00\nTotal Due: 22.00",
]

GOOD_REPLY = {
    "data": {
        "invoice_number": "INV-2026-001",
        "invoice_date": "2026-11-02",
        "total": 22.0,
    },
    "evidence": {
        "invoice_number": {"page": 1, "quote": "Invoice Number: INV-2026-001", "confidence": 0.98},
        "invoice_date": {"page": 1, "quote": "Invoice Date: 2026-11-02", "confidence": 0.95},
        "total": {"page": 2, "quote": "Total Due: 22.00", "confidence": 0.9},
    },
}


@pytest.fixture
def invoice_pdf(tmp_path: Path) -> Path:
    path = tmp_path / "invoice.pdf"
    path.write_bytes(make_text_pdf(INVOICE_PAGES))
    return path


@pytest.fixture(autouse=True)
def _no_env_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DOCSHAPE_LLM", raising=False)
