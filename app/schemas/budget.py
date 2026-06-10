"""
app/schemas/budget.py — Pydantic models for Budget CRUD + summary.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.schemas.category import CategoryResponse


class BudgetCreate(BaseModel):
    """Request body for creating a monthly budget."""
    category_id: uuid.UUID
    monthly_limit: Decimal = Field(..., gt=0, le=1_000_000)
    currency: str = Field("USD", min_length=3, max_length=3)
    start_date: date
    end_date: date | None = None


class BudgetUpdate(BaseModel):
    """Request body for updating a budget."""
    monthly_limit: Decimal | None = Field(None, gt=0, le=1_000_000)
    end_date: date | None = None
    is_active: bool | None = None


class BudgetResponse(BaseModel):
    """Full budget representation."""
    id: uuid.UUID
    user_id: uuid.UUID
    category_id: uuid.UUID
    category: CategoryResponse | None = None
    monthly_limit: Decimal
    currency: str
    start_date: date
    end_date: date | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class BudgetCategoryStatus(BaseModel):
    """Budget vs actual spend for one category."""
    category_id: uuid.UUID
    category_name: str
    category_slug: str
    category_color: str | None
    monthly_limit: Decimal
    actual_spend: Decimal
    remaining: Decimal
    utilization_pct: float = Field(description="actual / limit * 100")
    status: str = Field(description="on_track | warning | over_budget")


class BudgetSummaryResponse(BaseModel):
    """Full budget vs actual spending report."""
    period_start: date
    period_end: date
    total_budget: Decimal
    total_spend: Decimal
    total_remaining: Decimal
    overall_utilization_pct: float
    categories: list[BudgetCategoryStatus]
