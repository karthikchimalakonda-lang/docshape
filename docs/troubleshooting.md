# Troubleshooting

| Error / symptom | Cause | Fix |
|---|---|---|
| `has no extractable text. It looks like a scan or an image` | No text layer, OCR not installed | `pip install "docshape[ocr]"` and run again |
| `OCR found no text` | Blank page, or a very low-quality scan | Rescan at 200 DPI or more; check the page is not blank |
| `has no text layer and OCR is off` | `--ocr never` / `ocr="never"` on a scan | Use `--ocr auto` |
| Wrong text from a PDF that *has* a text layer | Broken text layer (bad export) | `--ocr always` / `ocr="always"` |
| OCR is slow | OCR runs on the CPU, about 5–10 s per page | Select pages with `--pages`; run batches with `-c` |
| `is password-protected` | Encrypted PDF | Decrypt first: `qpdf --decrypt --password=PW in.pdf out.pdf` |
| `has N characters (limit ...)` | Document too long | Pass `pages="1-10"` / `--pages 1-10`, or raise `max_chars` |
| `Anthropic authentication failed` | No credentials | `ant auth login`, or set `ANTHROPIC_API_KEY` |
| `The Anthropic provider needs the SDK` | Extra not installed | `pip install "docshape[anthropic]"` |
| `Name the model explicitly` | `openai` or `ollama` without a model | Use `openai:<model>` or `ollama:llama3.2` |
| `Could not reach the ollama server` | Ollama not running | Start Ollama; check `OLLAMA_BASE_URL` |
| `Output hit max_tokens` | Very large tables | `AnthropicProvider(max_tokens=32000)`, or fewer pages |
| `Claude declined this request` | Safety check declined | Check the document; try another model |
| `ExtractionError: no valid reply ... after 3 attempt(s)` | Model cannot satisfy the schema | Read `e.errors`; make fields optional; add descriptions; raise `max_retries`; use a stronger model |
| Many fields **ungrounded** | Model paraphrased quotes, or values are not in the text | Run `docshape text` to confirm the text exists; use a stronger model |
| Wrong values from tables | Column order lost in text extraction | Check `docshape text`; add descriptions like "Amount is the last column" |
| `unknown schema` | Typo, or wrong `file.py:Class` form | `docshape schemas` lists built-ins; use `path/to/file.py:ClassName` |

## Debug checklist

```
1. docshape text file.pdf             → Is the value in the text?          no → OCR / different pages
2. docshape schemas your_schema       → Is the schema clear and optional?  no → add descriptions
3. result.raw_output                  → What did the model actually say?
4. result.evidence[field].quote       → What did it base the value on?
5. try a stronger model               → --llm anthropic:claude-opus-5-5
```

Still stuck? [Open an issue](https://github.com/karthikchimalakonda-lang/docshape/issues/new/choose) with the `docshape text` output (redact private data), your schema and the error.
