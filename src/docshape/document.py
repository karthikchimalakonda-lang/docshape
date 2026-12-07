"""Load documents into page-indexed text.

A :class:`Document` is the input to every extraction. It keeps the text of
each page separately, so the LLM can cite page numbers and docshape can check
those citations against the source.
"""

from __future__ import annotations

import io
import os
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import ocr as _ocr
from .errors import DocumentLoadError
from .ocr import IMAGE_SUFFIXES, OCREngine, OCRMode

TEXT_SUFFIXES = {".txt", ".md", ".markdown", ".csv", ".tsv", ".json", ".xml", ".html", ".htm"}
PDF_SUFFIXES = {".pdf"}
SUPPORTED_SUFFIXES = TEXT_SUFFIXES | PDF_SUFFIXES | IMAGE_SUFFIXES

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
    ocr_pages: tuple[int, ...] = ()
    """Numbers of the pages whose text came from OCR."""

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
        return Document(
            name=self.name,
            pages=kept,
            metadata=dict(self.metadata),
            ocr_pages=tuple(n for n in self.ocr_pages if n in wanted),
        )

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
    ocr: OCRMode = "auto",
    ocr_engine: OCREngine | None = None,
) -> Document:
    """Load a PDF, image or text file (path or raw bytes) into a :class:`Document`.

    Args:
        source: A file path, raw bytes, or an existing ``Document``.
        name: Display name. Defaults to the file name.
        pages: Optional page selection, for example ``"1-3"`` or ``[1, 2]``.
        ocr: ``"auto"`` (default) OCRs scanned pages and images when the
            ``docshape[ocr]`` extra is installed. ``"always"`` OCRs every page,
            for PDFs whose text layer is garbled. ``"never"`` turns OCR off.
        ocr_engine: A different OCR backend: any callable that takes a Pillow
            image and returns its text. Defaults to the built-in RapidOCR.

    Raises:
        DocumentLoadError: The file is missing, unsupported, encrypted, or has
            no extractable text even after OCR.
    """
    mode = _ocr.check_mode(ocr)
    images: Callable[[list[int]], dict[int, Any]] | None = None

    if isinstance(source, Document):
        doc = source
    elif isinstance(source, (bytes, bytearray)):
        data = bytes(source)
        if data.lstrip()[:5] == b"%PDF-":
            doc, images = _load_pdf(data, name or "document.pdf")
        elif _ocr.looks_like_image(data):
            doc, images = _load_image(data, name or "image")
        else:
            doc = Document.from_text(data.decode("utf-8", errors="replace"), name or "document")
    else:
        path = Path(source)
        if not path.is_file():
            raise DocumentLoadError(f"file not found: {path}")
        suffix = path.suffix.lower()
        if suffix in PDF_SUFFIXES:
            doc, images = _load_pdf(path.read_bytes(), name or path.name)
        elif suffix in IMAGE_SUFFIXES:
            doc, images = _load_image(path.read_bytes(), name or path.name)
        elif suffix in TEXT_SUFFIXES:
            doc = Document.from_text(
                path.read_text(encoding="utf-8", errors="replace"), name or path.name
            )
        else:
            supported = ", ".join(sorted(SUPPORTED_SUFFIXES))
            raise DocumentLoadError(f"unsupported file type {suffix!r}; supported: {supported}")

    doc = doc.select(pages)
    if images is not None:
        doc = _apply_ocr(doc, images, mode, ocr_engine)
    if not any(p.text.strip() for p in doc.pages):
        raise DocumentLoadError(_no_text_message(doc.name, images is not None, mode, ocr_engine))
    return doc


def _no_text_message(name: str, can_ocr: bool, mode: OCRMode, engine: OCREngine | None) -> str:
    if not can_ocr:
        return f"{name!r} has no text."
    if mode == "never":
        return f"{name!r} has no text layer and OCR is off. Use ocr='auto' or --ocr auto."
    if engine is None and not _ocr.ocr_available():
        return (
            f"{name!r} has no extractable text. It looks like a scan or an image. "
            f"Install OCR support and retry: {_ocr.INSTALL_HINT}"
        )
    return f"{name!r}: OCR found no text. Check the scan quality (aim for 200 DPI or more)."


def _apply_ocr(
    doc: Document,
    images: Callable[[list[int]], dict[int, Any]],
    mode: OCRMode,
    engine: OCREngine | None,
) -> Document:
    if mode == "never":
        return doc
    targets = [p.number for p in doc.pages if mode == "always" or _ocr.needs_ocr(p.text)]
    if not targets:
        return doc
    if engine is None:
        if not _ocr.ocr_available():
            if mode == "always":
                raise DocumentLoadError(
                    f"ocr='always' needs the optional extra: {_ocr.INSTALL_HINT}"
                )
            return doc
        engine = _ocr.default_engine()

    rendered = images(targets)
    new_pages = []
    used = []
    for page in doc.pages:
        if page.number in rendered:
            try:
                text = engine(rendered[page.number]).strip()
            except DocumentLoadError:
                raise
            except Exception as exc:
                raise DocumentLoadError(
                    f"OCR failed on page {page.number} of {doc.name!r}: {exc}"
                ) from exc
            if mode == "always" or len(text) > len(page.text.strip()):
                page = Page(number=page.number, text=text)
                used.append(page.number)
        new_pages.append(page)
    return Document(
        name=doc.name, pages=tuple(new_pages), metadata=dict(doc.metadata), ocr_pages=tuple(used)
    )


def _load_image(data: bytes, name: str) -> tuple[Document, Callable[[list[int]], dict[int, Any]]]:
    frames = _ocr.open_images(data, name)
    doc = Document(
        name=name, pages=tuple(Page(number=i, text="") for i in range(1, len(frames) + 1))
    )
    return doc, lambda numbers: {n: frames[n - 1] for n in numbers}


def _load_pdf(data: bytes, name: str) -> tuple[Document, Callable[[list[int]], dict[int, Any]]]:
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
    doc = Document(name=name, pages=pages, metadata=meta)
    return doc, lambda numbers: _ocr.render_pdf_pages(data, numbers)
