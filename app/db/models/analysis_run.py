"""
app/db/models/analysis_run.py — Tracks each full agent pipeline execution.

M1 Decision: recommendations stored as structured JSON (not plain text).
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# Valid status transitions:
# PENDING → RUNNING → COMPLETED
#                   → FAILED
AnalysisStatus = str  # "PENDING" | "RUNNING" | "COMPLETED" | "FAILED"


class AnalysisRun(Base):
    __tablename__ = "analysis_runs"

    # ── Primary Key ───────────────────────────────────────────────────────────
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )

    # ── Foreign Keys ──────────────────────────────────────────────────────────
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )

    # ── Status ────────────────────────────────────────────────────────────────
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="PENDING",
        server_default="PENDING",
        index=True,
    )

    # ── Input Parameters ──────────────────────────────────────────────────────
    parameters: Mapped[dict] = mapped_column(
        JSONB,
        nullable=False,
        default=dict,
        server_default="{}",
        comment="Date range, options passed to the pipeline.",
    )

    # ── Results ───────────────────────────────────────────────────────────────
    # M1 Decision: structured JSON for recommendations
    result_summary: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment="High-level metrics: total_spend, category_breakdown, etc.",
    )
    recommendations: Mapped[dict | None] = mapped_column(
        JSONB,
        nullable=True,
        comment=(
            "Structured recommendations from Budget Advisor Agent. "
            "Format: {categories: [...], actions: [...], insights: [...]}"
        ),
    )

    # ── Progress Tracking ─────────────────────────────────────────────────────
    transactions_processed: Mapped[int | None] = mapped_column(
        Integer, nullable=True
    )
    current_stage: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="retrieval | categorization | advisory | complete",
    )

    # ── Error Handling ────────────────────────────────────────────────────────
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # ── Timestamps ────────────────────────────────────────────────────────────
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    user: Mapped["User"] = relationship(  # noqa: F821
        "User", back_populates="analysis_runs"
    )

    def __repr__(self) -> str:
        return f"<AnalysisRun id={self.id} status={self.status}>"
