"""Result types returned by :func:`docshape.extract`."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class FieldEvidence:
    """Where a field's value came from, and whether docshape could verify it.

    Attributes:
        field: Top-level field name in the schema.
        page: 1-based page number the value was found on, if known.
        quote: Exact text from the document that supports the value.
        confidence: The model's own confidence, 0 to 1, if it gave one.
        grounded: ``True`` when ``quote`` was found in the document text.
            ``False`` means docshape could not verify the value: review it.
    """

    field: str
    page: int | None
    quote: str
    confidence: float | None
    grounded: bool

    def to_dict(self) -> dict[str, Any]:
        return {
            "page": self.page,
            "quote": self.quote,
            "confidence": self.confidence,
            "grounded": self.grounded,
        }


@dataclass
class ExtractionResult(Generic[T]):
    """A validated extraction.

    ``data`` is an instance of your schema. ``evidence`` maps field names to
    :class:`FieldEvidence`. The other attributes describe the run.
    """

    data: T
    evidence: dict[str, FieldEvidence]
    document: str
    pages: list[int]
    provider: str
    model: str
    attempts: int = 1
    input_tokens: int = 0
    output_tokens: int = 0
    elapsed_seconds: float = 0.0
    ocr_pages: list[int] = field(default_factory=list)
    raw_output: str = field(default="", repr=False)

    @property
    def confidence(self) -> float | None:
        """Mean field confidence, or ``None`` if the model gave none."""
        values = [e.confidence for e in self.evidence.values() if e.confidence is not None]
        return round(sum(values) / len(values), 4) if values else None

    @property
    def ungrounded_fields(self) -> list[str]:
        """Fields whose quote was not found in the document. Review these."""
        return [name for name, e in self.evidence.items() if not e.grounded]

    def low_confidence(self, threshold: float = 0.7) -> list[str]:
        """Fields with confidence below ``threshold``."""
        return [
            name
            for name, e in self.evidence.items()
            if e.confidence is not None and e.confidence < threshold
        ]

    @property
    def needs_review(self) -> bool:
        """``True`` if any field is ungrounded or below 0.7 confidence."""
        return bool(self.ungrounded_fields or self.low_confidence())

    def to_dict(self) -> dict[str, Any]:
        """Return data, evidence and run metadata as plain JSON-ready types."""
        return {
            "data": self.data.model_dump(mode="json"),
            "evidence": {k: v.to_dict() for k, v in self.evidence.items()},
            "meta": {
                "document": self.document,
                "pages": self.pages,
                "ocr_pages": self.ocr_pages,
                "provider": self.provider,
                "model": self.model,
                "attempts": self.attempts,
                "confidence": self.confidence,
                "needs_review": self.needs_review,
                "ungrounded_fields": self.ungrounded_fields,
                "input_tokens": self.input_tokens,
                "output_tokens": self.output_tokens,
                "elapsed_seconds": round(self.elapsed_seconds, 3),
            },
        }

    def to_json(self, indent: int | None = 2) -> str:
        return json.dumps(self.to_dict(), indent=indent, ensure_ascii=False)
