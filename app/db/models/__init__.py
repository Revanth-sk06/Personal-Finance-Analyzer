# app/db/models/__init__.py
"""
Import all models here so Alembic autogenerate can discover them.
This file must be imported before any metadata inspection.
"""

from app.db.models.user import User
from app.db.models.category import Category
from app.db.models.transaction import Transaction
from app.db.models.budget import Budget
from app.db.models.analysis_run import AnalysisRun
from app.db.models.agent_memory import AgentMemory

__all__ = [
    "User",
    "Category",
    "Transaction",
    "Budget",
    "AnalysisRun",
    "AgentMemory",
]
