"""Ready-made schemas for common business documents.

Use them as-is (``extract("a.pdf", "invoice")``) or as templates for your own.
Field descriptions are sent to the LLM, so clear descriptions give better data.
"""

from __future__ import annotations

from pydantic import BaseModel, Field


class Address(BaseModel):
    line1: str | None = None
    line2: str | None = None
    city: str | None = None
    state: str | None = None
    postal_code: str | None = None
    country: str | None = None


class Party(BaseModel):
    name: str | None = Field(None, description="Legal or trading name")
    tax_id: str | None = Field(None, description="VAT, GST, EIN or other tax number")
    email: str | None = None
    phone: str | None = None
    address: Address | None = None


class LineItem(BaseModel):
    description: str
    quantity: float | None = None
    unit_price: float | None = None
    amount: float | None = Field(None, description="Line total as printed")
    sku: str | None = Field(None, description="Product or item code, if printed")


class Invoice(BaseModel):
    """A supplier invoice or bill."""

    invoice_number: str | None = None
    invoice_date: str | None = Field(None, description="Issue date, YYYY-MM-DD")
    due_date: str | None = Field(None, description="Payment due date, YYYY-MM-DD")
    purchase_order: str | None = Field(None, description="PO number, if referenced")
    currency: str | None = Field(None, description="ISO 4217 code, for example USD, EUR, INR")
    vendor: Party | None = Field(None, description="The party that issued the invoice")
    customer: Party | None = Field(None, description="The party being billed")
    line_items: list[LineItem] = Field(default_factory=list)
    subtotal: float | None = None
    tax: float | None = Field(None, description="Total tax amount")
    total: float | None = Field(None, description="Grand total due")
    payment_terms: str | None = None


class Receipt(BaseModel):
    """A point-of-sale or expense receipt."""

    merchant: str | None = None
    merchant_address: str | None = None
    date: str | None = Field(None, description="Purchase date, YYYY-MM-DD")
    time: str | None = Field(None, description="Purchase time, HH:MM")
    currency: str | None = Field(None, description="ISO 4217 code")
    items: list[LineItem] = Field(default_factory=list)
    subtotal: float | None = None
    tax: float | None = None
    tip: float | None = None
    total: float | None = None
    payment_method: str | None = Field(None, description="Cash, card type, wallet, ...")


class Experience(BaseModel):
    company: str
    title: str | None = None
    start_date: str | None = Field(None, description="YYYY-MM or YYYY")
    end_date: str | None = Field(None, description="YYYY-MM, YYYY, or 'present'")
    summary: str | None = None


class Education(BaseModel):
    institution: str
    degree: str | None = None
    field_of_study: str | None = None
    graduation_year: int | None = None


class Resume(BaseModel):
    """A CV or resume."""

    full_name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    headline: str | None = Field(None, description="Current title or one-line summary")
    skills: list[str] = Field(default_factory=list)
    experience: list[Experience] = Field(default_factory=list)
    education: list[Education] = Field(default_factory=list)


class Transaction(BaseModel):
    date: str | None = Field(None, description="YYYY-MM-DD")
    description: str
    amount: float = Field(description="Negative for debits, positive for credits")
    balance: float | None = Field(None, description="Running balance after this line")


class BankStatement(BaseModel):
    """A bank or card account statement."""

    bank_name: str | None = None
    account_holder: str | None = None
    account_number_last4: str | None = Field(None, description="Last 4 digits only")
    currency: str | None = None
    period_start: str | None = Field(None, description="YYYY-MM-DD")
    period_end: str | None = Field(None, description="YYYY-MM-DD")
    opening_balance: float | None = None
    closing_balance: float | None = None
    transactions: list[Transaction] = Field(default_factory=list)
