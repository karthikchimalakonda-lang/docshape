"""The extraction pipeline: load -> prompt -> LLM -> parse -> validate -> ground."""

from __future__ import annotations

import json
import re
import time
from collections.abc import Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from typing import Any, TypeVar, overload

from pydantic import BaseModel, ValidationError

from .document import Document, Source, load_document
from .errors import DocShapeError, DocumentLoadError, ExtractionError
from .ocr import OCREngine, OCRMode
from .prompt import SYSTEM_PROMPT, build_prompt, build_retry_prompt
from .providers import LLMSpec, Provider, get_provider
from .result import ExtractionResult, FieldEvidence
from .schemas import resolve_schema

T = TypeVar("T", bound=BaseModel)

DEFAULT_MAX_CHARS = 600_000
_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL | re.IGNORECASE)
_SPACE = re.compile(r"\s+")


@overload
def extract(
    source: Source,
    schema: type[T],
    *,
    llm: LLMSpec = ...,
    pages: str | Sequence[int] | None = ...,
    instructions: str | None = ...,
    max_retries: int = ...,
    max_chars: int = ...,
    ocr: OCRMode = ...,
    ocr_engine: OCREngine | None = ...,
) -> ExtractionResult[T]: ...


@overload
def extract(
    source: Source,
    schema: str,
    *,
    llm: LLMSpec = ...,
    pages: str | Sequence[int] | None = ...,
    instructions: str | None = ...,
    max_retries: int = ...,
    max_chars: int = ...,
    ocr: OCRMode = ...,
    ocr_engine: OCREngine | None = ...,
) -> ExtractionResult[Any]: ...


def extract(
    source: Source,
    schema: type[T] | str,
    *,
    llm: LLMSpec = None,
    pages: str | Sequence[int] | None = None,
    instructions: str | None = None,
    max_retries: int = 2,
    max_chars: int = DEFAULT_MAX_CHARS,
    ocr: OCRMode = "auto",
    ocr_engine: OCREngine | None = None,
) -> ExtractionResult[Any]:
    """Extract validated, typed data from a document.

    Args:
        source: Path to a PDF or text file, raw bytes, or a ``Document``.
        schema: A Pydantic model class, or a built-in schema name such as
            ``"invoice"``.
        llm: ``"provider:model"`` string (``"anthropic:claude-opus-5-5"``,
            ``"openai:<model>"``, ``"ollama:llama3.2"``), a Provider, or a
            function ``fn(system, prompt) -> str``. Defaults to the
            ``DOCSHAPE_LLM`` environment variable, then Claude Opus 5.5.
        pages: Pages to read, for example ``"1-3"`` or ``[1, 2]``.
        instructions: Extra guidance for the model, in plain language.
        max_retries: Extra attempts when the reply is invalid. Each retry
            shows the model its validation errors.
        max_chars: Refuse documents longer than this many characters, instead
            of sending a truncated document. Use ``pages`` to narrow the input.
        ocr: ``"auto"`` OCRs scanned pages and images when ``docshape[ocr]``
            is installed; ``"always"`` OCRs every page; ``"never"`` turns OCR off.
        ocr_engine: A custom OCR callable (Pillow image -> text).

    Returns:
        An :class:`ExtractionResult` whose ``data`` is an instance of ``schema``.

    Raises:
        DocumentLoadError: The document cannot be read or is too long.
        ProviderError: The LLM call failed.
        ExtractionError: No valid reply after all retries.
    """
    started = time.perf_counter()
    model_cls = resolve_schema(schema)
    doc = load_document(source, pages=pages, ocr=ocr, ocr_engine=ocr_engine)
    size = sum(len(p.text) for p in doc.pages)
    if size > max_chars:
        raise DocumentLoadError(
            f"{doc.name!r} has {size:,} characters (limit {max_chars:,}). "
            "Pass pages='1-10' to narrow the input, or raise max_chars."
        )
    provider = get_provider(llm)

    base_prompt = build_prompt(doc, model_cls.model_json_schema(), instructions)
    prompt = base_prompt
    raw = ""
    problems: list[dict[str, Any]] = []
    in_tokens = out_tokens = 0

    attempts = max(0, max_retries) + 1
    for attempt in range(1, attempts + 1):
        response = provider.complete(SYSTEM_PROMPT, prompt)
        raw = response.text
        in_tokens += response.input_tokens
        out_tokens += response.output_tokens
        try:
            payload = parse_json_object(raw)
            data_obj, evidence_obj = split_envelope(payload)
            data = model_cls.model_validate(data_obj)
        except _ReplyProblem as exc:
            problems = exc.problems
        except ValidationError as exc:
            problems = _simplify_errors(exc)
        else:
            evidence = ground_evidence(evidence_obj, data, doc)
            return ExtractionResult(
                data=data,
                evidence=evidence,
                document=doc.name,
                pages=[p.number for p in doc.pages],
                ocr_pages=list(doc.ocr_pages),
                provider=provider.name,
                model=response.model or provider.model,
                attempts=attempt,
                input_tokens=in_tokens,
                output_tokens=out_tokens,
                elapsed_seconds=time.perf_counter() - started,
                raw_output=raw,
            )
        prompt = build_retry_prompt(base_prompt, raw, _format_problems(problems))

    raise ExtractionError(
        f"no valid reply for {doc.name!r} after {attempts} attempt(s): "
        f"{_format_problems(problems)}",
        raw_output=raw,
        errors=problems,
        attempts=attempts,
    )


