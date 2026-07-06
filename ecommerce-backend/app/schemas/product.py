import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProductCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=200, examples=["Wireless Mouse"])
    description: str | None = Field(None, max_length=2000)
    price: float = Field(..., gt=0, examples=[19.99])
    stock_quantity: int = Field(..., ge=0, examples=[100])
    category_id: uuid.UUID


class ProductUpdate(BaseModel):
    """All fields optional so callers can update only what they need (PATCH-style via PUT)."""

    name: str | None = Field(None, min_length=2, max_length=200)
    description: str | None = Field(None, max_length=2000)
    price: float | None = Field(None, gt=0)
    stock_quantity: int | None = Field(None, ge=0)
    category_id: uuid.UUID | None = None


class ProductOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    price: float
    stock_quantity: int
    image_url: str | None
    category_id: uuid.UUID
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
