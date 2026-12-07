"""Exception hierarchy for docshape.

Every error raised by docshape derives from :class:`DocShapeError`, so callers
can catch one class to handle all library failures.
"""

from __future__ import annotations

from typing import Any


class DocShapeError(Exception):
    """Base class for every docshape error."""


class DocumentLoadError(DocShapeError):
    """The document could not be read, or it contains no extractable text."""


class ProviderError(DocShapeError):
    """The LLM provider failed, refused, or is not configured."""


class ExtractionError(DocShapeError):
    """The LLM output could not be parsed or validated after all retries.

    Attributes:
        raw_output: The last raw text the LLM returned.
        errors: The last parse or validation errors, as a list of dicts.
        attempts: How many LLM calls were made.
    """

    def __init__(
        self,
        message: str,
        *,
        raw_output: str = "",
        errors: list[dict[str, Any]] | None = None,
        attempts: int = 0,
    ) -> None:
        super().__init__(message)
        self.raw_output = raw_output
        self.errors = errors or []
        self.attempts = attempts
