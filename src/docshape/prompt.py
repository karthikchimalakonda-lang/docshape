"""Prompt construction. Kept in one place so it is easy to read and tune."""

from __future__ import annotations

import json
from typing import Any

from .document import Document

SYSTEM_PROMPT = """\
You are a precise document data extraction engine.

You read a document and fill a JSON Schema with values found in that document.

Rules:
1. Use only information that is in the document. Never invent values.
2. If a value is not in the document, use null (or an empty list for lists).
3. Copy names, IDs and codes exactly as written.
4. Write numbers as JSON numbers: no currency symbols and no thousands separators.
5. Write dates as ISO 8601 (YYYY-MM-DD) unless the schema says otherwise.
6. For every top-level field you fill, add an evidence entry:
   - "page": the page number where the value appears.
   - "quote": a short exact quote (under 120 characters), copied character for
     character from that page, that contains or supports the value.
   - "confidence": a number from 0 to 1 for how sure you are.
7. Pages marked source="ocr" were read by OCR and may contain recognition
   errors. Correct obvious errors in "data" (for example O for 0 in a number),
   but copy the "quote" exactly as the OCR text shows it.
8. Reply with one JSON object and nothing else. No markdown, no comments.

Reply shape:
{"data": {<object that matches the schema>},
 "evidence": {"<field>": {"page": 1, "quote": "...", "confidence": 0.95}}}
"""


def render_document(doc: Document) -> str:
    """Render pages with explicit page tags so the model can cite them."""
    parts = [f'<document name="{doc.name}">']
    for page in doc.pages:
        source = ' source="ocr"' if page.number in doc.ocr_pages else ""
        parts.append(f'<page number="{page.number}"{source}>\n{page.text}\n</page>')
    parts.append("</document>")
    return "\n".join(parts)


def build_prompt(doc: Document, json_schema: dict[str, Any], instructions: str | None) -> str:
    """Build the user prompt for the first extraction attempt."""
    sections = [
        "Extract data from the document below.",
        'JSON Schema for the "data" object:',
        json.dumps(json_schema, indent=2, ensure_ascii=False),
    ]
    if instructions:
        sections += ["Additional instructions:", instructions.strip()]
    sections.append(render_document(doc))
    return "\n\n".join(sections)


def build_retry_prompt(base_prompt: str, previous_output: str, problems: str) -> str:
    """Append the failed answer and its errors, and ask for a corrected reply."""
    clipped = previous_output if len(previous_output) < 8000 else previous_output[:8000] + "..."
    return (
        f"{base_prompt}\n\n"
        "Your previous reply could not be used.\n"
        f"<previous_reply>\n{clipped}\n</previous_reply>\n"
        f"<problems>\n{problems}\n</problems>\n"
        "Fix every problem and reply again with one JSON object in the required shape."
    )
