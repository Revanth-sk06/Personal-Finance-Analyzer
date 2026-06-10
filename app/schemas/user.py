"""
app/schemas/user.py — Pydantic models for User request/response.
"""

import uuid
from datetime import datetime

from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    """Request body for user registration."""
    email: EmailStr
    password: str = Field(..., min_length=8, max_length=128)
    full_name: str | None = Field(None, max_length=255)


class UserResponse(BaseModel):
    """Public user representation — never includes password or API key."""
    id: uuid.UUID
    email: str
    full_name: str | None
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenResponse(BaseModel):
    """JWT token pair returned on successful login."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Access token TTL in seconds")


class TokenRefreshRequest(BaseModel):
    """Request body for token refresh endpoint."""
    refresh_token: str


class APIKeyResponse(BaseModel):
    """Returned once when an API key is generated. Raw key not stored."""
    api_key: str = Field(description="Store this securely — shown only once")
    prefix: str = Field(description="First 8 chars for identification")
