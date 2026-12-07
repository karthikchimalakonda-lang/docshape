"""OpenAI and OpenAI-compatible providers (OpenAI, Ollama, vLLM, LM Studio, ...)."""

from __future__ import annotations

import os
from typing import Any

from ..errors import ProviderError
from .base import LLMResponse

OLLAMA_BASE_URL = "http://localhost:11434/v1"


class OpenAIProvider:
    """Call any server that speaks the OpenAI Chat Completions API.

    Args:
        model: Model name. Required: docshape does not guess a default.
        base_url: Endpoint for OpenAI-compatible servers. ``None`` means OpenAI.
        api_key: Key. Defaults to ``OPENAI_API_KEY``.
        json_mode: Ask the server for a JSON object response.
        client: Optional pre-built ``openai.OpenAI`` client.
    """

    name = "openai"

    def __init__(
        self,
        model: str | None = None,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        json_mode: bool = True,
        client: Any = None,
        **client_kwargs: Any,
    ) -> None:
        if not model:
            raise ProviderError(
                "Name the model explicitly, for example 'openai:<model>' or 'ollama:llama3.2'."
            )
        self.model = model
        self.json_mode = json_mode
        if client is None:
            try:
                import openai
            except ImportError as exc:
                raise ProviderError(
                    "This provider needs the OpenAI SDK: pip install 'docshape[openai]'"
                ) from exc
            try:
                client = openai.OpenAI(base_url=base_url, api_key=api_key, **client_kwargs)
            except openai.OpenAIError as exc:
                raise ProviderError(f"Could not create the {self.name} client: {exc}") from exc
        self._client = client

    def complete(self, system: str, prompt: str) -> LLMResponse:
        import openai

        params: dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        if self.json_mode:
            params["response_format"] = {"type": "json_object"}
        try:
            response = self._client.chat.completions.create(**params)
        except openai.AuthenticationError as exc:
            raise ProviderError(f"{self.name} authentication failed; check the API key.") from exc
        except openai.APIStatusError as exc:
            raise ProviderError(f"{self.name} API error {exc.status_code}: {exc}") from exc
        except openai.APIConnectionError as exc:
            raise ProviderError(f"Could not reach the {self.name} server.") from exc

        choice = response.choices[0]
        if choice.finish_reason == "length":
            raise ProviderError("Output was cut off (length). Select fewer pages.")
        usage = getattr(response, "usage", None)
        return LLMResponse(
            text=choice.message.content or "",
            model=getattr(response, "model", self.model),
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
            raw=response,
        )


class OllamaProvider(OpenAIProvider):
    """Run a local model with Ollama. Free, private, no API key.

    Uses Ollama's OpenAI-compatible endpoint. Override the address with
    ``OLLAMA_BASE_URL``.
    """

    name = "ollama"

    def __init__(self, model: str | None = None, **kwargs: Any) -> None:
        kwargs.setdefault("base_url", os.environ.get("OLLAMA_BASE_URL", OLLAMA_BASE_URL))
        kwargs.setdefault("api_key", "ollama")
        super().__init__(model, **kwargs)
