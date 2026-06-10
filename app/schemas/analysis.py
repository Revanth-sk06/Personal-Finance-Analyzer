"""
app/schemas/analysis.py — Pydantic models for analysis pipeline.

M1 Decision: recommendations stored as structured JSON.
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field


# ── Request Models ────────────────────────────────────────────────────────────

class DateRange(BaseModel):
    start: date
    end: date

    def model_post_init(self, __context: Any) -> None:
        if self.end < self.start:
            raise ValueError("end date must be on or after start date")


class AnalysisOptions(BaseModel):
    """Options controlling pipeline behaviour."""
    recategorize: bool = Field(
        False,
        description="Re-run categorization even for already-classified transactions.",
    )
    include_recommendations: bool = Field(
        True,
        description="Run Budget Advisor Agent to generate recommendations.",
    )
    recommendation_depth: str = Field(
        "detailed",
        pattern=r"^(brief|detailed|comprehensive)$",
        description="Controls the verbosity of Claude's advisory output.",
    )


class AnalysisRunRequest(BaseModel):
    """POST /analysis/run request body."""
    date_range: DateRange
    options: AnalysisOptions = Field(default_factory=AnalysisOptions)


# ── Response Models ───────────────────────────────────────────────────────────

class CategorySpend(BaseModel):
    """Spending breakdown per category."""
    category_id: uuid.UUID
    category_name: str
    category_slug: str
    category_color: str | None
    total_spend: Decimal
    transaction_count: int
    percentage_of_total: float


class SpendingSummary(BaseModel):
    """High-level spending metrics for result_summary."""
    period_start: date
    period_end: date
    total_spend: Decimal
    total_income: Decimal
    net: Decimal
    transaction_count: int
    categorized_count: int
    uncategorized_count: int
    category_breakdown: list[CategorySpend]


class RecommendationAction(BaseModel):
    """A single actionable recommendation."""
    priority: str = Field(description="high | medium | low")
    category_slug: str | None = None
    title: str
    description: str
    potential_savings: Decimal | None = None


class AnalysisRecommendations(BaseModel):
    """
    Structured recommendations from Budget Advisor Agent.

    M1 Decision: stored as JSON in analysis_runs.recommendations.
    """
    overall_health: str = Field(description="excellent | good | fair | needs_attention")
    summary: str = Field(description="2-3 sentence executive summary")
    insights: list[str] = Field(description="Key patterns observed")
    actions: list[RecommendationAction]
    budget_suggestions: list[dict] = Field(
        description="Suggested budget limits per category"
    )


class AnalysisRunResponse(BaseModel):
    """GET /analysis/{run_id} response."""
    id: uuid.UUID
    user_id: uuid.UUID
    status: str
    parameters: dict
    result_summary: SpendingSummary | None = None
    recommendations: AnalysisRecommendations | None = None
    transactions_processed: int | None
    current_stage: str | None
    error_message: str | None
    started_at: datetime
    completed_at: datetime | None

    model_config = {"from_attributes": True}


class AnalysisRunCreatedResponse(BaseModel):
    """202 Accepted response when analysis is submitted."""
    run_id: uuid.UUID
    status: str = "PENDING"
    estimated_duration_seconds: int = 30
    websocket_url: str


# ── WebSocket Messages ────────────────────────────────────────────────────────

class AnalysisProgressMessage(BaseModel):
    """Sent over WebSocket during pipeline execution."""
    run_id: str
    status: str
    stage: str
    message: str
    progress_pct: int = Field(ge=0, le=100)
    timestamp: datetime = Field(default_factory=datetime.utcnow)
