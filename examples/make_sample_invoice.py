"""Regenerate the fictional two-page sample invoice.

Writes two files:
  sample_invoice.pdf          a normal PDF with a text layer
  sample_scanned_invoice.pdf  the same pages as images only, like a scan
                              (needs pip install "docshape[ocr]")
"""

import io
from pathlib import Path

from docshape.testing import make_text_pdf

PAGE_1 = """\
NORTHWIND TRADING CO.
42 Harbour Road, Chennai 600001, India
GSTIN: 33ABCDE1234F1Z5   Email: billing@northwind.example

TAX INVOICE
Invoice Number: NW-2026-0187
Invoice Date: 14 Nov 2026
Due Date: 14 Dec 2026
PO Reference: PO-88412

Bill To:
Contoso Retail Pvt Ltd
7 Lake View Street, Bengaluru 560001, India
GSTIN: 29PQRST6789K1Z2

Item                         Qty   Unit Price      Amount
Ergonomic Office Chair         4     8,500.00   34,000.00
Standing Desk (Oak)            2    21,000.00   42,000.00
USB-C Docking Station          6     4,250.00   25,500.00
"""

PAGE_2 = """\
Subtotal:                                     101,500.00
IGST 18%:                                      18,270.00
Total Amount Due (INR):                       119,770.00

Payment Terms: Net 30. Bank transfer to Northwind Trading Co.
Thank you for your business.
"""


def main() -> None:
    target = Path(__file__).with_name("sample_invoice.pdf")
    data = make_text_pdf([PAGE_1, PAGE_2])
    target.write_bytes(data)
    print(f"wrote {target}")

    try:
        import pypdfium2 as pdfium
    except ImportError:
        print('skipped the scanned copy: pip install "docshape[ocr]"')
        return
    pdf = pdfium.PdfDocument(data)
    pages = [pdf[i].render(scale=200 / 72).to_pil().convert("L") for i in range(len(pdf))]
    out = io.BytesIO()
    pages[0].save(out, format="PDF", save_all=True, append_images=pages[1:], resolution=200)
    scanned = target.with_name("sample_scanned_invoice.pdf")
    scanned.write_bytes(out.getvalue())
    print(f"wrote {scanned}")


if __name__ == "__main__":
    main()
