from pydantic import BaseModel, Field


class LineItem(BaseModel):

    description: str

    quantity: float | None = None

    unit_price: float | None = None

    amount: float | None = None