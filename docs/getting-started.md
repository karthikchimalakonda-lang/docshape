# Getting started

This guide takes you from install to a verified extraction in about five minutes.

## 1. Install

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install "docshape[anthropic]"
```

| Extra | Installs | Use when |
|---|---|---|
| `docshape[anthropic]` | `anthropic` SDK | You use Claude (the default) |
| `docshape[openai]` | `openai` SDK | You use OpenAI, Ollama, vLLM or LM Studio |
| `docshape[ocr]` | RapidOCR, ONNX Runtime, pypdfium2 | You have scanned PDFs or images (see [OCR](ocr.md)) |
| `docshape[all]` | all of the above | You want everything |

Check the install:

```bash
docshape --version
docshape schemas
```

## 2. Authenticate

Claude is the default provider. Choose one option:

```bash
ant auth login                       # browser sign-in to the Claude Console (no key to copy)
export ANTHROPIC_API_KEY="sk-ant-..."   # or set a key (PowerShell: $env:ANTHROPIC_API_KEY="...")
```

Want to run without any account? Use a local model through [Ollama](providers.md#ollama-local-free-private).

## 3. Look at the text first

docshape reads the PDF's text layer. Check what the model will see:

```bash
docshape text invoice.pdf
```

If docshape says the file has no extractable text, it is a scan or an image. Install OCR support, then run the same command again:

```bash
pip install "docshape[ocr]"
docshape text scanned.pdf          # pages read by OCR show "(OCR)" in the header
```

## 4. Extract with a built-in schema

```bash
docshape extract invoice.pdf --schema invoice -o invoice.json
```

## 5. Extract with your own schema

Create `schemas.py`:

```python
from pydantic import BaseModel, Field


class Contract(BaseModel):
    parties: list[str] = Field(description="Legal names of all signing parties")
    effective_date: str | None = Field(None, description="YYYY-MM-DD")
    term_months: int | None = None
    governing_law: str | None = Field(None, description="Jurisdiction, e.g. 'England and Wales'")
```

Run it from the CLI:

```bash
docshape extract contract.pdf --schema schemas.py:Contract
```

Or from Python:

```python
from docshape import extract
from schemas import Contract

result = extract("contract.pdf", Contract)
print(result.data.parties)
```

## 6. Read the result

```python
result.data              # an instance of your schema
result.evidence          # {"field": FieldEvidence(page, quote, confidence, grounded)}
result.confidence        # mean confidence over all fields
result.ungrounded_fields # fields whose quote is NOT in the document
result.needs_review      # True if anything is ungrounded or below 0.7 confidence
result.to_json()         # everything as JSON
```

The JSON output has three parts:

```json
{
  "data":     { "...": "your schema, filled" },
  "evidence": { "total": { "page": 2, "quote": "Total Due: 22.00", "confidence": 0.9, "grounded": true } },
  "meta":     { "model": "claude-opus-5-5", "attempts": 1, "needs_review": false, "input_tokens": 1830 }
}
```

### What "grounded" means

```
model says: total = 22.0, quote = "Total Due: 22.00", page = 2
                                   │
docshape:   is "total due: 22.00" in page 2 text?  (ignores case and spacing)
                 │ yes → grounded = true
                 │ no  → search other pages → found: fix page, grounded = true
                 │                          → not found: grounded = false → needs_review
```

A grounded field is backed by real text in the document. An ungrounded field may still be correct, but nothing in the document confirms it. Send it to a person.

## Next steps

- [Writing schemas](schemas.md) for better accuracy
- [Providers](providers.md) to change model or run locally
- [Python API](python-api.md) for batches and error handling
