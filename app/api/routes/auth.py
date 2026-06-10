"""
app/api/routes/auth.py — Authentication endpoints.

POST /auth/register   — Create user account
POST /auth/token      — Login and issue JWT pair
POST /auth/refresh    — Refresh access token
POST /auth/api-key    — Generate an API key for the current user
"""

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import CurrentUser, DBSession
from app.core.exceptions import ConflictError
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    generate_api_key,
    hash_password,
    verify_password,
)
from app.db.models.user import User
from app.schemas.user import (
    APIKeyResponse,
    TokenRefreshRequest,
    TokenResponse,
    UserCreate,
    UserResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account",
)
async def register(payload: UserCreate, db: DBSession) -> UserResponse:
    """
    Create a new user account.

    - Checks for duplicate email
    - Hashes password with bcrypt
    - Returns user profile (no password/key in response)
    """
    # Check for duplicate email
    existing = await db.execute(
        select(User).where(User.email == payload.email.lower())
    )
    if existing.scalar_one_or_none():
        raise ConflictError(f"Email '{payload.email}' is already registered")

    user = User(
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return UserResponse.model_validate(user)


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Login and receive JWT access + refresh tokens",
)
async def login(
    email: str,
    password: str,
    db: DBSession,
) -> TokenResponse:
    """
    Authenticate with email/password and receive JWT token pair.

    Access token expires in 15 minutes.
    Refresh token expires in 7 days.
    """
    result = await db.execute(
        select(User).where(User.email == email.lower(), User.is_active == True)  # noqa: E712
    )
    user = result.scalar_one_or_none()

    if not user or not verify_password(password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    from app.config import get_settings
    settings = get_settings()

    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        refresh_token=create_refresh_token(str(user.id)),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post(
    "/refresh",
    response_model=TokenResponse,
    summary="Refresh an expired access token",
)
async def refresh_token(
    payload: TokenRefreshRequest,
    db: DBSession,
) -> TokenResponse:
    """Exchange a valid refresh token for a new access token."""
    token_data = decode_token(payload.refresh_token, expected_type="refresh")
    user_id = token_data["sub"]

    result = await db.execute(
        select(User).where(User.id == user_id, User.is_active == True)  # noqa: E712
    )
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive",
        )

    from app.config import get_settings
    settings = get_settings()

    return TokenResponse(
        access_token=create_access_token(str(user.id)),
        refresh_token=create_refresh_token(str(user.id)),
        expires_in=settings.access_token_expire_minutes * 60,
    )


@router.post(
    "/api-key",
    response_model=APIKeyResponse,
    summary="Generate a new API key for the authenticated user",
)
async def generate_user_api_key(
    current_user: CurrentUser,
    db: DBSession,
) -> APIKeyResponse:
    """
    Generate a new API key.

    The raw key is returned ONCE and never stored.
    Only the SHA-256 hash is persisted.
    """
    raw_key, hashed_key = generate_api_key()
    current_user.api_key_hash = hashed_key
    db.add(current_user)

    return APIKeyResponse(
        api_key=raw_key,
        prefix=raw_key[:12],  # First 12 chars for display/identification
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Get current authenticated user's profile",
)
async def get_me(current_user: CurrentUser) -> UserResponse:
    """Return the current user's profile."""
    return UserResponse.model_validate(current_user)
