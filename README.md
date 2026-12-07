<h1 align="center">docshape</h1>

<p align="center">
  <b>Turn PDFs and documents into validated, typed JSON — with any LLM.</b><br>
  Your Pydantic schema in. Clean data out. Every value traced to the page and quote it came from.
</p>

<p align="center">
  <a href="https://github.com/karthikchimalakonda-lang/docshape/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/karthikchimalakonda-lang/docshape/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://pypi.org/project/docshape/"><img alt="PyPI" src="https://img.shields.io/pypi/v/docshape.svg"></a>
  <a href="https://pypi.org/project/docshape/"><img alt="Python" src="https://img.shields.io/pypi/pyversions/docshape.svg"></a>
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-blue.svg"></a>
</p>

<p align="center">
  <img alt="docshape extracting a two-page invoice into validated JSON with evidence for every field" src="https://raw.githubusercontent.com/karthikchimalakonda-lang/docshape/main/docs/assets/demo.gif" width="760">
  <br><sub>A real run on <a href="https://github.com/karthikchimalakonda-lang/docshape/blob/main/examples/sample_invoice.pdf">examples/sample_invoice.pdf</a> with Claude Opus 5.5: 12/12 fields grounded, 1 attempt, ~8 s. Regenerate with <code>scripts/make_demo_gif.py</code>.</sub>
</p>

```python
from docshape import extract

result = extract("invoice.pdf", "invoice")

result.data.total            # 119770.0      <- typed, validated
result.evidence["total"]     # page=2, quote="119,770.00", confidence=0.97, grounded=True
result.needs_review          # False         <- every value was found in the document
```

---

## Why docshape

Most PDF-to-LLM tools stop at "here is some Markdown" or "here is some JSON". In production you need more:

| Problem | What docshape does |
|---|---|
| LLM returns malformed or wrong-typed JSON | Validates against **your Pydantic model**. On failure, sends the exact errors back and retries. |
| LLM invents a value that is not in the document | Asks for a **page + exact quote** per field, then **checks the quote against the PDF text**. Unverified fields are flagged. |
| You need to know what to trust | Per-field `confidence`, `grounded`, and one `needs_review` flag to route work to humans. |
| Scanned PDFs and phone photos | **Built-in local OCR** (`docshape[ocr]`). No system install, no cloud. Scanned pages are detected and read automatically. |
| Locked into one vendor | Claude, OpenAI, **Ollama (local, free)**, or any function `fn(system, prompt) -> str`. |
| Glue code for every project | One function, one CLI, built-in schemas for invoices, receipts, resumes and bank statements. |

## How it works

```mermaid
flowchart LR
    A[PDF / image / TXT] -->|pypdf, or OCR for scans| B[Pages with numbers]
    S[Your Pydantic schema] --> P[Prompt]
    B --> P
    P --> L{{LLM: Claude / OpenAI / Ollama / custom}}
    L --> J[Parse JSON]
    J --> V{Pydantic valid?}
    V -- no: send errors back --> L
    V -- yes --> G[Check each quote against page text]
    G --> R[ExtractionResult: data + evidence + needs_review]
```

## Install

```bash
pip install "docshape[anthropic]"   # Claude (default provider)
pip install "docshape[openai]"      # OpenAI, Ollama, vLLM, LM Studio, any OpenAI-compatible server
pip install "docshape[ocr]"         # add OCR for scanned PDFs and images (local, no API)
pip install "docshape[all]"         # everything
```

Requires Python 3.10+.

## Quick start (60 seconds)

**1. Authenticate** (Claude is the default provider):

```bash
ant auth login                 # browser sign-in, or:
export ANTHROPIC_API_KEY=...   # PowerShell: $env:ANTHROPIC_API_KEY="..."
```

**2. Extract from the command line:**

```bash
docshape extract invoice.pdf --schema invoice
```

**3. Or from Python, with your own schema:**

```python
from pydantic import BaseModel
from docshape import extract


class Order(BaseModel):
    order_id: str
    customer: str
    total: float


result = extract("order.pdf", Order)
print(result.data)  # Order(order_id='SO-1042', customer='Globex', total=1250.0)
print(result.to_json())  # data + evidence + run metadata
```

No PDF handy? Try the sample: `docshape extract examples/sample_invoice.pdf -s invoice`.

## Choose your model

