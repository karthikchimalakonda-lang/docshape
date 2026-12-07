# Providers

A provider sends the prompt to a model and returns its text. Choose one with the `llm` argument, the `--llm` flag, or the `DOCSHAPE_LLM` environment variable.

| Spec | Backend | Install | Credentials |
|---|---|---|---|
| `anthropic:<model>` (alias `claude:`) | Claude Messages API | `docshape[anthropic]` | `ant auth login` or `ANTHROPIC_API_KEY` |
| `openai:<model>` | OpenAI Chat Completions | `docshape[openai]` | `OPENAI_API_KEY` |
| `ollama:<model>` | Local Ollama server | `docshape[openai]` | none |
| a function | Anything | — | yours |

Resolution order: `llm=` argument → `DOCSHAPE_LLM` → `anthropic:claude-opus-5-5`.

## Claude (default)

```python
extract("a.pdf", Model)                                     # claude-opus-5-5
extract("a.pdf", Model, llm="anthropic:claude-sonnet-5-5")  # balanced
extract("a.pdf", Model, llm="anthropic:claude-haiku-5-5")   # fastest, lowest cost
```

| Model | Good for |
|---|---|
| `claude-opus-5-5` | Complex documents, long tables, highest accuracy (default) |
| `claude-sonnet-5-5` | Most business documents at lower cost |
| `claude-haiku-5-5` | High-volume, simple documents (receipts, short forms) |

Advanced options through the provider class:

```python
from docshape import AnthropicProvider, extract

claude = AnthropicProvider("claude-opus-5-5", effort="high", max_tokens=32000)
extract("a.pdf", Model, llm=claude)
```

- `effort`: `low | medium | high | xhigh | max`. Higher effort means more careful reasoning and more tokens.
- On models that support it, docshape enables the server-side **refusal fallback**: if a safety check declines a request, the API retries it on a suitable model inside the same call. If the whole chain declines, docshape raises `ProviderError`.

## OpenAI

```python
extract("a.pdf", Model, llm="openai:<model-name>")
```

docshape asks for a JSON-object response. Name the model explicitly; docshape does not pick one for you.

## Ollama (local, free, private)

No data leaves your machine.

```bash
# 1. Install Ollama from https://ollama.com, then:
ollama pull llama3.2
pip install "docshape[openai]"
```

```python
extract("a.pdf", Model, llm="ollama:llama3.2", max_retries=3)
```

Set `OLLAMA_BASE_URL` if the server is not on `http://localhost:11434/v1`. Small models make more format errors: keep schemas small and allow an extra retry.

## Any OpenAI-compatible server (vLLM, LM Studio, gateways)

```python
from docshape import OpenAIProvider, extract

llm = OpenAIProvider("my-model", base_url="http://gpu-box:8000/v1", api_key="token")
extract("a.pdf", Model, llm=llm)
```

## A plain function

Any `fn(system: str, prompt: str) -> str` works:

```python
def my_llm(system: str, prompt: str) -> str:
    return my_company_gateway.complete(system=system, user=prompt)


extract("a.pdf", Model, llm=my_llm)
```

## Your own provider class (with token usage)

```python
from docshape import LLMResponse, register_provider


class GatewayProvider:
    name = "gateway"

    def __init__(self, model: str | None = None):
        self.model = model or "default"

    def complete(self, system: str, prompt: str) -> LLMResponse:
        reply = call_gateway(self.model, system, prompt)
        return LLMResponse(
            text=reply.text,
            model=self.model,
            input_tokens=reply.tokens_in,
            output_tokens=reply.tokens_out,
        )


register_provider("gateway", GatewayProvider)
# now usable everywhere, including the CLI:  --llm gateway:finance-v2
```
