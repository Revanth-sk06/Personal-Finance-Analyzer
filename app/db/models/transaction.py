"""
app/db/models/transaction.py — Transaction ORM model.

M1 Architecture Change Applied:
- category_id stored directly on Transaction (no junction table)
- confidence_score stored directly on Transaction
- description_embedding: pgvector column for semantic similarity search
"""

import uuid
from datetime import UTC, date, datetime
from typing import Literal

from sqlalchemy import (
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

# pgvector integration
try:
    from pgvector.sqlalchemy import Vector
    VECTOR_AVAILABLE = True
except ImportError:
    Vector = None
    VECTOR_AVAILABLE = False

# Transaction source types
TransactionSource = Literal["csv_upload", "manual", "plaid", "seed"]

# Classification method types
ClassificationMethod = Literal["llm", "embedding", "rule", "manual"]


class Transaction(Base):
    __tablename__ = "transactions"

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

    # M1 Approved: category_id directly on Transaction (no junction table)
    category_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("categories.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    # ── Source & Deduplication ────────────────────────────────────────────────
    external_id: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        comment="ID from external source (Plaid, bank CSV). Used for upsert dedup.",
    )
    source: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        default="manual",
    )

    # ── Financial Data ────────────────────────────────────────────────────────
    amount: Mapped[float] = mapped_column(
        Numeric(precision=12, scale=2),
        nullable=False,
        comment="Positive = debit (expense). Negative = credit (income).",
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
    )
    transaction_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)

    # ── Merchant / Description ────────────────────────────────────────────────
    merchant_name: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_description: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Original description from bank/CSV — never modified.",
    )
    normalized_description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True,
        comment="Agent-cleaned description (removes transaction codes, etc.).",
    )

    # ── Classification (M1: stored directly, no junction table) ───────────────
    confidence_score: Mapped[float | None] = mapped_column(
        Float,
        nullable=True,
        comment="Agent classification confidence 0.0–1.0",
    )
    classification_method: Mapped[str | None] = mapped_column(
        String(50),
        nullable=True,
        comment="How was this categorized: llm | embedding | rule | manual",
    )
    classified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # ── Embedding (pgvector) ──────────────────────────────────────────────────
    # Stored as 1536-dim float vector for OpenAI-compatible embeddings.
    # Used by Categorization Agent for similarity search.
    # Column added conditionally — falls back to None if pgvector not installed.
    if VECTOR_AVAILABLE and Vector is not None:
        description_embedding: Mapped[list[float] | None] = mapped_column(
            Vector(1536),
            nullable=True,
            comment="Embedding of normalized_description for similarity search",
        )

    # ── Metadata ──────────────────────────────────────────────────────────────
    raw_metadata: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
        server_default="{}",
        comment="Original bank-specific fields preserved for audit.",
    )
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="active",
        server_default="active",
        comment="active | deleted",
    )

    # ── Timestamps ────────────────────────────────────────────────────────────
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

    # ── Relationships ─────────────────────────────────────────────────────────
    user: Mapped["User"] = relationship(  # noqa: F821
        "User", back_populates="transactions"
    )
    category: Mapped["Category"] = relationship(  # noqa: F821
        "Category", back_populates="transactions"
    )

    # ── Composite Indexes ─────────────────────────────────────────────────────
    __table_args__ = (
        # Most common query: user's transactions in a date range
        Index("ix_transactions_user_date", "user_id", "transaction_date"),
        # User + category for budget calculations
        Index("ix_transactions_user_category", "user_id", "category_id"),
        # Deduplication: user + external_id (unique per user)
        Index(
            "ix_transactions_user_external_id",
            "user_id",
            "external_id",
            unique=True,
            postgresql_where="external_id IS NOT NULL",
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<Transaction id={self.id} "
            f"amount={self.amount} date={self.transaction_date}>"
        )
