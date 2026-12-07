"""Route results: auto-approve verified data, send the rest to a human.

docshape checks every quote the model gives against the document text. Fields
whose quote is not found are "ungrounded" - treat them as unverified.
"""

from pathlib import Path

from docshape import extract

result = extract(Path(__file__).with_name("sample_invoice.pdf"), "invoice")

if not result.needs_review:
    print("AUTO-APPROVED:", result.data.invoice_number, result.data.total)
else:
    print("SEND TO REVIEW")
    for name in result.ungrounded_fields:
        print(f"  unverified: {name} = {getattr(result.data, name)!r}")
    for name in result.low_confidence(threshold=0.8):
        print(f"  low confidence: {name} ({result.evidence[name].confidence})")
