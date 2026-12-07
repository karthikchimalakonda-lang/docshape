# Python API

Everything public is importable from `docshape`.

## `extract()`

```python
extract(
    source,                 # path, bytes, or Document
    schema,                 # Pydantic model class, or "invoice" | "receipt" | "resume" | "bank_statement"
    *,
    llm=None,               # "provider:model", a Provider, or fn(system, prompt) -> str
    pages=None,             # "1-3,5" or [1, 2, 3]
    instructions=None,      # extra guidance for the model, plain language
    max_retries=2,          # extra attempts when the reply is invalid
    max_chars=600_000,      # refuse longer input instead of truncating it
) -> ExtractionResult
```

| Argument | Notes |
|---|---|
| `source` | `.pdf`, `.txt`, `.md`, `.csv`, `.tsv`, `.json`, `.xml`, `.html`. Raw bytes starting with `%PDF-` are read as PDF. |
| `schema` | Field `description`s are sent to the model. Validators run on the reply. |
| `llm` | Default order: argument → `DOCSHAPE_LLM` env var → `anthropic:claude-opus-5-5`. |
| `pages` | Page numbers in results stay the original numbers. |
| `max_retries` | `0` means one attempt only. Each retry shows the model its previous reply and the errors. |

**Raises:** `DocumentLoadError`, `ProviderError`, `ExtractionError`. All three derive from `DocShapeError`.

## `ExtractionResult`

| Member | Type | Meaning |
|---|---|---|
| `data` | your model | The validated object |
| `evidence` | `dict[str, FieldEvidence]` | One entry per filled top-level field |
| `confidence` | `float \| None` | Mean of field confidences |
| `ungrounded_fields` | `list[str]` | Fields whose quote is not in the document |
| `low_confidence(threshold=0.7)` | `list[str]` | Fields below the threshold |
| `needs_review` | `bool` | Any ungrounded or low-confidence field |
| `document`, `pages` | `str`, `list[int]` | What was read |
| `ocr_pages` | `list[int]` | Pages whose text came from OCR (empty for text PDFs) |
| `provider`, `model` | `str` | What answered |
| `attempts` | `int` | LLM calls used (1 = first try) |
| `input_tokens`, `output_tokens` | `int` | Summed over attempts |
| `elapsed_seconds` | `float` | Wall time |
| `raw_output` | `str` | Last raw model reply |
| `to_dict()`, `to_json(indent=2)` | | Serialized `data` + `evidence` + `meta` |

## `FieldEvidence`

| Field | Meaning |
|---|---|
| `page` | 1-based page number (corrected if the model cited the wrong page) |
| `quote` | Text from the document that supports the value |
| `confidence` | 0–1, from the model, or `None` |
| `grounded` | `True` when `quote` is found in the document text |

## `extract_many()`

```python
from docshape import extract_many

items = extract_many(["a.pdf", "b.pdf", "c.pdf"], "invoice", concurrency=4, pages="1-2")
for item in items:  # same order as the input
    if item.ok:
        print(item.source, item.result.data.total)
    else:
        print(item.source, "failed:", item.error)
```

One bad file does not stop the batch. Extra keyword arguments go to `extract()`.

## `load_document()`

```python
from docshape import load_document

doc = load_document("report.pdf", pages="1-2")
doc.page_count, doc.text, doc.page(1).text, doc.metadata, doc.ocr_pages
```

| Argument | Default | Meaning |
|---|---|---|
| `pages` | all | `"1-3,5"` or a list of numbers |
| `ocr` | `"auto"` | `"auto"`, `"always"` or `"never"`. See [OCR](ocr.md). |
| `ocr_engine` | RapidOCR | Any callable: Pillow image -> text |

`extract()` and `extract_many()` accept `ocr=` and `ocr_engine=` too.

Use it to inspect input, or to build a `Document` once and pass it to `extract()` many times with different schemas.

## Error handling

```python
from docshape import extract, DocumentLoadError, ProviderError, ExtractionError

try:
    result = extract("invoice.pdf", "invoice")
except DocumentLoadError as e:  # missing, encrypted, scanned, unsupported, too long
    ...
except ProviderError as e:  # auth, rate limit, network, refusal, output cut off
    ...
except ExtractionError as e:  # still invalid after retries
    print(e.attempts, e.errors, e.raw_output[:500])
```

## Testing your own code

`docshape.testing` gives you offline helpers:

```python
from pydantic import BaseModel
from docshape import extract
from docshape.testing import fake_llm, make_text_pdf


class Order(BaseModel):
    order_id: str
    total: float


pdf = make_text_pdf(["Order SO-1\nTotal: 10.00"])
llm = fake_llm(
    {
        "data": {"order_id": "SO-1", "total": 10.0},
        "evidence": {"total": {"page": 1, "quote": "Total: 10.00", "confidence": 1}},
    }
)

result = extract(pdf, Order, llm=llm)
assert result.data.total == 10.0
assert llm.calls[0][1]  # the prompt docshape sent
```
