"""Built-in schemas and schema resolution (names, ``module:Class``, ``file.py:Class``)."""

from __future__ import annotations

import importlib
import importlib.util
import sys
from pathlib import Path

from pydantic import BaseModel

from ..errors import DocShapeError
from .builtin import (
    Address,
    BankStatement,
    Education,
    Experience,
    Invoice,
    LineItem,
    Party,
    Receipt,
    Resume,
    Transaction,
)

BUILTIN_SCHEMAS: dict[str, type[BaseModel]] = {
    "invoice": Invoice,
    "receipt": Receipt,
    "resume": Resume,
    "bank_statement": BankStatement,
}


def resolve_schema(schema: type[BaseModel] | str) -> type[BaseModel]:
    """Turn a schema argument into a Pydantic model class.

    Accepts a model class, a built-in name (``"invoice"``), an import path
    (``"myapp.schemas:Order"``) or a file path (``"schemas.py:Order"``).
    """
    if isinstance(schema, type) and issubclass(schema, BaseModel):
        return schema
    if not isinstance(schema, str):
        raise DocShapeError("schema must be a Pydantic model class or a string")

    key = schema.strip().lower().replace("-", "_")
    if key in BUILTIN_SCHEMAS:
        return BUILTIN_SCHEMAS[key]

    target, sep, attr = schema.rpartition(":")
    if not sep or not target or not attr:
        names = ", ".join(sorted(BUILTIN_SCHEMAS))
        raise DocShapeError(
            f"unknown schema {schema!r}. Use a built-in ({names}), "
            "'module:Class', or 'path/to/file.py:Class'."
        )

    if target.endswith(".py"):
        path = Path(target).resolve()
        if not path.is_file():
            raise DocShapeError(f"schema file not found: {path}")
        spec = importlib.util.spec_from_file_location(f"_docshape_user_{path.stem}", path)
        if spec is None or spec.loader is None:
            raise DocShapeError(f"cannot import {path}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[spec.name] = module
        spec.loader.exec_module(module)
    else:
        try:
            module = importlib.import_module(target)
        except ImportError as exc:
            raise DocShapeError(f"cannot import module {target!r}: {exc}") from exc

    model = getattr(module, attr, None)
    if not (isinstance(model, type) and issubclass(model, BaseModel)):
        raise DocShapeError(f"{schema!r} is not a Pydantic model class")
    return model


__all__ = [
    "BUILTIN_SCHEMAS",
    "Address",
    "BankStatement",
    "Education",
    "Experience",
    "Invoice",
    "LineItem",
    "Party",
    "Receipt",
    "Resume",
    "Transaction",
    "resolve_schema",
]
