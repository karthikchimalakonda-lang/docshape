"""Command-line interface: ``docshape extract | text | schemas``."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from ._version import __version__
from .document import SUPPORTED_SUFFIXES, load_document
from .errors import DocShapeError
from .extract import extract_many
from .ocr import OCR_MODES
from .schemas import BUILTIN_SCHEMAS, resolve_schema

EXIT_OK, EXIT_ERROR, EXIT_USAGE, EXIT_REVIEW = 0, 1, 2, 3

OCR_HELP = (
    "auto: OCR scanned pages and images (needs docshape[ocr]); "
    "always: OCR every page; never: off (default: auto)"
)

EPILOG = """\
examples:
  docshape extract invoice.pdf --schema invoice
  docshape extract invoice.pdf -s invoice --llm anthropic:claude-haiku-5-5 -o out.json
  docshape extract ./inbox -s myschemas.py:PurchaseOrder -o ./out
  docshape extract scan.pdf -s receipt --llm ollama:llama3.2 --pages 1
  docshape extract receipt_photo.jpg -s receipt          # OCR: pip install "docshape[ocr]"
  docshape text invoice.pdf --pages 1-2
  docshape schemas invoice
"""


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="docshape",
        description="Extract validated, typed JSON from PDFs and documents with any LLM.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--version", action="version", version=f"docshape {__version__}")
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    ex = sub.add_parser("extract", help="extract structured data from documents")
    ex.add_argument(
        "inputs", nargs="+", help="files or folders (PDF, PNG, JPG, TIFF, TXT, MD, HTML, ...)"
    )
    ex.add_argument(
        "-s",
        "--schema",
        required=True,
        help="built-in name (invoice, receipt, resume, bank_statement), "
        "'module:Class' or 'file.py:Class'",
    )
    ex.add_argument(
        "--llm",
        default=None,
        help="provider:model, for example anthropic:claude-opus-5-5, openai:<model>, "
        "ollama:llama3.2 (default: $DOCSHAPE_LLM or anthropic:claude-opus-5-5)",
    )
    ex.add_argument("-p", "--pages", help="pages to read, for example 1-3,5")
    ex.add_argument("--ocr", choices=OCR_MODES, default="auto", help=OCR_HELP)
    ex.add_argument("-i", "--instructions", help="extra guidance for the model")
    ex.add_argument("--retries", type=int, default=2, help="retries on invalid output (default 2)")
    ex.add_argument("-c", "--concurrency", type=int, default=4, help="parallel documents")
    ex.add_argument(
        "-o",
        "--output",
        help="output file (one input) or folder (many inputs). Default: stdout",
    )
    ex.add_argument("--data-only", action="store_true", help="print only the data object")
    ex.add_argument(
        "--strict",
        action="store_true",
        help=f"exit {EXIT_REVIEW} if any result needs review (ungrounded or low confidence)",
    )

    tx = sub.add_parser("text", help="print the text docshape sees, page by page")
    tx.add_argument("input")
    tx.add_argument("-p", "--pages")
    tx.add_argument("--ocr", choices=OCR_MODES, default="auto", help=OCR_HELP)

    sc = sub.add_parser("schemas", help="list built-in schemas or print one as JSON Schema")
    sc.add_argument("name", nargs="?")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if args.command == "extract":
            return _cmd_extract(args)
        if args.command == "text":
            return _cmd_text(args)
        if args.command == "schemas":
            return _cmd_schemas(args)
        parser.print_help()
        return EXIT_USAGE
    except DocShapeError as exc:
        _err(f"error: {exc}")
        return EXIT_ERROR
    except KeyboardInterrupt:  # pragma: no cover
        return 130


def _expand_inputs(inputs: Sequence[str]) -> list[Path]:
    files: list[Path] = []
    for raw in inputs:
        path = Path(raw)
        if path.is_dir():
            found = sorted(
                p for p in path.rglob("*") if p.is_file() and p.suffix.lower() in SUPPORTED_SUFFIXES
            )
            if not found:
                _err(f"warning: no supported files in {path}")
            files.extend(found)
        else:
            files.append(path)
    return files


def _cmd_extract(args: argparse.Namespace) -> int:
    schema = resolve_schema(args.schema)
    files = _expand_inputs(args.inputs)
    if not files:
        _err("error: no input files")
        return EXIT_USAGE

    items = extract_many(
        files,
        schema,
        llm=args.llm,
        concurrency=args.concurrency,
        pages=args.pages,
        ocr=args.ocr,
        instructions=args.instructions,
        max_retries=args.retries,
    )

    single = len(files) == 1
    out = Path(args.output) if args.output else None
    if out and not single:
        out.mkdir(parents=True, exist_ok=True)

    failed = review = 0
    for path, item in zip(files, items, strict=True):
        if item.error is not None or item.result is None:
            failed += 1
            _err(f"FAIL {path}: {item.error}")
            continue
        result = item.result
        payload = result.data.model_dump(mode="json") if args.data_only else result.to_dict()
        if result.needs_review:
            review += 1
        status = "REVIEW" if result.needs_review else "OK"
        if not single or out:
            conf = result.confidence if result.confidence is not None else "n/a"
            _err(f"{status:6} {path}  confidence={conf}  attempts={result.attempts}")

        if out is None:
            text = json.dumps(payload, indent=None if not single else 2, ensure_ascii=False)
            print(text)
        else:
            target = out if single else out / f"{path.stem}.json"
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")

    if not single:
        _err(f"done: {len(files) - failed} ok, {failed} failed, {review} need review")
    if failed:
        return EXIT_ERROR
    if args.strict and review:
        return EXIT_REVIEW
    return EXIT_OK


def _cmd_text(args: argparse.Namespace) -> int:
    doc = load_document(args.input, pages=args.pages, ocr=args.ocr)
    for page in doc.pages:
        source = " (OCR)" if page.number in doc.ocr_pages else ""
        print(f"===== page {page.number}{source} =====")
        print(page.text)
    return EXIT_OK


def _cmd_schemas(args: argparse.Namespace) -> int:
    if args.name:
        model = resolve_schema(args.name)
        print(json.dumps(model.model_json_schema(), indent=2))
        return EXIT_OK
    for name, model in sorted(BUILTIN_SCHEMAS.items()):
        doc = (model.__doc__ or "").strip().splitlines()[0] if model.__doc__ else ""
        print(f"{name:16} {doc}")
    return EXIT_OK


def _err(message: str) -> None:
    print(message, file=sys.stderr)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
