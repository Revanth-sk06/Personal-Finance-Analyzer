"""
app/schemas/transaction.py — Pydantic models for Transaction CRUD + upload.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.schemas.category import CategoryResponse


class TransactionBase(BaseModel):
    """Shared fields between create and response."""
    amount: Decimal = Field(
        ...,
        description="Positive = expense (debit), Negative = income (credit)",
        ge=-1_000_000,
        le=1_000_000,
    )
    currency: str = Field("USD", min_length=3, max_length=3)
    transaction_date: date
    merchant_name: str | None = Field(None, max_length=255)
    raw_description: str = Field(..., min_length=1, max_length=1000)


class TransactionCreate(TransactionBase):
    """Request body for manually creating a single transaction."""
    source: str = Field("manual", pattern=r"^(manual|csv_upload|seed)$")
    external_id: str | None = Field(None, max_length=255)
    raw_metadata: dict = Field(default_factory=dict)


class TransactionUpdate(BaseModel):
    """Request body for updating a transaction (all fields optional)."""
    merchant_name: str | None = Field(None, max_length=255)
    raw_description: str | None = Field(None, min_length=1, max_length=1000)
    transaction_date: date | None = None
    amount: Decimal | None = Field(None, ge=-1_000_000, le=1_000_000)


class TransactionCategoryUpdate(BaseModel):
    """Request body for manual category override."""
    category_id: uuid.UUID


class TransactionResponse(TransactionBase):
    """Full transaction representation returned by API."""
    id: uuid.UUID
    user_id: uuid.UUID
    source: str
    external_id: str | None
    normalized_description: str | None
    category_id: uuid.UUID | None
    category: CategoryResponse | None = None
    confidence_score: float | None
    classification_method: str | None
    classified_at: datetime | None
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TransactionListResponse(BaseModel):
    """Paginated list of transactions."""
    items: list[TransactionResponse]
    total: int
    page: int
    page_size: int
    has_next: bool


class TransactionUploadResponse(BaseModel):
    """Response after CSV upload."""
    total_rows: int
    imported: int
    duplicates_skipped: int
    errors: int
    error_details: list[dict] = Field(default_factory=list)


class TransactionFilter(BaseModel):
    """Query parameters for filtering transactions."""
    start_date: date | None = None
    end_date: date | None = None
    category_id: uuid.UUID | None = None
    min_amount: Decimal | None = None
    max_amount: Decimal | None = None
    source: str | None = None
    search: str | None = Field(None, max_length=255)
    page: int = Field(1, ge=1)
    page_size: int = Field(50, ge=1, le=500)
