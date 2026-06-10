"""
app/db/models/agent_memory.py — Phidata persistent agent memory storage.

Replaces Phidata's default ephemeral SQLite memory with PostgreSQL.
Each agent stores key/value pairs per user, with optional TTL.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSON, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class AgentMemory(Base):
    __tablename__ = "agent_memories"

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

    # ── Memory Key ────────────────────────────────────────────────────────────
    agent_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        comment="Which agent owns this memory: transaction_retrieval | expense_categorization | budget_advisor",
    )
    memory_key: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        comment="Semantic key for the memory (e.g., 'user_spending_patterns')",
    )

    # ── Memory Value ──────────────────────────────────────────────────────────
    memory_value: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    # ── TTL ───────────────────────────────────────────────────────────────────
    expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        index=True,
        comment="NULL = permanent memory. Set for session-scoped memories.",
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
        "User", back_populates="agent_memories"
    )

    # ── Constraints ───────────────────────────────────────────────────────────
    __table_args__ = (
        # One memory key per agent per user (upsert semantics)
        UniqueConstraint(
            "user_id", "agent_name", "memory_key",
            name="uq_agent_memory_user_agent_key"
        ),
    )

    def __repr__(self) -> str:
        return (
            f"<AgentMemory agent={self.agent_name} "
            f"key={self.memory_key} user={self.user_id}>"
        )
