# OCR: scanned PDFs and images

docshape reads scanned PDFs and photos with a built-in OCR engine. OCR runs on your machine. No image is sent anywhere; only the recognised text goes to the LLM, the same as for a normal PDF.

```bash
pip install "docshape[ocr]"
docshape extract scanned_invoice.pdf -s invoice
docshape extract receipt_photo.jpg -s receipt
```

No other step is needed. Scanned pages are detected and read automatically.

![docshape reading a scanned, image-only invoice with OCR](https://raw.githubusercontent.com/karthikchimalakonda-lang/docshape/main/docs/assets/ocr_demo.gif)

## How it works

```
input file
   │
   ├─ PDF ──────► pypdf reads the text layer of each selected page
   │                 │
   │                 ├─ page has text (≥ 20 characters) ──► used as is
   │                 └─ page has no text (scan) ──► render at 200 DPI ──┐
   │                                                                    │
   └─ PNG / JPG / TIFF / BMP / WebP ──► one page per image frame ───────┤
                                                                        ▼
                                                      RapidOCR (ONNX, local CPU)
                                                                        │
                                                 boxes → lines, left to right
                                                 (wide gaps keep table columns)
                                                                        │
                                                                        ▼
                                  page text, marked source="ocr" in the prompt
```

| Step | Detail |
|---|---|
| Detection | A page with fewer than 20 non-space characters counts as scanned. Mixed PDFs work: only the scanned pages are OCRed. |
| Page selection | `--pages` applies first, so unselected pages are never rendered or OCRed. |
| Prompt | OCR pages are tagged `<page number="N" source="ocr">`. The model corrects obvious OCR errors in values, but quotes the OCR text exactly. |
| Grounding | Quotes are matched against the OCR text, ignoring case and all whitespace, because OCR often drops spaces (`Date:14Nov 2026`). |
| Result | `result.ocr_pages` (and `meta.ocr_pages` in JSON) lists the pages that came from OCR. |

## Modes

| Mode | CLI | Python | Behaviour |
|---|---|---|---|
| auto (default) | `--ocr auto` | `ocr="auto"` | OCR pages with no text layer, and all images, when `docshape[ocr]` is installed |
| always | `--ocr always` | `ocr="always"` | OCR every page, even pages with a text layer. Use for PDFs with a broken text layer. |
| never | `--ocr never` | `ocr="never"` | No OCR. Scans fail with a clear error. |

```python
from docshape import extract

result = extract("scan.pdf", "invoice")                    # auto
result = extract("bad-export.pdf", "invoice", ocr="always")
print(result.ocr_pages)                                     # [1, 2]
```

## Check what OCR read

```bash
docshape text scanned_invoice.pdf
```

```
===== page 1 (OCR) =====
NORTHWIND TRADING CO.
Invoice Number: NW-2026-0187
...
Ergonomic Office Chair   4 8,500.00 34,000.00
```

If a value is wrong here, the LLM cannot fix it reliably. Improve the scan instead.

## Accuracy and speed

| Input | Expected result |
|---|---|
| Clean scan, 200–300 DPI, printed text | Very good. On the sample invoice, all numbers, IDs and table rows were read correctly. |
| Phone photo, flat and in focus | Good |
| Skewed, blurred or low-resolution (< 150 DPI) | Missed or wrong characters. Expect more `needs_review`. |
| Handwriting | Unreliable |

Speed: about 5–10 seconds per page on a laptop CPU. The first call also loads the models (a few seconds). Use `--pages` to skip pages you do not need.

## Use a different OCR engine

Any callable that takes a Pillow image and returns text works:

```python
import pytesseract  # needs the Tesseract program installed
from docshape import extract

result = extract("scan.pdf", "invoice", ocr_engine=pytesseract.image_to_string)
```

Cloud OCR services (for example AWS Textract or Azure Document Intelligence) plug in the same way: wrap the call in a function.

## What the `ocr` extra installs

| Package | Purpose | License |
|---|---|---|
| `rapidocr` | OCR pipeline (PP-OCR models, shipped in the wheel) | Apache-2.0 |
| `onnxruntime` | Runs the OCR models on the CPU | MIT |
| `pypdfium2` | Renders PDF pages to images | Apache-2.0 / BSD-3-Clause |

No system packages, no Tesseract, and no internet access are needed at run time.

## Testing code that uses OCR

`docshape.testing` builds image-only documents and fakes the OCR engine:

```python
from docshape import extract
from docshape.testing import fake_llm, fake_ocr, make_scan

scan = make_scan(["Order ORD-7", "Total: 42.00"])     # 2-page PDF, no text layer
result = extract(
    scan,
    "invoice",
    llm=fake_llm({"data": {"total": 42.0}, "evidence": {}}),
    ocr_engine=fake_ocr("Order ORD-7", "Total: 42.00"),
)
assert result.ocr_pages == [1, 2]
```
