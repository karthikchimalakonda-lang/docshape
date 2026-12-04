"""Load documents into page-indexed text.

A :class:`Document` is the input to every extraction. It keeps the text of
each page separately, so the LLM can cite page numbers and docshape can check
those citations against the source.
"""

from __future__ import annotations

import io
import os
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from .errors import DocumentLoadError

TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".xml", ".html", ".htm"}
PDF_SUFFIXES = {".pdf"}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | PDF_SUFFIXES

PathLike = str | os.PathLike[str]


@dataclass(frozen=True)
class Page:
    """One page of a document. ``number`` is 1-based."""

    number: int
    text: str


@dataclass(frozen=True)
class Document:
    """A loaded document: a name plus its pages, in order."""

    name: str
    pages: tuple[Page, ...]
    metadata: dict[str, str] = field(default_factory=dict)

    @property
    def text(self) -> str:
        """All page text joined with blank lines."""
        return "\n\n".join(p.text for p in self.pages)

    @property
    def page_count(self) -> int:
        return len(self.pages)

    def page(self, number: int) -> Page:
        """Return the page with this 1-based number."""
        for p in self.pages:
            if p.number == number:
                return p
        raise KeyError(f"page {number} is not in {self.name!r}")

    def select(self, pages: str | Iterable[int] | None) -> Document:
        """Return a new document that keeps only the given pages.

        ``pages`` accepts ``"1-3,5"`` style strings or an iterable of numbers.
        Page numbers keep their original values, so citations stay correct.
        """
        if pages is None:
            return self
        wanted = parse_page_spec(pages, self.page_count) if isinstance(pages, str) else set(pages)
        missing = sorted(n for n in wanted if n < 1 or n > self.page_count)
        if missing:
            raise DocumentLoadError(
                f"{self.name!r} has {self.page_count} page(s); cannot select {missing}"
            )
        kept = tuple(p for p in self.pages if p.number in wanted)
        return Document(name=self.name, pages=kept, metadata=dict(self.metadata))

    @classmethod
    def from_text(cls, text: str, name: str = "text") -> Document:
        """Build a document from a string. Form feeds (``\\f``) split pages."""
        chunks = text.split("\f") if "\f" in text else [text]
        pages = tuple(Page(number=i, text=c.strip()) for i, c in enumerate(chunks, start=1))
        return cls(name=name, pages=pages)


Source = PathLike | bytes | Document
"""Anything :func:`load_document` accepts."""


def parse_page_spec(spec: str, page_count: int) -> set[int]:
    """Parse ``"1-3,5,8-"`` into a set of page numbers.

    An open range (``"8-"``) runs to the last page.
    """
    result: set[int] = set()
    for raw in spec.split(","):
        part = raw.strip()
        if not part:
            continue
        try:
            if "-" in part:
                start_s, end_s = part.split("-", 1)
                start = int(start_s) if start_s.strip() else 1
                end = int(end_s) if end_s.strip() else page_count
                if start > end:
                    raise ValueError
                result.update(range(start, end + 1))
            else:
                result.add(int(part))
        except ValueError:
            raise DocumentLoadError(f"invalid page spec {spec!r} (example: '1-3,5')") from None
    return result


def load_document(
    source: Source,
    *,
    name: str | None = None,
    pages: str | Sequence[int] | None = None,
) -> Document:
    """Load a PDF or text file (path or raw bytes) into a :class:`Document`.

    Args:
        source: A file path, raw PDF bytes, or an existing ``Document``.
        name: Display name. Defaults to the file name.
        pages: Optional page selection, for example ``"1-3"`` or ``[1, 2]``.

    Raises:
        DocumentLoadError: The file is missing, unsupported, encrypted, or has
            no extractable text (for example, a scanned PDF without OCR).
    """
    if isinstance(source, Document):
        doc = source
    elif isinstance(source, (bytes, bytearray)):
        data = bytes(source)
        if data.lstrip()[:5] == b"%PDF-":
            doc = _load_pdf(data, name or "document.pdf")
        else:
            doc = Document.from_text(data.decode("utf-8", errors="replace"), name or "document")
    else:
        path = Path(source)
        if not path.is_file():
            raise DocumentLoadError(f"file not found: {path}")
        suffix = path.suffix.lower()
        if suffix in PDF_SUFFIXES:
            doc = _load_pdf(path.read_bytes(), name or path.name)
        elif suffix in TEXT_SUFFIXES:
            doc = Document.from_text(
                path.read_text(encoding="utf-8", errors="replace"), name or path.name
            )
        else:
            supported = ", ".join(sorted(SUPPORTED_SUFFIXES))
            raise DocumentLoadError(f"unsupported file type {suffix!r}; supported: {supported}")

    doc = doc.select(pages)
    if not any(p.text.strip() for p in doc.pages):
        raise DocumentLoadError(
            f"{doc.name!r} has no extractable text. It may be a scanned image. "
            "Run OCR first (for example `ocrmypdf in.pdf out.pdf`), then retry."
        )
    return doc


def _load_pdf(data: bytes, name: str) -> Document:
    try:
        from pypdf import PdfReader
        from pypdf.errors import PdfReadError
    except ImportError as exc:  # pragma: no cover - pypdf is a hard dependency
        raise DocumentLoadError("pypdf is required to read PDFs: pip install pypdf") from exc

    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            try:
                ok = bool(reader.decrypt(""))
            except Exception:
                ok = False
            if not ok:
                raise DocumentLoadError(f"{name!r} is password-protected; decrypt it first")
        pages = tuple(
            Page(number=i, text=(page.extract_text() or "").strip())
            for i, page in enumerate(reader.pages, start=1)
        )
        meta = {k.lstrip("/"): str(v) for k, v in (reader.metadata or {}).items() if v}
    except DocumentLoadError:
        raise
    except (PdfReadError, ValueError, OSError) as exc:
        raise DocumentLoadError(f"could not read PDF {name!r}: {exc}") from exc
    return Document(name=name, pages=pages, metadata=meta)
