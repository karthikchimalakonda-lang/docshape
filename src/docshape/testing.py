"""Helpers for testing code that uses docshape, without network calls.

Example::

    from docshape.testing import fake_llm, fake_ocr, make_scan, make_text_pdf

    pdf = make_text_pdf(["Invoice INV-1", "Total: 42.00"])
    llm = fake_llm({"data": {"total": 42.0}, "evidence": {}})
"""

from __future__ import annotations

import io
import json
from collections.abc import Callable, Sequence
from typing import Any


def make_text_pdf(pages: Sequence[str]) -> bytes:
    """Build a minimal, valid PDF with one text page per string.

    Each line of a page string becomes one line of Helvetica text. The output
    has a correct cross-reference table, so any PDF reader can open it.
    """
    objects: list[bytes] = []

    def add(obj: bytes) -> int:
        objects.append(obj)
        return len(objects)

    font_id = add(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    pages_id = len(objects) + 1 + 2 * len(pages)  # reserved: placed after page objects
    page_ids: list[int] = []
    for text in pages:
        lines = []
        for i, line in enumerate(text.splitlines() or [""]):
            safe = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            lines.append(f"BT /F1 11 Tf 50 {780 - i * 16} Td ({safe}) Tj ET")
        stream = "\n".join(lines).encode("latin-1", errors="replace")
        content_id = add(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
        page_ids.append(
            add(
                b"<< /Type /Page /Parent %d 0 R /MediaBox [0 0 612 792] "
                b"/Resources << /Font << /F1 %d 0 R >> >> /Contents %d 0 R >>"
                % (pages_id, font_id, content_id)
            )
        )
    kids = b" ".join(b"%d 0 R" % pid for pid in page_ids)
    actual_pages_id = add(b"<< /Type /Pages /Kids [%s] /Count %d >>" % (kids, len(page_ids)))
    assert actual_pages_id == pages_id
    catalog_id = add(b"<< /Type /Catalog /Pages %d 0 R >>" % pages_id)

    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (number, body)
    xref_at = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objects) + 1)
    for off in offsets:
        out += b"%010d 00000 n \n" % off
    out += b"trailer\n<< /Size %d /Root %d 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (
        len(objects) + 1,
        catalog_id,
        xref_at,
    )
    return bytes(out)


def make_scan(pages: Sequence[str], fmt: str = "PDF") -> bytes:
    """Build an image-only document: each string is drawn as a picture of text.

    The result has no text layer, like a scanned page or a phone photo, so it
    exercises the OCR path. ``fmt`` is a Pillow format: ``"PDF"`` (one page
    per string), ``"TIFF"`` (one frame per string), or a single-image format
    such as ``"PNG"`` or ``"JPEG"`` (first string only). Needs Pillow.
    """
    try:
        from PIL import Image, ImageDraw, ImageFont
    except ImportError as exc:  # pragma: no cover
        raise ImportError('make_scan needs Pillow: pip install "docshape[ocr]"') from exc

    font = ImageFont.load_default(size=34)
    images = []
    for text in pages:
        img = Image.new("RGB", (1275, 1650), "white")
        draw = ImageDraw.Draw(img)
        for i, line in enumerate(text.splitlines()):
            draw.text((90, 110 + i * 56), line, fill="black", font=font)
        images.append(img)
    out = io.BytesIO()
    if fmt.upper() not in ("PDF", "TIFF"):
        images[0].save(out, format=fmt.upper())
    else:
        images[0].save(
            out, format=fmt.upper(), save_all=True, append_images=images[1:], resolution=150
        )
    return out.getvalue()


def fake_ocr(*texts: str) -> Callable[[Any], str]:
    """Return an OCR engine that returns the given texts in call order.

    The last text repeats when the list runs out. The callable records each
    image it receives in ``.images``.
    """
    if not texts:
        raise ValueError("fake_ocr needs at least one text")
    images: list[Any] = []

    def _ocr(image: Any) -> str:
        images.append(image)
        return texts[min(len(images) - 1, len(texts) - 1)]

    _ocr.images = images  # type: ignore[attr-defined]
    return _ocr


def fake_llm(*responses: dict[str, Any] | str) -> Callable[[str, str], str]:
    """Return an LLM callable that replies with the given responses in order.

    Dicts are serialized to JSON. The last response repeats when the list runs
    out. The callable records each ``(system, prompt)`` pair in ``.calls``.
    """
    if not responses:
        raise ValueError("fake_llm needs at least one response")
    queue: list[str] = [r if isinstance(r, str) else json.dumps(r) for r in responses]
    calls: list[tuple[str, str]] = []

    def _llm(system: str, prompt: str) -> str:
        calls.append((system, prompt))
        index = min(len(calls) - 1, len(queue) - 1)
        return queue[index]

    _llm.calls = calls  # type: ignore[attr-defined]
    return _llm
