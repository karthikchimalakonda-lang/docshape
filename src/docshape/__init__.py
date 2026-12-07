"""docshape: extract validated, typed JSON from PDFs and documents with any LLM."""

from ._version import __version__
from .document import Document, Page, load_document
from .errors import DocShapeError, DocumentLoadError, ExtractionError, ProviderError

__all__ = [
    "DocShapeError",
    "Document",
    "DocumentLoadError",
    "ExtractionError",
    "Page",
    "ProviderError",
    "__version__",
    "load_document",
]
