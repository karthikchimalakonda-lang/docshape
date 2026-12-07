# Writing schemas

The schema is the main thing you control. A clear schema gives better data than a bigger model.

## Rules that work

| Rule | Why |
|---|---|
| Make fields optional (`X \| None = None`) unless the document **always** has them | Real documents miss fields. A required field forces the model to guess, or fails validation. |
| Add a `description` to every non-obvious field | Descriptions go into the prompt. Say the format and where to look. |
| State formats: `"YYYY-MM-DD"`, `"ISO 4217 code"`, `"last 4 digits only"` | Removes ambiguity, makes output consistent across documents. |
| Use `float` for money, `int` for counts | Pydantic converts and checks the type for you. |
| Use `Literal[...]` or `Enum` for fixed choices | The model sees the allowed values; anything else fails and is retried. |
| Use lists of small models for tables | `line_items: list[LineItem]` maps directly to table rows. |
| Keep top-level fields meaningful | Evidence and grounding are tracked per **top-level** field. |
| Put business rules in validators | A failed rule is sent back to the model as feedback. |

## Example

```python
from typing import Literal
from pydantic import BaseModel, Field, field_validator


class Line(BaseModel):
    description: str
    quantity: float | None = None
    amount: float | None = Field(None, description="Line total as printed")


class PurchaseOrder(BaseModel):
    po_number: str = Field(description="Starts with 'PO-'")
    order_date: str | None = Field(None, description="YYYY-MM-DD")
    status: Literal["open", "closed", "cancelled"] | None = None
    currency: str | None = Field(None, description="ISO 4217 code, e.g. USD")
    lines: list[Line] = Field(default_factory=list)
    total: float | None = Field(None, description="Grand total including tax")

    @field_validator("po_number")
    @classmethod
    def po_prefix(cls, v: str) -> str:
        if not v.startswith("PO-"):
            raise ValueError("po_number must start with 'PO-'")
        return v
```

If the model returns `"po_number": "88412"`, validation fails. docshape sends this message back:

```
- po_number: Value error, po_number must start with 'PO-'
```

The model then corrects its reply. You get `PO-88412`, or an `ExtractionError` after `max_retries`.

## Using instructions vs. descriptions

| Put it in… | When the guidance is… |
|---|---|
| `Field(description=...)` | About one field, and true for every document |
| `instructions=` | About this batch or this layout ("amounts are in thousands", "ignore the cover page") |

## Reusing built-in schemas

```python
from docshape.schemas import Invoice


class MyInvoice(Invoice):
    cost_center: str | None = Field(None, description="Printed as 'CC-' followed by 4 digits")
```

## Load schemas in the CLI

```bash
docshape extract a.pdf -s schemas.py:PurchaseOrder       # a file
docshape extract a.pdf -s mycompany.schemas:PurchaseOrder  # an installed module
docshape schemas schemas.py:PurchaseOrder                  # print what the model will see
```
