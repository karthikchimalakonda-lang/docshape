# Contributing to docshape

Thank you for helping. This guide gets you from clone to merged pull request.

## Set up

```bash
git clone https://github.com/karthikchimalakonda-lang/docshape.git
cd docshape
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e ".[dev]"
```

## Check your change

The test suite runs offline. It needs **no API key**: it uses `docshape.testing.fake_llm` and generated PDFs.

```bash
pytest                    # tests
ruff check .              # lint
ruff format .             # format
mypy                      # strict type check
```

CI runs the same commands on Python 3.10–3.13, on Linux, macOS and Windows.

## Workflow

1. Open an issue first for anything larger than a small fix, so we agree on the approach.
2. Create a branch: `feat/short-name`, `fix/short-name` or `docs/short-name`.
3. Add or update tests for every behavior change.
4. Update the docs in `docs/` and the `Unreleased` section of `CHANGELOG.md`.
5. Open a pull request and fill in the template.

## Commit messages

Use [Conventional Commits](https://www.conventionalcommits.org):

```
<type>(<scope>): <summary in imperative mood, max 72 chars>

<body: what changed and why, wrapped at 72 chars>
```

| Type | Use for |
|---|---|
| `feat` | New user-facing capability |
| `fix` | Bug fix |
| `docs` | Documentation only |
| `test` | Tests only |
| `refactor` | Code change with no behavior change |
| `perf` | Performance |
| `ci` / `build` / `chore` | Pipeline, packaging, housekeeping |

Example: `feat(providers): add Azure OpenAI provider`

## Adding a provider

1. Create `src/docshape/providers/<name>.py` with a class that has `name`, `model` and `complete(system, prompt) -> LLMResponse`.
2. Import the SDK lazily inside the class, and raise `ProviderError` with an install hint if it is missing.
3. Map SDK errors to `ProviderError` with a clear fix in the message.
4. Register it in `providers/__init__.py` and add an optional extra in `pyproject.toml`.
5. Test it with a fake client object (see `tests/test_providers.py`). Tests must not call the network.

## Adding a built-in schema

Add the model to `schemas/builtin.py`, register it in `BUILTIN_SCHEMAS`, and keep every field optional: `tests/test_schemas.py` checks that each built-in accepts `{}`.

## Code of conduct

This project follows the [Code of Conduct](CODE_OF_CONDUCT.md).
