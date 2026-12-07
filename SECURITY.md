# Security policy

## Supported versions

Security fixes go into the latest released minor version.

## Report a vulnerability

Do **not** open a public issue. Use GitHub's private reporting:
**Security → Report a vulnerability** on this repository.

Include the affected version, steps to reproduce, and the impact. You will get a reply within 7 days.

## Data handling

- docshape sends document text to the LLM provider you configure. Review that provider's data policy before you process sensitive documents.
- For documents that must not leave your network, use a local model (`ollama:<model>`) or your own provider function.
- docshape stores nothing and sends no telemetry.
- `schema="file.py:Class"` and `module:Class` **execute that Python file**. Load schemas only from code you trust.
