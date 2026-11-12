"""Authentication and User Account Request/Response Schemas.

Defines Pydantic models for user registration, authentication, session tokens,
profile updates, and password lifecycle management.
"""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class SignUpRequest(BaseModel):
    """Payload for registering a new user account."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(description="User's unique email address")
    password: str = Field(min_length=8, max_length=128, description="Plain text password (min 8 chars)")
    full_name: str | None = Field(default=None, max_length=128, description="User's full display name")


class SignInRequest(BaseModel):
    """Payload for user sign in."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(description="User's account email address")
    password: str = Field(min_length=1, max_length=128, description="Account password")


class UserResponse(BaseModel):
    """Public user identity schema."""

    model_config = ConfigDict(from_attributes=True)

    id: str = Field(description="Unique user ID")
    email: str = Field(description="User's email address")
    full_name: str | None = Field(default=None, description="Display name")
    avatar_url: str | None = Field(default=None, description="Avatar image URL")
    google_sub: str | None = Field(default=None, description="Google account subject ID")
    is_verified: bool = Field(description="Whether the user's email is confirmed")
    created_at: datetime = Field(description="Account creation timestamp")


class GoogleAuthRequest(BaseModel):
    """Payload containing Google OAuth credential."""

    model_config = ConfigDict(extra="ignore")

    credential: str = Field(
        description="Google ID token (JWT) returned by Google Identity Services / OneTap"
    )


class DevMockAuthRequest(BaseModel):
    """Payload for strictly gated local developer auth simulation."""

    model_config = ConfigDict(extra="ignore")

    email: EmailStr = Field(description="Mock user email address")
    full_name: str | None = Field(default=None, description="Mock user display name")


class AuthResponse(BaseModel):
    """Response returned upon successful authentication."""

    user: UserResponse = Field(description="User profile details")
    token: str = Field(description="JWT bearer session token")
    token_type: str = Field(default="bearer", description="Token scheme type")


class ForgotPasswordRequest(BaseModel):
    """Payload for initiating password recovery."""

    model_config = ConfigDict(extra="forbid")

    email: EmailStr = Field(description="Registered account email address")


class ResetPasswordRequest(BaseModel):
    """Payload for setting a new password using a reset token."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(description="Password reset security token")
    new_password: str = Field(
        min_length=8, max_length=128, description="New account password (min 8 chars)"
    )


class VerifyEmailRequest(BaseModel):
    """Payload for verifying an email address via token."""

    model_config = ConfigDict(extra="forbid")

    token: str = Field(description="Email verification security token")


class UpdateProfileRequest(BaseModel):
    """Payload for updating user profile information."""

    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(default=None, max_length=128, description="New display name")


class UpdatePasswordRequest(BaseModel):
    """Payload for updating account password."""

    model_config = ConfigDict(extra="forbid")

    current_password: str = Field(description="Current valid account password")
    new_password: str = Field(
        min_length=8, max_length=128, description="New account password (min 8 chars)"
    )

