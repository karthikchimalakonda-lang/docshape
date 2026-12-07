"""Render docs/assets/ocr_demo.gif: OCR on a scanned PDF, from a real run.

Left: pages 1 and 2 of examples/sample_scanned_invoice.pdf (images only, no
text layer), cropped to their content. Right: the output of

    docshape text examples/sample_scanned_invoice.pdf

recorded in docs/assets/ocr_demo_output.txt. Nothing is edited; the GIF only
replays it. The sweep line over the page is decoration while OCR "runs".

Usage (needs the OCR extra for page rendering):

    pip install "docshape[ocr]"
    docshape text examples/sample_scanned_invoice.pdf > docs/assets/ocr_demo_output.txt
    python scripts/make_ocr_demo_gif.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageDraw, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_demo_gif import (
    BAR,
    BAR_H,
    BG,
    CHAR_W,
    DIM,
    FG,
    FONT,
    HILITE,
    LINE_H,
    PAD,
    PROMPT,
    Line,
    prompt_line,
)

ROOT = Path(__file__).resolve().parent.parent
SCAN = ROOT / "examples" / "sample_scanned_invoice.pdf"
OUTPUT_TXT = ROOT / "docs" / "assets" / "ocr_demo_output.txt"
GIF_PATH = ROOT / "docs" / "assets" / "ocr_demo.gif"

ROWS, COLS = 27, 60
TERM_H = PAD * 2 + LINE_H * ROWS
PANEL_W = 470
COMMAND = "docshape text examples/sample_scanned_invoice.pdf"
KEY_LINES = ("Invoice Number", "Ergonomic", "Standing Desk", "USB-C", "Total Amount Due")


def load_pages() -> list[Image.Image]:
    """Render each scanned page, crop it to its content, scale to the panel."""
    pdf = pdfium.PdfDocument(SCAN.read_bytes())
    try:
        crops = []
        for i in range(len(pdf)):
            page = pdf[i].render(scale=200 / 72).to_pil().convert("RGB")
            box = ImageOps.invert(page.convert("L")).point(lambda v: 255 if v > 40 else 0).getbbox()
            if box:
                m = 40
                box = (max(box[0] - m, 0), max(box[1] - m, 0), box[2] + m, box[3] + m)
                page = page.crop(box)
            crops.append(page)
    finally:
        pdf.close()
    room = TERM_H - PAD * 2 - LINE_H * len(crops) - 12 * (len(crops) - 1)
    scale = min(PANEL_W / max(c.width for c in crops), room / sum(c.height for c in crops))
    return [c.resize((int(c.width * scale), int(c.height * scale)), Image.LANCZOS) for c in crops]


PAGES = load_pages()
LEFT_W = PAD * 2 + max(p.width for p in PAGES)
WIDTH = LEFT_W + PAD * 2 + int(CHAR_W * COLS)
HEIGHT = BAR_H + TERM_H
ACCENTS = [(255, 95, 86), (255, 189, 46), (39, 201, 63), PROMPT, HILITE, (160, 215, 170)]


def output_line(text: str) -> Line:
    if text.startswith("====="):
        return [(text, PROMPT)]
    return [(text, FG)]


def render(lines: list[Line], sweep: float | None = None, highlight: bool = False) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, WIDTH, BAR_H], fill=BAR)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        x = PAD + i * 20
        d.ellipse([x, 11, x + 12, 23], fill=c)
    title = "docshape: OCR on a scanned PDF (image only, no text layer)"
    d.text(((WIDTH - FONT.getlength(title)) / 2, 8), title, font=FONT, fill=DIM)

    top = BAR_H + PAD
    y = top
    spans_y = []
    for number, page in enumerate(PAGES, start=1):
        img.paste(page, (PAD, y))
        d.rectangle([PAD - 1, y - 1, PAD + page.width, y + page.height], outline=DIM)
        spans_y.append((y, y + page.height, page.width))
        label = f"input: scanned page {number} (image)"
        d.text(
            (PAD + (page.width - FONT.getlength(label)) / 2, y + page.height + 2),
            label,
            font=FONT,
            fill=DIM,
        )
        y += page.height + LINE_H + 12
    if sweep is not None:
        total = sum(b - a for a, b, _ in spans_y)
        pos = sweep * total
        for a, b, w in spans_y:
            if pos <= b - a:
                line_y = a + int(pos)
                d.rectangle(
                    [PAD, max(a, line_y - 8), PAD + w, min(b, line_y + 8)], fill=(160, 215, 170)
                )
                d.line([PAD, line_y, PAD + w, line_y], fill=PROMPT, width=2)
                break
            pos -= b - a

    x0 = LEFT_W + PAD
    d.line([LEFT_W, BAR_H, LEFT_W, HEIGHT], fill=BAR, width=2)
    visible = lines[-ROWS:]
    for row, spans in enumerate(visible):
        y = top + row * LINE_H
        text_all = "".join(t for t, _ in spans)
        if highlight and any(k in text_all for k in KEY_LINES):
            d.rectangle([x0 - 6, y - 2, WIDTH - PAD + 6, y + LINE_H - 3], fill=HILITE)
        x = float(x0)
        for text, color in spans:
            d.text((x, y), text, font=FONT, fill=color)
            x += FONT.getlength(text)
    return img


def build() -> tuple[list[Image.Image], list[int]]:
    frames: list[Image.Image] = []
    durations: list[int] = []

    def add(img: Image.Image, ms: int) -> None:
        frames.append(img)
        durations.append(ms)

    add(render([prompt_line("", True)]), 900)
    for i in range(0, len(COMMAND) + 1, 2):
        add(render([prompt_line(COMMAND[:i], True)]), 45)
    history = [prompt_line(COMMAND, False)]

    steps = 16
    for i in range(steps + 1):
        add(render(history, sweep=i / steps), 70)

    out = OUTPUT_TXT.read_text(encoding="utf-8").rstrip("\n").splitlines()
    for i in range(1, len(out) + 1):
        add(render(history + [output_line(t) for t in out[:i]]), 70)
    add(render(history + [output_line(t) for t in out], highlight=True), 5000)
    return frames, durations


def main() -> None:
    frames, durations = build()
    swatch = Image.new("RGB", (frames[-1].width, 60 * len(ACCENTS)), BG)
    sd = ImageDraw.Draw(swatch)
    for i, color in enumerate(ACCENTS):
        sd.rectangle([0, i * 60, swatch.width, i * 60 + 59], fill=color)
    source = Image.new("RGB", (frames[-1].width, frames[-1].height + swatch.height))
    source.paste(frames[-1], (0, 0))
    source.paste(swatch, (0, frames[-1].height))
    palette = source.quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    quantized = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    quantized[0].save(
        GIF_PATH,
        save_all=True,
        append_images=quantized[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    size_kb = GIF_PATH.stat().st_size / 1024
    print(f"wrote {GIF_PATH.relative_to(ROOT)}: {len(frames)} frames, {size_kb:.0f} KiB")


if __name__ == "__main__":
    main()
