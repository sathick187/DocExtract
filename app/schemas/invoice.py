from pydantic import BaseModel, Field
from datetime import date
from typing import Literal
from app.schemas.line_item import LineItem


class Invoice(BaseModel):
    document_type: Literal["invoice", "receipt"]

    vendor_name: str | None = None
    customer_name: str | None = None

    invoice_number: str | None = None
    order_number: str | None = None

    invoice_date: date | None = None
    due_date: date | None = None

    currency: str | None = None

    subtotal: float | None = None
    tax: float | None = None
    total: float | None = None

    payment_status: Literal[
        "paid",
        "unpaid",
        "partially_paid",
        "overdue",
        "unknown"
    ] = "unknown"

    line_items: list[LineItem] = Field(default_factory=list)