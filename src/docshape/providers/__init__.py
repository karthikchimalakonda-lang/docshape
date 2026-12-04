"""LLM providers and the ``"provider:model"`` resolver."""

from __future__ import annotations

import os
from collections.abc import Callable
from typing import Any

from ..errors import ProviderError
from .anthropic import AnthropicProvider
from .base import LLMResponse, Provider
from .openai import OllamaProvider, OpenAIProvider

DEFAULT_LLM = "anthropic:claude-opus-5-5"
ENV_VAR = "DOCSHAPE_LLM"

_REGISTRY: dict[str, Callable[..., Provider]] = {
    "anthropic": AnthropicProvider,
    "claude": AnthropicProvider,
    "openai": OpenAIProvider,
    "ollama": OllamaProvider,
}

LLMSpec = str | Provider | Callable[[str, str], str] | None
"""What ``llm=`` accepts: a ``"provider:model"`` string, a Provider, or a function."""


class CallableProvider:
    """Wrap a plain ``fn(system, prompt) -> str`` as a provider."""

    name = "callable"

    def __init__(self, fn: Callable[[str, str], str], model: str = "custom") -> None:
        self._fn = fn
        self.model = getattr(fn, "__name__", model)

    def complete(self, system: str, prompt: str) -> LLMResponse:
        return LLMResponse(text=self._fn(system, prompt), model=self.model)


def register_provider(name: str, factory: Callable[..., Provider]) -> None:
    """Make ``"name:model"`` resolve to ``factory(model)``."""
    _REGISTRY[name.lower()] = factory


def get_provider(llm: LLMSpec = None, **kwargs: Any) -> Provider:
    """Resolve ``llm`` into a :class:`Provider`.

    Resolution order: the argument, then the ``DOCSHAPE_LLM`` environment
    variable, then ``anthropic:claude-opus-5-5``.

    Examples: ``"anthropic:claude-haiku-5-5"``, ``"openai:<model>"``,
    ``"ollama:llama3.2"``, or any ``fn(system, prompt) -> str``.
    """
    if llm is None:
        llm = os.environ.get(ENV_VAR) or DEFAULT_LLM
    if isinstance(llm, str):
        provider_name, _, model = llm.partition(":")
        factory = _REGISTRY.get(provider_name.strip().lower())
        if factory is None:
            known = ", ".join(sorted(_REGISTRY))
            raise ProviderError(f"unknown provider {provider_name!r}; known: {known}")
        return factory(model.strip() or None, **kwargs)
    if isinstance(llm, Provider):
        return llm
    if callable(llm):
        return CallableProvider(llm)
    raise ProviderError(f"cannot use {type(llm).__name__} as an LLM")


__all__ = [
    "DEFAULT_LLM",
    "AnthropicProvider",
    "CallableProvider",
    "LLMResponse",
    "LLMSpec",
    "OllamaProvider",
    "OpenAIProvider",
    "Provider",
    "get_provider",
    "register_provider",
]
