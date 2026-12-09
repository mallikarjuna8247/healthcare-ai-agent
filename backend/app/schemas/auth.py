"""Authentication schemas."""

from datetime import datetime
from uuid import UUID


from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserLogin(BaseModel):
    """User login request."""

    email: EmailStr = Field(..., description="User email address")
    password: str = Field(..., min_length=8, max_length=128, description="User password")


class UserRegister(BaseModel):
    """Public patient registration request."""

    email: EmailStr = Field(..., description="User email address")
    password: str = Field(
        ...,
        min_length=8,
        max_length=128,
        description="User password",
    )
    full_name: str | None = Field(
        None,
        max_length=255,
        description="User full name",
    )


class Token(BaseModel):
    """Token response."""

    access_token: str = Field(..., description="JWT access token")
    token_type: str = Field("bearer", description="Token type")
    expires_in: int = Field(..., description="Token expiry in seconds")


class TokenPayload(BaseModel):
    """Token payload for refresh."""

    sub: str
    email: str
    role: str
    organization_id: str | None = None
    exp: int
    iat: int
    jti: str


class UserResponse(BaseModel):
    """User response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: EmailStr
    full_name: str | None
    role: str
    organization_id: UUID | None
    is_active: bool
    is_verified: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime


class UserUpdate(BaseModel):
    """User update request."""

    full_name: str | None = Field(None, max_length=255)
    password: str | None = Field(None, min_length=8, max_length=128)