# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.1.0] - 2026-12-04

### Added

- `extract()`: extract data from PDF and text documents into any Pydantic model.
- Validation retry loop: on invalid JSON or a schema error, the model sees its errors and retries.
- Evidence grounding: per-field page, quote and confidence. Quotes are verified against the document text, and wrong page numbers are corrected.
- `ExtractionResult` review signals: `confidence`, `ungrounded_fields`, `low_confidence()`, `needs_review`.
- `extract_many()`: parallel batch extraction with per-document error isolation.
- Providers: Anthropic Claude (default `claude-opus-5-5`, with server-side refusal fallback), OpenAI, Ollama, any OpenAI-compatible server, and plain functions. `register_provider()` for custom backends.
- Built-in schemas: `invoice`, `receipt`, `resume`, `bank_statement`.
- CLI: `docshape extract | text | schemas`, folder input, JSON/JSONL output, `--strict` review gate.
- `docshape.testing`: `make_text_pdf()` and `fake_llm()` for offline tests.
- Clear errors for scanned, encrypted, missing, unsupported and over-long documents.

[Unreleased]: https://github.com/karthikchimalakonda-lang/docshape/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/karthikchimalakonda-lang/docshape/releases/tag/v0.1.0
