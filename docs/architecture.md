# Architecture

## Pipeline

```mermaid
flowchart TD
    subgraph Load["document.py"]
        A[Path / bytes / Document] --> B{Suffix}
        B -- .pdf --> C[pypdf: text per page]
        B -- text types --> D[Split on form feed]
        C --> E[Document: pages with 1-based numbers]
        D --> E
        E --> F{Any text?}
        F -- no --> X1[DocumentLoadError: scanned, run OCR]
    end

    subgraph Prompt["prompt.py"]
        F -- yes --> G[System rules + JSON Schema + page-tagged text]
    end

    subgraph Loop["extract.py"]
        G --> H[provider.complete]
        H --> I[parse_json_object: strip fences, find object]
        I --> J[split_envelope: data + evidence]
        J --> K{schema.model_validate}
        K -- error --> L[build_retry_prompt: previous reply + errors]
        L --> H
        K -- ok --> M[ground_evidence]
    end

    M --> N[ExtractionResult]
    L -. retries exhausted .-> X2[ExtractionError]
```

## Modules

| Module | Responsibility |
|---|---|
| `document.py` | Load PDF/text into `Document` → `Page`s. Page selection. Scanned/encrypted detection. |
| `prompt.py` | The system prompt, document rendering with `<page number="N">` tags, retry prompt. |
| `providers/` | `Provider` protocol, Anthropic, OpenAI, Ollama, callable wrapper, `"name:model"` registry. |
| `extract.py` | Orchestration, JSON parsing, validation retry loop, grounding, batch runner. |
| `result.py` | `ExtractionResult`, `FieldEvidence`, serialization, review signals. |
| `schemas/` | Built-in models and schema resolution (`name`, `module:Class`, `file.py:Class`). |
| `cli.py` | `argparse` front end over the same public API. |
| `testing.py` | `make_text_pdf`, `fake_llm` for offline tests. |

## Reply contract

The model must reply with one JSON object:

```json
{
  "data": { "...": "matches the schema" },
  "evidence": {
    "<top-level field>": { "page": 2, "quote": "exact text", "confidence": 0.93 }
  }
}
```

A bare data object (no envelope) is accepted, with no evidence. All its fields are then ungrounded. This keeps small local models usable.

## Grounding algorithm

```mermaid
flowchart LR
    Q[quote from model] --> N[normalize: casefold + collapse whitespace]
    N --> P{in cited page?}
    P -- yes --> G1[grounded, page kept]
    P -- no --> S{in any page?}
    S -- yes --> G2[grounded, page corrected]
    S -- no --> U[ungrounded]
    E[field has value but no evidence] --> U
```

Only fields with a value are checked. `None`, `[]` and `{}` are skipped.

## Design decisions

| Decision | Reason |
|---|---|
| Prompted JSON + validation retry, not provider-specific structured output | Works the same on every provider, including small local models and plain functions. Pydantic validators still run. |
| Refuse documents over `max_chars` | Silent truncation produces confident, wrong data. The caller chooses pages. |
| Evidence per top-level field | Keeps the reply small and the check reliable. Nested evidence is on the roadmap. |
| Text grounding, not value matching | Values are often reformatted (dates, numbers). The quote is the stable anchor. |
| Hard dependencies: `pydantic`, `pypdf` only | Fast install. Model SDKs are optional extras. |
| Providers are a `Protocol` | Any object with `name`, `model`, `complete()` works. No base class to inherit. |
