"""Use your own Pydantic schema, with validators that enforce business rules.

If the model's reply breaks a rule, docshape sends the error back to the model
and asks again (up to `max_retries` times).
"""

from datetime import date
from pathlib import Path

from pydantic import BaseModel, Field, model_validator

from docshape import extract


class Line(BaseModel):
    description: str
    quantity: int = Field(gt=0)
    amount: float


class PurchaseSummary(BaseModel):
    supplier: str = Field(description="Company that issued the invoice")
    invoice_number: str
    invoice_date: date
    po_reference: str | None = Field(None, description="Purchase order number, e.g. PO-123")
    lines: list[Line]
    total: float = Field(description="Grand total including tax")

    @model_validator(mode="after")
    def total_covers_lines(self) -> "PurchaseSummary":
        if self.total < sum(line.amount for line in self.lines):
            raise ValueError("total must be at least the sum of line amounts")
        return self


result = extract(
    Path(__file__).with_name("sample_invoice.pdf"),
    PurchaseSummary,
    instructions="Amounts are in INR. Ignore the tax line when listing lines.",
)

print(result.data.model_dump_json(indent=2))
for name, ev in result.evidence.items():
    flag = "ok " if ev.grounded else "?? "
    print(f"{flag} {name:15} p{ev.page}  {ev.confidence}  {ev.quote!r}")
