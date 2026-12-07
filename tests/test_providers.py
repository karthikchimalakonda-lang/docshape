from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from docshape import AnthropicProvider, OpenAIProvider, ProviderError, get_provider
from docshape.providers import CallableProvider, OllamaProvider


class _Recorder:
    def __init__(self, response: Any) -> None:
        self.response = response
        self.kwargs: dict[str, Any] | None = None

    def create(self, **kwargs: Any) -> Any:
        self.kwargs = kwargs
        return self.response


def _claude_response(stop_reason: str = "end_turn", text: str = '{"data": {}}') -> Any:
    return SimpleNamespace(
        stop_reason=stop_reason,
        stop_details=SimpleNamespace(category="cyber") if stop_reason == "refusal" else None,
        content=[
            SimpleNamespace(type="thinking", thinking=""),
            SimpleNamespace(type="text", text=text),
        ],
        usage=SimpleNamespace(input_tokens=100, output_tokens=20),
        model="claude-opus-5-5",
    )


def _fake_anthropic(response: Any) -> tuple[Any, _Recorder, _Recorder]:
    std, beta = _Recorder(response), _Recorder(response)
    client = SimpleNamespace(messages=std, beta=SimpleNamespace(messages=beta))
    return client, std, beta


def test_default_is_claude_opus() -> None:
    client, _, _ = _fake_anthropic(_claude_response())
    provider = get_provider(None, client=client)
    assert isinstance(provider, AnthropicProvider)
    assert provider.model == "claude-opus-5-5"


def test_env_var_selects_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOCSHAPE_LLM", "anthropic:claude-haiku-5-5")
    client, _, _ = _fake_anthropic(_claude_response())
    assert get_provider(None, client=client).model == "claude-haiku-5-5"


def test_unknown_provider() -> None:
    with pytest.raises(ProviderError, match="unknown provider"):
        get_provider("nosuch:model")


def test_callable_is_wrapped() -> None:
    def my_llm(system: str, prompt: str) -> str:
        return "{}"

    provider = get_provider(my_llm)
    assert isinstance(provider, CallableProvider)
    assert provider.complete("s", "p").text == "{}"


def test_anthropic_uses_fallbacks_on_supported_model() -> None:
    client, std, beta = _fake_anthropic(_claude_response())
    provider = AnthropicProvider("claude-opus-5-5", client=client, effort="high")
    reply = provider.complete("SYS", "PROMPT")
    assert reply.text == '{"data": {}}'
    assert reply.input_tokens == 100
    assert std.kwargs is None
    assert beta.kwargs is not None
    assert beta.kwargs["fallbacks"] == "default"
    assert beta.kwargs["output_config"] == {"effort": "high"}
    assert beta.kwargs["system"] == "SYS"


def test_anthropic_plain_call_on_other_models() -> None:
    client, std, beta = _fake_anthropic(_claude_response())
    AnthropicProvider("claude-haiku-5-5", client=client).complete("s", "p")
    assert beta.kwargs is None
    assert std.kwargs is not None and "output_config" not in std.kwargs


@pytest.mark.parametrize(("reason", "match"), [("refusal", "declined"), ("max_tokens", "max")])
def test_anthropic_bad_stop_reasons(reason: str, match: str) -> None:
    client, _, _ = _fake_anthropic(_claude_response(stop_reason=reason))
    with pytest.raises(ProviderError, match=match):
        AnthropicProvider(client=client).complete("s", "p")


def _openai_response(content: str = "{}", finish: str = "stop") -> Any:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=content), finish_reason=finish)],
        usage=SimpleNamespace(prompt_tokens=5, completion_tokens=3),
        model="m",
    )


def test_openai_requires_model() -> None:
    with pytest.raises(ProviderError, match="model explicitly"):
        get_provider("openai")


def test_openai_json_mode() -> None:
    rec = _Recorder(_openai_response('{"a": 1}'))
    client = SimpleNamespace(chat=SimpleNamespace(completions=rec))
    reply = OpenAIProvider("m", client=client).complete("s", "p")
    assert reply.text == '{"a": 1}'
    assert rec.kwargs is not None
    assert rec.kwargs["response_format"] == {"type": "json_object"}
    assert rec.kwargs["messages"][0] == {"role": "system", "content": "s"}


def test_openai_length_cutoff() -> None:
    rec = _Recorder(_openai_response(finish="length"))
    client = SimpleNamespace(chat=SimpleNamespace(completions=rec))
    with pytest.raises(ProviderError, match="cut off"):
        OpenAIProvider("m", client=client).complete("s", "p")


def test_ollama_defaults_to_local_server() -> None:
    provider = get_provider("ollama:llama3.2")
    assert isinstance(provider, OllamaProvider)
    assert provider.model == "llama3.2"
    assert "11434" in str(provider._client.base_url)
