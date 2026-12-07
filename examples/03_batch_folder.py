"""Process a folder of documents in parallel and write one JSON file per input.

Run:  python examples/03_batch_folder.py ./inbox ./out
"""

import sys
from pathlib import Path

from docshape import extract_many

inbox = Path(sys.argv[1] if len(sys.argv) > 1 else "examples")
out = Path(sys.argv[2] if len(sys.argv) > 2 else "out")
out.mkdir(exist_ok=True)

files = sorted(inbox.glob("*.pdf"))
items = extract_many(files, "invoice", concurrency=4)

for path, item in zip(files, items, strict=True):
    if not item.ok:
        print(f"FAIL   {path.name}: {item.error}")
        continue
    assert item.result is not None
    (out / f"{path.stem}.json").write_text(item.result.to_json(), encoding="utf-8")
    status = "REVIEW" if item.result.needs_review else "OK"
    print(f"{status:6} {path.name}  total={item.result.data.total}")
