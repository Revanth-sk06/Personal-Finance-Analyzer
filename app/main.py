"""
app/main.py — FastAPI application entrypoint.
"""

from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.middleware import (
    RequestIDMiddleware,
    RequestLoggingMiddleware,
    finance_exception_handler,
    unhandled_exception_handler,
)
from app.api.routes import analysis, auth, budgets, transactions
from app.config import get_settings
from app.core.exceptions import FinanceBaseError
from app.core.logging import configure_logging
from app.db.session import close_db, init_db

logger = structlog.get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle events: startup and shutdown."""
    configure_logging()
    logger.info("app_startup", message="Starting Personal Finance Analyzer API")

    # Verify DB connection on startup
    await init_db()

    yield

    logger.info("app_shutdown", message="Shutting down API")
    await close_db()


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Multi-agent personal finance analysis platform",
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # ── Middleware ─────────────────────────────────────────────────────────────
    # Standard CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Custom Middlewares (order matters: executed bottom-to-top on request)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(RequestIDMiddleware)

    # ── Exception Handlers ─────────────────────────────────────────────────────
    app.add_exception_handler(FinanceBaseError, finance_exception_handler)
    app.add_exception_handler(Exception, unhandled_exception_handler)

    # ── Routers ────────────────────────────────────────────────────────────────
    api_prefix = settings.api_v1_prefix
    app.include_router(auth.router, prefix=api_prefix)
    app.include_router(transactions.router, prefix=api_prefix)
    app.include_router(budgets.router, prefix=api_prefix)
    app.include_router(analysis.router, prefix=api_prefix)

    # ── Healthcheck ────────────────────────────────────────────────────────────
    @app.get("/health", tags=["System"])
    async def health_check():
        return {"status": "healthy", "version": "0.1.0"}

    return app


app = create_app()
