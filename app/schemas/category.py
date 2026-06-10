"""
app/schemas/category.py — Pydantic models for Category.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class CategoryResponse(BaseModel):
    """Public category representation."""
    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    icon: str | None
    color_hex: str | None
    parent_id: uuid.UUID | None
    is_system: bool

    model_config = {"from_attributes": True}


class CategoryCreate(BaseModel):
    """Request body for creating a custom category."""
    name: str = Field(..., min_length=2, max_length=100)
    slug: str = Field(..., min_length=2, max_length=100, pattern=r"^[a-z0-9_-]+$")
    description: str | None = Field(None, max_length=500)
    parent_id: uuid.UUID | None = None
    icon: str | None = Field(None, max_length=50)
    color_hex: str | None = Field(None, pattern=r"^#[0-9A-Fa-f]{6}$")
