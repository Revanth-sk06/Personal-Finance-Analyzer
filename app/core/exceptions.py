"""
app/core/exceptions.py — Custom exception hierarchy.

All domain exceptions inherit from FinanceBaseError.
FastAPI exception handlers are registered in main.py.
"""

from typing import Any


class FinanceBaseError(Exception):
    """Base class for all application exceptions."""

    def __init__(
        self,
        message: str,
        status_code: int = 500,
        error_code: str = "INTERNAL_ERROR",
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}
        super().__init__(message)


# ── Authentication & Authorization ────────────────────────────────────────────

class AuthenticationError(FinanceBaseError):
    """Raised when authentication fails (invalid credentials, expired token)."""

    def __init__(self, message: str = "Authentication failed") -> None:
        super().__init__(message, status_code=401, error_code="AUTHENTICATION_FAILED")


class AuthorizationError(FinanceBaseError):
    """Raised when an authenticated user lacks permission for a resource."""

    def __init__(self, message: str = "Access denied") -> None:
        super().__init__(message, status_code=403, error_code="AUTHORIZATION_DENIED")


class TokenExpiredError(FinanceBaseError):
    """Raised when a JWT token has expired."""

    def __init__(self) -> None:
        super().__init__("Token has expired", status_code=401, error_code="TOKEN_EXPIRED")


# ── Resource Errors ───────────────────────────────────────────────────────────

class NotFoundError(FinanceBaseError):
    """Raised when a requested resource does not exist."""

    def __init__(self, resource: str, resource_id: str | None = None) -> None:
        msg = f"{resource} not found"
        if resource_id:
            msg = f"{resource} with id '{resource_id}' not found"
        super().__init__(msg, status_code=404, error_code="RESOURCE_NOT_FOUND")


class ConflictError(FinanceBaseError):
    """Raised when a create/update operation conflicts with existing data."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=409, error_code="RESOURCE_CONFLICT")


# ── Validation Errors ─────────────────────────────────────────────────────────

class ValidationError(FinanceBaseError):
    """Raised when business-level validation fails (beyond Pydantic schema)."""

    def __init__(self, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(
            message, status_code=422, error_code="VALIDATION_ERROR", details=details
        )


class FileUploadError(FinanceBaseError):
    """Raised when CSV/file upload processing fails."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=400, error_code="FILE_UPLOAD_ERROR")


# ── Agent & LLM Errors ────────────────────────────────────────────────────────

class AgentError(FinanceBaseError):
    """Raised when a Phidata agent encounters an unrecoverable error."""

    def __init__(self, agent_name: str, message: str) -> None:
        super().__init__(
            f"Agent '{agent_name}' failed: {message}",
            status_code=500,
            error_code="AGENT_ERROR",
            details={"agent": agent_name},
        )


class LLMError(FinanceBaseError):
    """Raised when Claude API returns an error or unexpected response."""

    def __init__(self, message: str) -> None:
        super().__init__(
            f"LLM error: {message}", status_code=503, error_code="LLM_ERROR"
        )


class RateLimitError(FinanceBaseError):
    """Raised when the user exceeds API rate limits."""

    def __init__(self, retry_after_seconds: int = 60) -> None:
        super().__init__(
            "Rate limit exceeded",
            status_code=429,
            error_code="RATE_LIMIT_EXCEEDED",
            details={"retry_after_seconds": retry_after_seconds},
        )


# ── Database Errors ───────────────────────────────────────────────────────────

class DatabaseError(FinanceBaseError):
    """Raised when a database operation fails unexpectedly."""

    def __init__(self, message: str = "Database operation failed") -> None:
        super().__init__(message, status_code=500, error_code="DATABASE_ERROR")


# ── Analysis Errors ───────────────────────────────────────────────────────────

class AnalysisRunNotFoundError(NotFoundError):
    """Raised when an analysis run ID does not exist for the current user."""

    def __init__(self, run_id: str) -> None:
        super().__init__("AnalysisRun", run_id)


class AnalysisAlreadyRunningError(FinanceBaseError):
    """Raised when user tries to start a second analysis while one is running."""

    def __init__(self) -> None:
        super().__init__(
            "An analysis is already in progress. Wait for it to complete.",
            status_code=409,
            error_code="ANALYSIS_ALREADY_RUNNING",
        )
