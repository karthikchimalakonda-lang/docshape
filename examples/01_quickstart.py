"""Extract an invoice with the built-in schema.

Run:  python examples/01_quickstart.py
Needs: pip install "docshape[anthropic]"  and  `ant auth login` (or ANTHROPIC_API_KEY)
"""

from pathlib import Path

from docshape import extract

PDF = Path(__file__).with_name("sample_invoice.pdf")

result = extract(PDF, "invoice")

invoice = result.data
print(f"Invoice {invoice.invoice_number} from {invoice.vendor and invoice.vendor.name}")
print(f"Total: {invoice.total} {invoice.currency}")
for item in invoice.line_items:
    print(f"  - {item.description}: {item.quantity} x {item.unit_price} = {item.amount}")

print(f"\nconfidence={result.confidence}  needs_review={result.needs_review}")
print(f"tokens in/out: {result.input_tokens}/{result.output_tokens}")
