# CLI reference

```
docshape [--version] COMMAND ...
```

| Command | Purpose |
|---|---|
| `extract` | Extract structured data from files or folders |
| `text` | Print the text docshape reads, page by page |
| `schemas` | List built-in schemas, or print one as JSON Schema |

You can also run `python -m docshape ...`.

## `docshape extract`

```
docshape extract INPUT [INPUT ...] -s SCHEMA [options]
```

| Option | Default | Meaning |
|---|---|---|
| `INPUT` | — | Files or folders. Folders are searched recursively for supported files. |
| `-s, --schema` | required | `invoice`, `receipt`, `resume`, `bank_statement`, `module:Class`, or `file.py:Class` |
| `--llm` | `$DOCSHAPE_LLM` or `anthropic:claude-opus-5-5` | `provider:model` |
| `-p, --pages` | all | Pages to read, for example `1-3,5` or `4-` |
| `--ocr` | `auto` | `auto`: OCR scanned pages and images. `always`: OCR every page. `never`: off. Needs `docshape[ocr]`. |
| `-i, --instructions` | — | Extra guidance for the model |
| `--retries` | `2` | Retries on invalid output |
| `-c, --concurrency` | `4` | Documents processed in parallel |
| `-o, --output` | stdout | One input: a file path. Many inputs: a folder (`<name>.json` per input) |
| `--data-only` | off | Write only the `data` object, without evidence and meta |
| `--strict` | off | Exit with code 3 if any result needs review |

### Output rules

| Inputs | `-o` | Result |
|---|---|---|
| 1 | not set | Pretty JSON on stdout |
| 1 | file | Pretty JSON in that file |
| many | not set | One JSON object per line (JSONL) on stdout |
| many | folder | One `<stem>.json` per input; a status line per file on stderr |

Status and errors always go to **stderr**, so stdout stays clean for pipes:

```bash
docshape extract ./inbox -s invoice | jq '.data.total'
```

### Exit codes

| Code | Meaning |
|---|---|
| `0` | All documents extracted |
| `1` | At least one document failed, or a configuration error |
| `2` | Usage error (no command, no inputs) |
| `3` | `--strict` and at least one result needs review |

### Examples

```bash
# Cheaper model for a large batch, results to a folder
docshape extract ./receipts -s receipt --llm anthropic:claude-haiku-5-5 -c 8 -o ./out

# Local model, first page only, extra guidance
docshape extract cv.pdf -s resume --llm ollama:llama3.2 -p 1 -i "Skills are in the sidebar."

# Folder of phone photos and scans (needs docshape[ocr])
docshape extract ./receipts -s receipt -o ./out

# PDF whose text layer is garbage: ignore it and OCR every page
docshape extract bad-export.pdf -s invoice --ocr always

# CI gate: fail the pipeline if anything is unverified
docshape extract ./statements -s bank_statement -o ./out --strict
```

## `docshape text`

```
docshape text INPUT [-p PAGES] [--ocr auto|always|never]
```

Prints each page under a `===== page N =====` header. Pages read by OCR show `===== page N (OCR) =====`. Use it to debug poor extractions: if the value is not in this output, the model cannot see it.

## `docshape schemas`

```
docshape schemas            # list built-in schemas
docshape schemas invoice    # print the JSON Schema
docshape schemas file.py:MyModel
```
