"""
scripts/seed_db.py — Initializes the database with base taxonomy.
"""

import asyncio
from uuid import uuid4

import structlog
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import hash_password
from app.db.models.category import Category
from app.db.models.user import User
from app.db.session import async_engine, close_db

logger = structlog.get_logger(__name__)

SYSTEM_CATEGORIES = [
    # (name, slug, color, icon)
    ("Income", "income", "#10B981", "💰"),
    ("Housing", "housing", "#3B82F6", "🏠"),
    ("Transportation", "transportation", "#6366F1", "🚗"),
    ("Food & Dining", "food-dining", "#F59E0B", "🍽️"),
    ("Shopping", "shopping", "#EC4899", "🛍️"),
    ("Entertainment", "entertainment", "#8B5CF6", "🎟️"),
    ("Bills & Utilities", "bills-utilities", "#06B6D4", "⚡"),
    ("Health & Wellness", "health-wellness", "#14B8A6", "🏥"),
    ("Transfer", "transfer", "#6B7280", "🔄"),
    ("Uncategorized", "uncategorized", "#9CA3AF", "❓"),
]

async def seed_categories(db: AsyncSession):
    for name, slug, color, icon in SYSTEM_CATEGORIES:
        exists = await db.execute(select(Category).where(Category.slug == slug))
        if not exists.scalar_one_or_none():
            db.add(
                Category(
                    id=uuid4(),
                    name=name,
                    slug=slug,
                    color_hex=color,
                    icon=icon,
                    is_system=True,
                )
            )
    await db.commit()
    logger.info("seeded_system_categories")


async def seed_test_user(db: AsyncSession):
    email = "test@example.com"
    exists = await db.execute(select(User).where(User.email == email))
    if not exists.scalar_one_or_none():
        db.add(
            User(
                id=uuid4(),
                email=email,
                hashed_password=hash_password("password123"),
                full_name="Test User",
            )
        )
        await db.commit()
        logger.info("seeded_test_user", email=email)


async def main():
    logger.info("starting_db_seed")
    async with AsyncSession(async_engine) as db:
        await seed_categories(db)
        await seed_test_user(db)
    await close_db()
    logger.info("db_seed_complete")


if __name__ == "__main__":
    asyncio.run(main())
