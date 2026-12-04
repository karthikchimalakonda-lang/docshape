"""Plug in any LLM: pass a function `fn(system, prompt) -> str`.

This works with internal gateways, Azure deployments, Bedrock wrappers, or
anything else that returns text. This demo uses a canned reply so it runs
without network access.
"""

import json
from pathlib import Path

from docshape import extract


def my_llm(system: str, prompt: str) -> str:
    # Replace this body with a call to your own model endpoint.
    return json.dumps(
        {
            "data": {"invoice_number": "NW-2026-0187", "total": 119770.0, "currency": "INR"},
            "evidence": {
                "invoice_number": {
                    "page": 1,
                    "quote": "Invoice Number: NW-2026-0187",
                    "confidence": 0.99,
                },
                "total": {"page": 2, "quote": "119,770.00", "confidence": 0.97},
                "currency": {"page": 2, "quote": "Total Amount Due (INR)", "confidence": 0.9},
            },
        }
    )


result = extract(Path(__file__).with_name("sample_invoice.pdf"), "invoice", llm=my_llm)
print(result.to_json())
