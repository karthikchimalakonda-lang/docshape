from __future__ import annotations

from pathlib import Path

import pytest

from docshape import DocShapeError
from docshape.schemas import BUILTIN_SCHEMAS, Invoice, resolve_schema


@pytest.mark.parametrize("name", ["invoice", "Invoice", " INVOICE "])
def test_builtin_names(name: str) -> None:
    assert resolve_schema(name) is Invoice


def test_bank_statement_alias() -> None:
    assert resolve_schema("bank-statement") is BUILTIN_SCHEMAS["bank_statement"]


def test_class_passthrough() -> None:
    assert resolve_schema(Invoice) is Invoice


def test_module_path() -> None:
    assert resolve_schema("docshape.schemas.builtin:Receipt").__name__ == "Receipt"


def test_file_path(tmp_path: Path) -> None:
    file = tmp_path / "my_schemas.py"
    file.write_text(
        "from pydantic import BaseModel\nclass Order(BaseModel):\n    order_id: str\n",
        encoding="utf-8",
    )
    model = resolve_schema(f"{file}:Order")
    assert model.__name__ == "Order"


@pytest.mark.parametrize(
    "bad",
    ["unknown", "docshape.schemas.builtin:NoSuch", "no_such_module_xyz:Thing", "missing.py:X"],
)
def test_bad_schema(bad: str) -> None:
    with pytest.raises(DocShapeError):
        resolve_schema(bad)


@pytest.mark.parametrize("model", list(BUILTIN_SCHEMAS.values()))
def test_builtins_accept_empty_documents(model: type) -> None:
    # Every built-in must validate an empty object: real documents miss fields.
    model.model_validate({})
