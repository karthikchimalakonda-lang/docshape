from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from docshape.cli import EXIT_ERROR, EXIT_OK, EXIT_REVIEW, main
from docshape.providers import CallableProvider, register_provider
from docshape.testing import fake_llm, make_text_pdf

from .conftest import GOOD_REPLY, INVOICE_PAGES


@pytest.fixture(autouse=True)
def _fake_provider() -> None:
    register_provider("fake", lambda model=None, **_: CallableProvider(fake_llm(GOOD_REPLY)))

    def unsure(model: Any = None, **_: Any) -> CallableProvider:
        reply = {"data": GOOD_REPLY["data"], "evidence": {}}
        return CallableProvider(fake_llm(reply))

    register_provider("unsure", unsure)


def test_extract_to_stdout(invoice_pdf: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["extract", str(invoice_pdf), "-s", "invoice", "--llm", "fake"])
    assert code == EXIT_OK
    payload = json.loads(capsys.readouterr().out)
    assert payload["data"]["invoice_number"] == "INV-2026-001"
    assert payload["meta"]["needs_review"] is False


def test_extract_data_only_to_file(invoice_pdf: Path, tmp_path: Path) -> None:
    out = tmp_path / "result.json"
    code = main(
        [
            "extract",
            str(invoice_pdf),
            "-s",
            "invoice",
            "--llm",
            "fake",
            "--data-only",
            "-o",
            str(out),
        ]
    )
    assert code == EXIT_OK
    assert json.loads(out.read_text(encoding="utf-8"))["total"] == 22.0


def test_extract_folder_to_folder(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    inbox = tmp_path / "inbox"
    inbox.mkdir()
    for name in ("a.pdf", "b.pdf"):
        (inbox / name).write_bytes(make_text_pdf(INVOICE_PAGES))
    (inbox / "ignore.docx").write_bytes(b"x")
    out = tmp_path / "out"

    code = main(["extract", str(inbox), "-s", "invoice", "--llm", "fake", "-o", str(out)])
    assert code == EXIT_OK
    assert sorted(p.name for p in out.iterdir()) == ["a.json", "b.json"]
    assert "2 ok, 0 failed" in capsys.readouterr().err


def test_strict_flags_review(invoice_pdf: Path) -> None:
    args = ["extract", str(invoice_pdf), "-s", "invoice", "--llm", "unsure"]
    assert main(args) == EXIT_OK
    assert main([*args, "--strict"]) == EXIT_REVIEW


def test_missing_file_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["extract", str(tmp_path / "x.pdf"), "-s", "invoice", "--llm", "fake"])
    assert code == EXIT_ERROR
    assert "FAIL" in capsys.readouterr().err


def test_bad_schema_is_clean_error(invoice_pdf: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["extract", str(invoice_pdf), "-s", "nope", "--llm", "fake"])
    assert code == EXIT_ERROR
    assert "unknown schema" in capsys.readouterr().err


def test_text_command(invoice_pdf: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["text", str(invoice_pdf), "--pages", "2"]) == EXIT_OK
    out = capsys.readouterr().out
    assert "===== page 2 =====" in out and "Total Due" in out
    assert "page 1" not in out


def test_schemas_command(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["schemas"]) == EXIT_OK
    assert "invoice" in capsys.readouterr().out
    assert main(["schemas", "receipt"]) == EXIT_OK
    assert json.loads(capsys.readouterr().out)["title"] == "Receipt"


def test_no_command_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    assert main([]) == 2
    assert "usage" in capsys.readouterr().out
