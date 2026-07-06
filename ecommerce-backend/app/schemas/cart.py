import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CartItemAdd(BaseModel):
    """Payload for POST /cart/add. Adding the same product again increases its quantity."""

    product_id: uuid.UUID
    quantity: int = Field(1, gt=0, le=1000, examples=[1])


class CartItemOut(BaseModel):
    id: uuid.UUID
    product_id: uuid.UUID
    product_name: str
    unit_price: float
    quantity: int
    subtotal: float

    model_config = ConfigDict(from_attributes=True)


class CartOut(BaseModel):
    id: uuid.UUID
    user_id: uuid.UUID
    created_at: datetime
    items: list[CartItemOut]
    total_amount: float

    model_config = ConfigDict(from_attributes=True)