@dataclass
class BatchItem:
    """One entry of :func:`extract_many` output: a result or an error."""

    source: str
    result: ExtractionResult[Any] | None = None
    error: DocShapeError | None = None

    @property
    def ok(self) -> bool:
        return self.error is None


def extract_many(
    sources: Iterable[Source],
    schema: type[BaseModel] | str,
    *,
    llm: LLMSpec = None,
    concurrency: int = 4,
    **kwargs: Any,
) -> list[BatchItem]:
    """Run :func:`extract` over many documents in parallel threads.

    One failed document does not stop the batch: its ``BatchItem.error`` is set.
    Results keep the input order. Extra keyword arguments go to ``extract``.
    """
    items = list(sources)
    provider: Provider = get_provider(llm)  # build once, share across threads

    def run(src: Source) -> BatchItem:
        label = src.name if isinstance(src, Document) else str(src)[:200]
        try:
            return BatchItem(source=label, result=extract(src, schema, llm=provider, **kwargs))
        except DocShapeError as exc:
            return BatchItem(source=label, error=exc)

    with ThreadPoolExecutor(max_workers=max(1, concurrency)) as pool:
        return list(pool.map(run, items))


# --------------------------------------------------------------------------- #
# Parsing and grounding helpers (public for testing and advanced use).
# --------------------------------------------------------------------------- #


class _ReplyProblem(Exception):
    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.problems = [{"loc": [], "msg": message}]


def parse_json_object(text: str) -> dict[str, Any]:
    """Parse a JSON object from model text, tolerating code fences and chatter."""
    candidate = text.strip()
    fenced = _FENCE.match(candidate)
    if fenced:
        candidate = fenced.group(1)
    try:
        value = json.loads(candidate)
    except json.JSONDecodeError:
        start, end = candidate.find("{"), candidate.rfind("}")
        if start == -1 or end <= start:
            raise _ReplyProblem("reply is not JSON") from None
        try:
            value = json.loads(candidate[start : end + 1])
        except json.JSONDecodeError as exc:
            raise _ReplyProblem(f"reply is not valid JSON: {exc.msg}") from None
    if not isinstance(value, dict):
        raise _ReplyProblem("reply must be a JSON object")
    return value


def split_envelope(payload: dict[str, Any]) -> tuple[Any, dict[str, Any]]:
    """Split ``{"data": ..., "evidence": ...}``.

    Small local models sometimes return the data object alone. Accept that and
    treat it as data with no evidence.
    """
    if "data" in payload and isinstance(payload["data"], dict):
        evidence = payload.get("evidence")
        return payload["data"], evidence if isinstance(evidence, dict) else {}
    return payload, {}


def _normalize(text: str) -> str:
    # Whitespace is dropped, not collapsed: OCR often loses or adds spaces
    # ("Date:14Nov 2026"), and a quote must still match its source.
    return _SPACE.sub("", text).casefold()


def ground_evidence(
    evidence: dict[str, Any], data: BaseModel, doc: Document
) -> dict[str, FieldEvidence]:
    """Check each quote against the document text.

    A quote is grounded when it appears on the cited page, or on any page (the
    page number is then corrected). Matching ignores case and whitespace.
    Fields with a value but no evidence are reported as ungrounded.
    """
    page_text = {p.number: _normalize(p.text) for p in doc.pages}
    dumped = data.model_dump()
    result: dict[str, FieldEvidence] = {}

    for name in type(data).model_fields:
        value = dumped.get(name)
        if value is None or value == [] or value == {}:
            continue
        raw = evidence.get(name)
        entry: dict[str, Any] = raw if isinstance(raw, dict) else {}
        quote = str(entry.get("quote") or "").strip()
        page = _as_int(entry.get("page"))
        confidence = _as_confidence(entry.get("confidence"))

        grounded = False
        needle = _normalize(quote)
        if needle:
            if page in page_text and needle in page_text[page]:
                grounded = True
            else:
                for number, text in page_text.items():
                    if needle in text:
                        page, grounded = number, True
                        break
        result[name] = FieldEvidence(
            field=name, page=page, quote=quote, confidence=confidence, grounded=grounded
        )
    return result


def _as_int(value: Any) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _as_confidence(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return min(1.0, max(0.0, number))


def _simplify_errors(exc: ValidationError) -> list[dict[str, Any]]:
    return [
        {"loc": [str(part) for part in err["loc"]], "msg": err["msg"]}
        for err in exc.errors(include_url=False)
    ]


def _format_problems(problems: list[dict[str, Any]]) -> str:
    lines = []
    for p in problems[:20]:
        where = ".".join(p.get("loc") or []) or "(reply)"
        lines.append(f"- {where}: {p.get('msg')}")
    return "\n".join(lines) or "- unknown problem"
