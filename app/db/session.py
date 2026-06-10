"""
app/db/session.py — Async SQLAlchemy engine and session factory.

Provides:
- async_engine: The SQLAlchemy async engine (shared across the app)
- AsyncSessionLocal: Session factory for dependency injection
- get_db(): FastAPI dependency that yields an async session
- init_db(): Called on startup to verify connectivity
"""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)

settings = get_settings()

# ── Engine ────────────────────────────────────────────────────────────────────
# echo=False in production — set to True only for SQL debugging
async_engine = create_async_engine(
    settings.async_database_url,
    echo=settings.debug,
    pool_size=10,
    max_overflow=20,
    pool_timeout=30,
    pool_recycle=1800,              # Recycle connections every 30 min
    pool_pre_ping=True,             # Verify connection health before use
)

# ── Session Factory ────────────────────────────────────────────────────────────
AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,         # Prevent lazy-load errors after commit
    autoflush=False,
    autocommit=False,
)


# ── FastAPI Dependency ─────────────────────────────────────────────────────────
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Yield an async database session for the duration of a request.

    Usage in route handlers:
        async def my_route(db: AsyncSession = Depends(get_db)):
            ...

    The session is automatically closed and rolled back on error.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ── Startup Check ─────────────────────────────────────────────────────────────
async def init_db() -> None:
    """
    Verify database connectivity on application startup.

    Does NOT run migrations — use `alembic upgrade head` for that.
    Logs success or raises on failure.
    """
    from sqlalchemy import text

    try:
        async with async_engine.connect() as conn:
            result = await conn.execute(text("SELECT version()"))
            version = result.scalar()
            logger.info("database_connected", pg_version=version)
    except Exception as e:
        logger.error("database_connection_failed", error=str(e))
        raise


async def close_db() -> None:
    """Dispose engine connections on application shutdown."""
    await async_engine.dispose()
    logger.info("database_connections_closed")
