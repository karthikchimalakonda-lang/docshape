"""Render docs/assets/demo.gif from a real recorded docshape run.

The output shown is docs/assets/demo_output.json, captured from:

    docshape extract examples/sample_invoice.pdf -s invoice

with claude-opus-5-5. Nothing is generated or edited; the GIF only replays it.

Usage (needs Pillow, which is not a docshape dependency):

    pip install pillow
    python scripts/make_demo_gif.py
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUTPUT_JSON = ROOT / "docs" / "assets" / "demo_output.json"
GIF_PATH = ROOT / "docs" / "assets" / "demo.gif"

COLS, ROWS = 92, 26
FONT_SIZE = 16
LINE_H = 21
PAD = 18
BAR_H = 34

BG = (13, 17, 23)
BAR = (22, 27, 34)
FG = (201, 209, 217)
DIM = (110, 118, 129)
PROMPT = (63, 185, 80)
KEY = (121, 192, 255)
STR = (165, 214, 255)
NUM = (255, 166, 87)
LIT = (210, 168, 255)
HILITE = (35, 60, 40)

FONT_CANDIDATES = [
    "C:/Windows/Fonts/consola.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
]

TOKEN = re.compile(
    r'(?P<key>"(?:[^"\\]|\\.)*")(?=\s*:)'
    r'|(?P<str>"(?:[^"\\]|\\.)*")'
    r"|(?P<num>-?\d+(?:\.\d+)?)"
    r"|(?P<lit>\btrue\b|\bfalse\b|\bnull\b)"
)


def load_font() -> ImageFont.FreeTypeFont:
    for path in FONT_CANDIDATES:
        if Path(path).exists():
            return ImageFont.truetype(path, FONT_SIZE)
    sys.exit("No monospace font found; add one to FONT_CANDIDATES.")


FONT = load_font()
CHAR_W = FONT.getlength("M")
WIDTH = int(PAD * 2 + CHAR_W * COLS)
HEIGHT = BAR_H + PAD * 2 + LINE_H * ROWS

Line = list[tuple[str, tuple[int, int, int]]]


def json_line(text: str) -> Line:
    spans: Line = []
    pos = 0
    for m in TOKEN.finditer(text):
        if m.start() > pos:
            spans.append((text[pos : m.start()], DIM))
        color = {"key": KEY, "str": STR, "num": NUM, "lit": LIT}[m.lastgroup or "str"]
        spans.append((m.group(), color))
        pos = m.end()
    if pos < len(text):
        spans.append((text[pos:], DIM))
    return spans


def prompt_line(typed: str, cursor: bool) -> Line:
    return [("$ ", PROMPT), (typed + ("█" if cursor else ""), FG)]


def render(lines: list[Line], highlight: set[int] | None = None) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, WIDTH, BAR_H], fill=BAR)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        x = PAD + i * 20
        d.ellipse([x, 11, x + 12, 23], fill=c)
    title = "docshape: real run on examples/sample_invoice.pdf"
    d.text(((WIDTH - FONT.getlength(title)) / 2, 8), title, font=FONT, fill=DIM)

    visible = lines[-ROWS:]
    offset = len(lines) - len(visible)
    for row, spans in enumerate(visible):
        y = BAR_H + PAD + row * LINE_H
        if highlight and (row + offset) in highlight:
            d.rectangle([PAD - 6, y - 2, WIDTH - PAD + 6, y + LINE_H - 3], fill=HILITE)
        x = float(PAD)
        for text, color in spans:
            d.text((x, y), text, font=FONT, fill=color)
            x += FONT.getlength(text)
    return img


def build() -> tuple[list[Image.Image], list[int]]:
    frames: list[Image.Image] = []
    durations: list[int] = []

    def add(lines: list[Line], ms: int, highlight: set[int] | None = None) -> None:
        frames.append(render(lines, highlight))
        durations.append(ms)

    history: list[Line] = []

    def type_command(cmd: str) -> None:
        for i in range(0, len(cmd) + 1, 2):
            add([*history, prompt_line(cmd[:i], True)], 45)
        add([*history, prompt_line(cmd, True)], 500)
        history.append(prompt_line(cmd, False))

    type_command('pip install "docshape[anthropic]"')
    history.append([("Successfully installed docshape-0.1.0", FG)])
    history.append([])
    add([*history, prompt_line("", True)], 900)

    type_command("docshape extract examples/sample_invoice.pdf -s invoice")
    add([*history, [("", FG)]], 1200)

    out = OUTPUT_JSON.read_text(encoding="utf-8").rstrip("\n").splitlines()
    data_end = next(n for n, t in enumerate(out) if '"payment_terms": "' in t) + 1
    money = {
        len(history) + n
        for n, t in enumerate(out[:data_end])
        if re.match(r'\s*"(subtotal|tax|total)":', t)
    }
    paused = False
    for i in range(0, len(out), 3):
        shown = history + [json_line(t) for t in out[: i + 3]]
        add(shown, 55)
        if not paused and i + 3 >= data_end:
            add(shown, 2500, money)
            paused = True

    final = history + [json_line(t) for t in out]
    marks = {
        len(history) + n
        for n, t in enumerate(out)
        if '"needs_review"' in t or '"ungrounded_fields"' in t or '"attempts"' in t
    }
    add(final, 5000, marks)
    return frames, durations


def main() -> None:
    frames, durations = build()
    palette = frames[-1].quantize(colors=64, method=Image.Quantize.MEDIANCUT)
    quantized = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    GIF_PATH.parent.mkdir(parents=True, exist_ok=True)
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
