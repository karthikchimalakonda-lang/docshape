"""docshape: extract validated, typed JSON from PDFs and documents with any LLM."""

from ._version import __version__
from .document import Document, Page, load_document
from .errors import DocShapeError, DocumentLoadError, ExtractionError, ProviderError
from .providers import (
    AnthropicProvider,
    LLMResponse,
    OllamaProvider,
    OpenAIProvider,
    Provider,
    get_provider,
    register_provider,
)

__all__ = [
    "AnthropicProvider",
    "DocShapeError",
    "Document",
    "DocumentLoadError",
    "ExtractionError",
    "LLMResponse",
    "OllamaProvider",
    "OpenAIProvider",
    "Page",
    "Provider",
    "ProviderError",
    "__version__",
    "get_provider",
    "load_document",
    "register_provider",
]
