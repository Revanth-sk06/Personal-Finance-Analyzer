"""
app/core/security.py — Authentication & authorization utilities.

Provides:
- Password hashing with bcrypt
- JWT access + refresh token creation/verification
- API key generation and hashing
"""

import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import get_settings
from app.core.exceptions import AuthenticationError, TokenExpiredError

# ── Password Hashing ──────────────────────────────────────────────────────────

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password with bcrypt."""
    return pwd_context.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a bcrypt hash."""
    return pwd_context.verify(plain_password, hashed_password)


# ── JWT Tokens ────────────────────────────────────────────────────────────────

def create_access_token(
    subject: str,
    extra_claims: dict[str, Any] | None = None,
) -> str:
    """
    Create a short-lived JWT access token.

    Args:
        subject: Typically the user UUID (str).
        extra_claims: Optional additional claims (e.g., {"role": "admin"}).

    Returns:
        Signed JWT string.
    """
    settings = get_settings()
    now = datetime.now(UTC)
    expire = now + timedelta(minutes=settings.access_token_expire_minutes)

    payload: dict[str, Any] = {
        "sub": subject,
        "iat": now,
        "exp": expire,
        "type": "access",
    }
    if extra_claims:
        payload.update(extra_claims)

    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(subject: str) -> str:
    """
    Create a long-lived JWT refresh token.

    Refresh tokens only carry 'sub' and 'type' — they cannot be used
    directly for API access, only to obtain a new access token.
    """
    settings = get_settings()
    now = datetime.now(UTC)
    expire = now + timedelta(days=settings.refresh_token_expire_days)

    payload: dict[str, Any] = {
        "sub": subject,
        "iat": now,
        "exp": expire,
        "type": "refresh",
    }

    return jwt.encode(payload, settings.jwt_secret_key, algorithm=settings.jwt_algorithm)


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """
    Decode and validate a JWT token.

    Args:
        token: Raw JWT string from Authorization header.
        expected_type: 'access' or 'refresh'.

    Returns:
        Decoded payload dict.

    Raises:
        TokenExpiredError: If the token has expired.
        AuthenticationError: If the token is invalid or wrong type.
    """
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.jwt_secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except JWTError as e:
        if "expired" in str(e).lower():
            raise TokenExpiredError() from e
        raise AuthenticationError(f"Invalid token: {e}") from e

    if payload.get("type") != expected_type:
        raise AuthenticationError(
            f"Expected token type '{expected_type}', got '{payload.get('type')}'"
        )

    return payload


def get_subject_from_token(token: str) -> str:
    """Extract the 'sub' (user_id) from a valid access token."""
    payload = decode_token(token, expected_type="access")
    subject = payload.get("sub")
    if not subject:
        raise AuthenticationError("Token missing 'sub' claim")
    return str(subject)


# ── API Key Management ────────────────────────────────────────────────────────

def generate_api_key() -> tuple[str, str]:
    """
    Generate a new API key and its hash.

    Returns:
        (raw_key, hashed_key) tuple.
        raw_key is shown to user ONCE — not stored.
        hashed_key is stored in the database.
    """
    raw_key = f"pfa_{secrets.token_urlsafe(40)}"
    hashed_key = _hash_api_key(raw_key)
    return raw_key, hashed_key


def _hash_api_key(raw_key: str) -> str:
    """SHA-256 hash an API key for storage. Fast enough for lookup, non-reversible."""
    return hashlib.sha256(raw_key.encode()).hexdigest()


def verify_api_key(raw_key: str, stored_hash: str) -> bool:
    """Verify a raw API key against its stored hash."""
    return secrets.compare_digest(_hash_api_key(raw_key), stored_hash)
