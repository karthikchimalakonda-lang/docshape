"""docshape: extract validated, typed JSON from PDFs and documents with any LLM.

Quick start::

    from docshape import extract

    result = extract("invoice.pdf", "invoice")
    print(result.data.total, result.confidence, result.ungrounded_fields)
"""

from ._version import __version__
from .document import Document, Page, load_document
from .errors import DocShapeError, DocumentLoadError, ExtractionError, ProviderError
from .extract import BatchItem, extract, extract_many
from .ocr import OCREngine, OCRMode, RapidOCREngine, ocr_available
from .providers import (
    AnthropicProvider,
    LLMResponse,
    OllamaProvider,
    OpenAIProvider,
    Provider,
    get_provider,
    register_provider,
)
from .result import ExtractionResult, FieldEvidence
from .schemas import BUILTIN_SCHEMAS

__all__ = [
    "BUILTIN_SCHEMAS",
    "AnthropicProvider",
    "BatchItem",
    "DocShapeError",
    "Document",
    "DocumentLoadError",
    "ExtractionError",
    "ExtractionResult",
    "FieldEvidence",
    "LLMResponse",
    "OCREngine",
    "OCRMode",
    "OllamaProvider",
    "OpenAIProvider",
    "Page",
    "Provider",
    "ProviderError",
    "RapidOCREngine",
    "__version__",
    "extract",
    "extract_many",
    "get_provider",
    "load_document",
    "ocr_available",
    "register_provider",
]
