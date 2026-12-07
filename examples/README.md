# Examples

| Script | Shows | Needs API access |
|---|---|---|
| [01_quickstart.py](01_quickstart.py) | Built-in `invoice` schema, reading the result | Claude |
| [02_custom_schema.py](02_custom_schema.py) | Your own schema with a business-rule validator | Claude |
| [03_batch_folder.py](03_batch_folder.py) | Parallel batch over a folder, one JSON per file | Claude |
| [04_local_ollama.py](04_local_ollama.py) | Fully local extraction with Ollama | No (local Ollama) |
| [05_review_queue.py](05_review_queue.py) | Auto-approve vs. human review routing | Claude |
| [06_custom_provider.py](06_custom_provider.py) | Plug in any LLM function | **No** (runs offline) |
| [07_scanned_document.py](07_scanned_document.py) | Scanned PDF with built-in OCR | Claude (the OCR step runs offline) |

`sample_invoice.pdf` is a fictional two-page invoice. `sample_scanned_invoice.pdf` is the same invoice as images only, like a scan. Regenerate both with `python examples/make_sample_invoice.py`.

Run from the repository root:

```bash
pip install -e ".[all]"
python examples/06_custom_provider.py     # works with no account
ant auth login                            # or set ANTHROPIC_API_KEY
python examples/01_quickstart.py
```
