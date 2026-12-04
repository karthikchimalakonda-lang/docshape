"""Anthropic Claude provider (official ``anthropic`` SDK)."""

from __future__ import annotations

from typing import Any

from ..errors import ProviderError
from .base import LLMResponse

DEFAULT_MODEL = "claude-opus-5-5"

# Models that accept the server-side refusal fallback parameter. On these, a
# policy decline is retried on a suitable model inside the same request.
_FALLBACK_MODELS = {
    "claude-fable-5-2",
    "claude-fable-5-1",
    "claude-opus-5-5",
    "claude-opus-5",
    "claude-sonnet-5-5",
}
_FALLBACK_BETA = "server-side-fallback-2026-07-01"


class AnthropicProvider:
    """Call Claude through the Messages API.

    Credentials come from the SDK's normal chain: ``ANTHROPIC_API_KEY``, or a
    profile created with ``ant auth login``.

    Args:
        model: Claude model ID. Defaults to ``claude-opus-5-5``.
        max_tokens: Output cap per call.
        effort: Optional ``low | medium | high | xhigh | max``.
        client: Optional pre-built ``anthropic.Anthropic`` client.
    """

    name = "anthropic"

    def __init__(
        self,
        model: str | None = None,
        *,
        max_tokens: int = 16000,
        effort: str | None = None,
        client: Any = None,
        **client_kwargs: Any,
    ) -> None:
        self.model = model or DEFAULT_MODEL
        self.max_tokens = max_tokens
        self.effort = effort
        if client is None:
            try:
                import anthropic
            except ImportError as exc:
                raise ProviderError(
                    "The Anthropic provider needs the SDK: pip install 'docshape[anthropic]'"
                ) from exc
            try:
                client = anthropic.Anthropic(**client_kwargs)
            except anthropic.AnthropicError as exc:
                raise ProviderError(
                    f"Could not create the Anthropic client: {exc}. "
                    "Run `ant auth login` or set ANTHROPIC_API_KEY."
                ) from exc
        self._client = client

    def complete(self, system: str, prompt: str) -> LLMResponse:
        import anthropic

        params: dict[str, Any] = {
            "model": self.model,
            "max_tokens": self.max_tokens,
            "system": system,
            "messages": [{"role": "user", "content": prompt}],
        }
        if self.effort:
            params["output_config"] = {"effort": self.effort}

        try:
            if self.model in _FALLBACK_MODELS:
                response = self._client.beta.messages.create(
                    betas=[_FALLBACK_BETA], fallbacks="default", **params
                )
            else:
                response = self._client.messages.create(**params)
        except anthropic.AuthenticationError as exc:
            raise ProviderError(
                "Anthropic authentication failed. Run `ant auth login` or set ANTHROPIC_API_KEY."
            ) from exc
        except anthropic.NotFoundError as exc:
            raise ProviderError(f"Unknown Anthropic model {self.model!r}.") from exc
        except anthropic.RateLimitError as exc:
            raise ProviderError("Anthropic rate limit reached after retries.") from exc
        except anthropic.APIStatusError as exc:
            raise ProviderError(f"Anthropic API error {exc.status_code}: {exc.message}") from exc
        except anthropic.APIConnectionError as exc:
            raise ProviderError("Could not reach the Anthropic API.") from exc

        if response.stop_reason == "refusal":
            details = getattr(response, "stop_details", None)
            category = getattr(details, "category", None) if details else None
            raise ProviderError(f"Claude declined this request (category: {category}).")
        if response.stop_reason == "max_tokens":
            raise ProviderError(
                f"Output hit max_tokens={self.max_tokens}. Increase max_tokens or "
                "select fewer pages."
            )

        text = "".join(b.text for b in response.content if b.type == "text")
        usage = response.usage
        return LLMResponse(
            text=text,
            model=getattr(response, "model", self.model),
            input_tokens=getattr(usage, "input_tokens", 0) or 0,
            output_tokens=getattr(usage, "output_tokens", 0) or 0,
            raw=response,
        )
