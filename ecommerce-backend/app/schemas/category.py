import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CategoryCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=150, examples=["Electronics"])
    description: str | None = Field(None, max_length=1000)


class CategoryUpdate(BaseModel):
    """All fields optional so callers can update only what they need (PATCH-style via PUT)."""

    name: str | None = Field(None, min_length=2, max_length=150)
    description: str | None = Field(None, max_length=1000)


class CategoryOut(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
