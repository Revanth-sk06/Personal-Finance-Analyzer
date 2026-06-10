"""
app/api/dependencies.py — FastAPI dependency injection container.

Provides reusable dependencies for:
- Database session (get_db)
- Current authenticated user (get_current_user)
- Settings injection
"""

import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import Settings, get_settings
from app.core.exceptions import AuthenticationError, TokenExpiredError
from app.core.security import get_subject_from_token
from app.db.models.user import User
from app.db.session import get_db

# ── Security Scheme ───────────────────────────────────────────────────────────
bearer_scheme = HTTPBearer(auto_error=False)


# ── Type Aliases (for cleaner route signatures) ───────────────────────────────
DBSession = Annotated[AsyncSession, Depends(get_db)]
AppSettings = Annotated[Settings, Depends(get_settings)]


# ── Auth Dependency ───────────────────────────────────────────────────────────
async def get_current_user(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
    db: DBSession,
) -> User:
    """
    Extract and validate JWT bearer token, returning the authenticated User.

    Raises 401 if token is missing, expired, or invalid.
    Raises 403 if user account is inactive.
    """
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required. Provide a Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        user_id_str = get_subject_from_token(credentials.credentials)
        user_id = uuid.UUID(user_id_str)
    except (TokenExpiredError, AuthenticationError, ValueError) as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(e),
            headers={"WWW-Authenticate": "Bearer"},
        ) from e

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive",
        )

    return user


# Convenience alias for routes
CurrentUser = Annotated[User, Depends(get_current_user)]
