"""The provider interface every LLM backend implements."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol, runtime_checkable


@dataclass
class LLMResponse:
    """Text returned by a provider, plus usage numbers when available."""

    text: str
    model: str = ""
    input_tokens: int = 0
    output_tokens: int = 0
    raw: object = field(default=None, repr=False)


@runtime_checkable
class Provider(Protocol):
    """An LLM backend.

    Implement ``complete`` to plug in any model. It receives a system prompt
    and a user prompt, and returns the model's text reply.
    """

    name: str
    model: str

    def complete(self, system: str, prompt: str) -> LLMResponse: ...