```python
extract("a.pdf", Order)                                   # Claude Opus 5.5 (default)
extract("a.pdf", Order, llm="anthropic:claude-haiku-5-5") # faster, cheaper Claude
extract("a.pdf", Order, llm="openai:<model-name>")        # OpenAI
extract("a.pdf", Order, llm="ollama:llama3.2")            # local and free, no API key
extract("a.pdf", Order, llm=my_function)                  # anything: fn(system, prompt) -> str
```

Set a default once with `DOCSHAPE_LLM=anthropic:claude-haiku-5-5`. See [docs/providers.md](docs/providers.md).

## Command line

```bash
docshape extract invoice.pdf -s invoice                    # JSON to stdout
docshape extract invoice.pdf -s invoice -o invoice.json    # JSON to a file
docshape extract ./inbox -s receipt -o ./out               # a whole folder, in parallel
docshape extract po.pdf -s schemas.py:PurchaseOrder        # your own schema file
docshape extract big.pdf -s invoice --pages 1-3            # only some pages
docshape extract receipt.jpg -s receipt                    # scans and photos (needs [ocr])
docshape extract ./inbox -s invoice --strict               # exit 3 if anything needs review
docshape text invoice.pdf                                  # see the text the model sees
docshape schemas                                           # list built-in schemas
```

Full reference: [docs/cli.md](docs/cli.md).

## Scanned documents and photos

Scanned PDFs and images go through built-in OCR. It runs on your machine, with no extra programs to install:

```bash
pip install "docshape[ocr]"
docshape extract scanned_invoice.pdf -s invoice     # scanned pages are detected automatically
docshape text scanned_invoice.pdf                   # see what OCR read
```

<p align="center">
  <img alt="docshape reading a scanned, image-only invoice with OCR" src="https://raw.githubusercontent.com/karthikchimalakonda-lang/docshape/main/docs/assets/ocr_demo.gif" width="760">
  <br><sub>A real run on <a href="https://github.com/karthikchimalakonda-lang/docshape/blob/main/examples/sample_scanned_invoice.pdf">examples/sample_scanned_invoice.pdf</a>, which has no text layer. Regenerate with <code>scripts/make_ocr_demo_gif.py</code>.</sub>
</p>

Quotes are checked against the OCR text, so grounding and `needs_review` work the same as for normal PDFs. See [docs/ocr.md](docs/ocr.md).

## Built-in schemas

| Name | Use for |
|---|---|
| `invoice` | Supplier invoices and bills: parties, line items, tax, totals |
| `receipt` | Point-of-sale and expense receipts |
| `resume` | CVs: contact, skills, experience, education |
| `bank_statement` | Account statements: balances and transactions |

Print any of them as JSON Schema with `docshape schemas invoice`. Copy one as a starting point for your own.

## Documentation

| Guide | What it covers |
|---|---|
| [Getting started](docs/getting-started.md) | Install, authenticate, first extraction, reading the result |
| [Python API](docs/python-api.md) | `extract`, `extract_many`, `ExtractionResult`, errors |
| [CLI](docs/cli.md) | Every command, flag and exit code |
| [Providers](docs/providers.md) | Claude, OpenAI, Ollama, custom functions, your own provider class |
| [Writing schemas](docs/schemas.md) | Schema design that gives accurate results |
| [OCR](docs/ocr.md) | Scanned PDFs, images, OCR modes, custom OCR engines |
| [Architecture](docs/architecture.md) | Pipeline internals, grounding, retry loop |
| [Troubleshooting](docs/troubleshooting.md) | Common errors and fixes |
| [Examples](examples/) | Runnable scripts |

## Limits (today)

- **OCR reads printed text well. Handwriting is unreliable.** OCR runs on the CPU, at about 5–10 seconds per page. Run `docshape text scan.pdf` to check what OCR read.
- **Grounding is text-based.** A value that the model reformats (for example `14 Nov 2026` → `2026-11-14`) is still grounded, because the check uses the *quote*, not the value.
- **Very long documents** are refused rather than silently truncated. Use `pages=` to choose what to read.

## Roadmap

- [x] Built-in OCR for scanned PDFs and images (0.2.0)
- [ ] Native PDF input for Claude (charts, handwriting)
- [ ] Chunked extraction for very long documents
- [ ] Async API
- [ ] Bounding boxes for evidence (highlight the source in the PDF)
- [ ] Hosted API and review UI

Have an idea? [Open an issue](https://github.com/karthikchimalakonda-lang/docshape/issues).

## Contributing

Contributions are welcome. Read [CONTRIBUTING.md](CONTRIBUTING.md) to set up the dev environment and run the tests (no API key needed).

## License

[MIT](LICENSE)
