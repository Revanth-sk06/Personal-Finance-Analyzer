"""
app/db/base.py — SQLAlchemy declarative base and metadata.

All ORM models must import and extend `Base` from this module.
This file is also imported by Alembic's env.py for autogenerate.
"""

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """
    Shared SQLAlchemy declarative base.

    All models inherit from this to register with SQLAlchemy's
    metadata — required for Alembic autogenerate to detect them.
    """
    pass


# Re-export for convenience
__all__ = ["Base"]
