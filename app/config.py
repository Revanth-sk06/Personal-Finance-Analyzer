"""
app/config.py — Centralized application settings using pydantic-settings.

All values are read from environment variables (or .env file).
Pydantic-settings validates types and provides defaults.
"""

from functools import lru_cache
from typing import Literal

from pydantic import Field, PostgresDsn, RedisDsn, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment / .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────────────
    app_name: str = "Personal Finance Analyzer"
    app_env: Literal["development", "staging", "production"] = "development"
    debug: bool = False
    secret_key: str = Field(..., min_length=32)
    api_v1_prefix: str = "/api/v1"

    # ── Server ───────────────────────────────────────────────────────────────
    host: str = "0.0.0.0"
    port: int = 8000

    # ── Database ─────────────────────────────────────────────────────────────
    postgres_user: str = "finance_user"
    postgres_password: str = "finance_pass"
    postgres_db: str = "finance_db"
    postgres_host: str = "db"
    postgres_port: int = 5432

    # Async SQLAlchemy URL — assembled from parts if DATABASE_URL not set
    database_url: str | None = None

    @property
    def async_database_url(self) -> str:
        """Return validated async-compatible database URL."""
        if self.database_url:
            # Ensure asyncpg driver prefix
            return self.database_url.replace(
                "postgresql://", "postgresql+asyncpg://"
            ).replace("postgres://", "postgresql+asyncpg://")
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def sync_database_url(self) -> str:
        """Return sync URL for Alembic migrations."""
        return self.async_database_url.replace(
            "postgresql+asyncpg://", "postgresql+psycopg2://"
        )

    # ── Redis ────────────────────────────────────────────────────────────────
    redis_host: str = "redis"
    redis_port: int = 6379
    redis_url: str = "redis://redis:6379/0"

    # ── LLM Configuration ────────────────────────────────────────────────────
    llm_provider: Literal["claude", "gemini", "openai"] = "claude"
    llm_model_name: str = "claude-3-5-sonnet-20240620"
    llm_max_tokens: int = 8192
    llm_temperature: float = 0.1

    # Provider API Keys
    anthropic_api_key: str | None = None
    google_api_key: str | None = None
    openai_api_key: str | None = None

    # ── Authentication ───────────────────────────────────────────────────────
    jwt_secret_key: str = Field(..., min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # ── Rate Limiting ────────────────────────────────────────────────────────
    rate_limit_per_minute: int = 100

    # ── Logging ──────────────────────────────────────────────────────────────
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_format: Literal["json", "text"] = "json"

    # ── CORS ─────────────────────────────────────────────────────────────────
    cors_origins: list[str] = ["http://localhost:3000", "http://localhost:8080"]

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, v: str | list[str]) -> list[str]:
        """Allow comma-separated string from env or proper list."""
        if isinstance(v, str):
            return [origin.strip() for origin in v.split(",") if origin.strip()]
        return v

    # ── File Upload ───────────────────────────────────────────────────────────
    max_upload_size_mb: int = 10
    upload_dir: str = "/tmp/finance_uploads"

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    # ── Future: Plaid ─────────────────────────────────────────────────────────
    plaid_client_id: str | None = None
    plaid_secret: str | None = None
    plaid_env: str = "sandbox"


@lru_cache
def get_settings() -> Settings:
    """
    Return cached Settings instance.

    Uses lru_cache so settings are parsed once at startup,
    not on every request. Cache is cleared in tests via
    get_settings.cache_clear().
    """
    return Settings()
