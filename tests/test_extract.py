from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import BaseModel

from docshape import (
    Document,
    DocumentLoadError,
    ExtractionError,
    extract,
    extract_many,
)
from docshape.extract import parse_json_object
from docshape.schemas import Invoice
from docshape.testing import fake_llm

from .conftest import GOOD_REPLY


class Mini(BaseModel):
    invoice_number: str
    total: float


def test_extract_happy_path(invoice_pdf: Path) -> None:
    llm = fake_llm(GOOD_REPLY)
    result = extract(invoice_pdf, Invoice, llm=llm)

    assert isinstance(result.data, Invoice)
    assert result.data.invoice_number == "INV-2026-001"
    assert result.data.total == 22.0
    assert result.attempts == 1
    assert result.pages == [1, 2]
    assert result.ungrounded_fields == []
    assert result.evidence["total"].page == 2
    assert result.confidence == pytest.approx((0.98 + 0.95 + 0.9) / 3, abs=1e-4)
    assert not result.needs_review


def test_prompt_contains_schema_and_page_tags(invoice_pdf: Path) -> None:
    llm = fake_llm(GOOD_REPLY)
    extract(invoice_pdf, Mini, llm=llm, instructions="Prefer the grand total.")
    system, prompt = llm.calls[0]  # type: ignore[attr-defined]
    assert "extraction engine" in system
    assert '"invoice_number"' in prompt
    assert '<page number="2">' in prompt
    assert "Prefer the grand total." in prompt


def test_builtin_schema_by_name(invoice_pdf: Path) -> None:
    result = extract(invoice_pdf, "invoice", llm=fake_llm(GOOD_REPLY))
    assert type(result.data).__name__ == "Invoice"


def test_wrong_page_is_corrected(invoice_pdf: Path) -> None:
    reply = json.loads(json.dumps(GOOD_REPLY))
    reply["evidence"]["total"]["page"] = 1
    result = extract(invoice_pdf, Mini, llm=fake_llm(reply))
    assert result.evidence["total"].page == 2
    assert result.evidence["total"].grounded


def test_invented_quote_is_ungrounded(invoice_pdf: Path) -> None:
    reply = json.loads(json.dumps(GOOD_REPLY))
    reply["evidence"]["total"]["quote"] = "Grand Total 99.00"
    result = extract(invoice_pdf, Mini, llm=fake_llm(reply))
    assert result.ungrounded_fields == ["total"]
    assert result.needs_review


def test_missing_evidence_is_ungrounded(invoice_pdf: Path) -> None:
    reply = {"data": GOOD_REPLY["data"]}
    result = extract(invoice_pdf, Mini, llm=fake_llm(reply))
    assert set(result.ungrounded_fields) == {"invoice_number", "total"}


def test_bare_data_object_is_accepted(invoice_pdf: Path) -> None:
    result = extract(invoice_pdf, Mini, llm=fake_llm({"invoice_number": "X", "total": 1}))
    assert result.data.invoice_number == "X"


def test_code_fenced_reply(invoice_pdf: Path) -> None:
    fenced = "```json\n" + json.dumps(GOOD_REPLY) + "\n```"
    result = extract(invoice_pdf, Mini, llm=fake_llm(fenced))
    assert result.data.total == 22.0


def test_retry_after_invalid_json(invoice_pdf: Path) -> None:
    llm = fake_llm("Sorry, here you go: not json", GOOD_REPLY)
    result = extract(invoice_pdf, Mini, llm=llm)
    assert result.attempts == 2
    assert "<problems>" in llm.calls[1][1]  # type: ignore[attr-defined]


def test_retry_shows_validation_errors(invoice_pdf: Path) -> None:
    bad = {"data": {"invoice_number": "INV-2026-001", "total": "twenty-two"}}
    llm = fake_llm(bad, GOOD_REPLY)
    result = extract(invoice_pdf, Mini, llm=llm)
    assert result.attempts == 2
    retry_prompt = llm.calls[1][1]  # type: ignore[attr-defined]
    assert "total" in retry_prompt and "number" in retry_prompt


def test_gives_up_after_retries(invoice_pdf: Path) -> None:
    llm = fake_llm("nope")
    with pytest.raises(ExtractionError) as info:
        extract(invoice_pdf, Mini, llm=llm, max_retries=1)
    assert info.value.attempts == 2
    assert info.value.raw_output == "nope"
    assert len(llm.calls) == 2  # type: ignore[attr-defined]


def test_max_chars_refuses_instead_of_truncating() -> None:
    doc = Document.from_text("x" * 50)
    with pytest.raises(DocumentLoadError, match="pages="):
        extract(doc, Mini, llm=fake_llm(GOOD_REPLY), max_chars=10)


def test_to_dict_is_json_ready(invoice_pdf: Path) -> None:
    result = extract(invoice_pdf, Invoice, llm=fake_llm(GOOD_REPLY))
    payload = json.loads(result.to_json())
    assert payload["data"]["total"] == 22.0
    assert payload["evidence"]["total"]["grounded"] is True
    assert payload["meta"]["provider"] == "callable"


def test_extract_many_isolates_failures(invoice_pdf: Path, tmp_path: Path) -> None:
    missing = tmp_path / "missing.pdf"
    items = extract_many([invoice_pdf, missing], Mini, llm=fake_llm(GOOD_REPLY), concurrency=2)
    assert [i.ok for i in items] == [True, False]
    assert items[0].result is not None and items[0].result.data.total == 22.0
    assert isinstance(items[1].error, DocumentLoadError)


@pytest.mark.parametrize(
    "text",
    ['{"a": 1}', 'Here: {"a": 1} done', '```\n{"a": 1}\n```', '```JSON {"a": 1}```'],
)
def test_parse_json_object_variants(text: str) -> None:
    assert parse_json_object(text) == {"a": 1}
