"""Extract data from a scanned PDF with built-in OCR.

Run:  python examples/07_scanned_document.py
Needs: pip install "docshape[anthropic,ocr]"  and  `ant auth login` (or ANTHROPIC_API_KEY)
Step 1 (OCR) runs offline. Step 2 calls Claude.
"""

from pathlib import Path

from docshape import extract, load_document

SCAN = Path(__file__).with_name("sample_scanned_invoice.pdf")  # images only, no text layer

# 1. See what OCR reads. This runs locally, with no API call.
doc = load_document(SCAN)
print(f"OCR pages: {list(doc.ocr_pages)}")
print(doc.page(1).text[:300], "...\n")

# 2. Extract. OCR runs automatically; quotes are checked against the OCR text.
result = extract(SCAN, "invoice")
print(f"Invoice {result.data.invoice_number}: total {result.data.total} {result.data.currency}")
print(f"ocr_pages={result.ocr_pages}  needs_review={result.needs_review}")
print(f"ungrounded fields: {result.ungrounded_fields or 'none'}")
