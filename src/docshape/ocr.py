"""OCR for scanned PDFs and images.

Optional. Install with ``pip install "docshape[ocr]"``. This adds RapidOCR
(ONNX models shipped inside the wheel, no system binaries) and pypdfium2 (to
render PDF pages to images). OCR runs locally; no image leaves the machine.

:func:`docshape.load_document` calls this module. Most users never import it.
Pass ``ocr_engine=`` to use a different OCR backend: any callable that takes a
Pillow image and returns the page text.
"""

from __future__ import annotations

import importlib.util
import io
import itertools
import threading
from collections.abc import Callable, Iterable, Sequence
from typing import Any, Literal

from .errors import DocumentLoadError

OCRMode = Literal["auto", "always", "never"]
"""When to OCR a page.

``"auto"``: pages with (almost) no text layer, if OCR is installed.
``"always"``: every page; use when the text layer is garbled.
``"never"``: never.
"""

OCREngine = Callable[[Any], str]
"""A callable that takes a Pillow image and returns its text."""

OCR_MODES: tuple[OCRMode, ...] = ("auto", "always", "never")
IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp"}
INSTALL_HINT = 'pip install "docshape[ocr]"'

MIN_TEXT_CHARS = 20
"""A page with fewer non-space characters than this is treated as scanned."""

RENDER_DPI = 200
"""PDF pages are rendered at this resolution before OCR."""

_IMAGE_MAGIC = (b"\x89PNG", b"\xff\xd8\xff", b"II*\x00", b"MM\x00*", b"BM", b"RIFF")


def ocr_available() -> bool:
    """``True`` if the default OCR engine and the PDF renderer are installed."""
    return all(importlib.util.find_spec(m) is not None for m in ("rapidocr", "pypdfium2"))


def looks_like_image(data: bytes) -> bool:
    """``True`` if ``data`` starts with a PNG, JPEG, TIFF, BMP or WebP signature."""
    if data[:4] == b"RIFF":
        return data[8:12] == b"WEBP"
    return data.startswith(_IMAGE_MAGIC)


def needs_ocr(text: str) -> bool:
    """``True`` if a page has too little text to be a real text layer."""
    return sum(not c.isspace() for c in text) < MIN_TEXT_CHARS


def check_mode(mode: str) -> OCRMode:
    if mode not in OCR_MODES:
        raise ValueError(f"ocr must be one of {', '.join(OCR_MODES)}; got {mode!r}")
    return mode


def layout_lines(items: Iterable[tuple[Sequence[Sequence[float]], str]]) -> str:
    """Rebuild reading order from OCR boxes.

    ``items`` holds ``(box, text)`` pairs, where ``box`` is a list of corner
    points. Boxes whose vertical centres are close form one line; each line is
    read left to right. A wide gap becomes three spaces, so table columns stay
    apart.
    """
    words = []
    for box, text in items:
        if not text.strip():
            continue
        xs = [float(p[0]) for p in box]
        ys = [float(p[1]) for p in box]
        words.append((min(xs), max(xs), min(ys), max(ys), text.strip()))
    words.sort(key=lambda w: (w[2] + w[3]) / 2)

    lines: list[list[tuple[float, float, float, float, str]]] = []
    for word in words:
        centre, height = (word[2] + word[3]) / 2, word[3] - word[2]
        if lines:
            last = lines[-1]
            last_centre = sum((w[2] + w[3]) / 2 for w in last) / len(last)
            last_height = min(w[3] - w[2] for w in last)
            if abs(centre - last_centre) <= 0.5 * max(min(height, last_height), 1.0):
                last.append(word)
                continue
        lines.append([word])

    out = []
    for line in lines:
        line.sort(key=lambda w: w[0])
        text = line[0][4]
        for prev, cur in itertools.pairwise(line):
            char_width = (prev[1] - prev[0]) / max(len(prev[4]), 1)
            gap = cur[0] - prev[1]
            text += ("   " if gap > 2 * char_width else " ") + cur[4]
        out.append(text)
    return "\n".join(out)


class RapidOCREngine:
    """The default engine: RapidOCR on ONNX Runtime, run locally.

    The models load on first use (a few seconds) and are reused. Calls are
    serialised with a lock, so one engine is safe to share across threads.
    """

    name = "rapidocr"

    def __init__(self) -> None:
        self._engine: Any = None
        self._lock = threading.Lock()

    def __call__(self, image: Any) -> str:
        with self._lock:
            if self._engine is None:
                self._engine = self._load()
            result = self._engine(image)
        boxes = getattr(result, "boxes", None)
        texts = getattr(result, "txts", None)
        if boxes is None or texts is None:
            return ""
        return layout_lines(zip(boxes, texts, strict=False))

    @staticmethod
    def _load() -> Any:
        try:
            from rapidocr import RapidOCR
        except ImportError as exc:
            raise DocumentLoadError(f"OCR needs the optional extra: {INSTALL_HINT}") from exc
        return RapidOCR(params={"Global.log_level": "error"})


_default_engine: RapidOCREngine | None = None
_default_lock = threading.Lock()


def default_engine() -> RapidOCREngine:
    """The shared :class:`RapidOCREngine` instance."""
    global _default_engine
    with _default_lock:
        if _default_engine is None:
            _default_engine = RapidOCREngine()
        return _default_engine


def render_pdf_pages(data: bytes, numbers: Iterable[int], dpi: int = RENDER_DPI) -> dict[int, Any]:
    """Render the given 1-based PDF pages to Pillow images."""
    try:
        import pypdfium2 as pdfium
    except ImportError as exc:
        raise DocumentLoadError(
            f"OCR of PDF pages needs the optional extra: {INSTALL_HINT}"
        ) from exc
    pdf = pdfium.PdfDocument(data)
    try:
        images = {}
        for number in numbers:
            page = pdf[number - 1]
            try:
                images[number] = page.render(scale=dpi / 72).to_pil().convert("RGB")
            finally:
                page.close()
        return images
    finally:
        pdf.close()


def open_images(data: bytes, name: str) -> list[Any]:
    """Open an image file. Every frame of a multi-page TIFF becomes a page."""
    try:
        from PIL import Image, ImageSequence
    except ImportError as exc:
        raise DocumentLoadError(f"{name!r} is an image; OCR needs: {INSTALL_HINT}") from exc
    try:
        with Image.open(io.BytesIO(data)) as img:
            return [frame.convert("RGB") for frame in ImageSequence.Iterator(img)]
    except (OSError, ValueError) as exc:
        raise DocumentLoadError(f"could not read image {name!r}: {exc}") from exc
