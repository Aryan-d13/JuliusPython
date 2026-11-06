"""User Domain Entity Model.

Defines the core user entity representing an authenticated account within Julius.
"""

from datetime import UTC, datetime
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field


def _utc_now() -> datetime:
    return datetime.now(UTC)


class UserEntity(BaseModel):
    """Domain model representing a registered Julius user."""

    model_config = ConfigDict(frozen=False)

    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description="Unique user identifier",
    )
    email: EmailStr = Field(description="Normalized email address")
    hashed_password: str = Field(description="Cryptographically hashed password (bcrypt)")
    full_name: str | None = Field(default=None, description="Display or full legal name")
    is_verified: bool = Field(default=False, description="Email verification state")
    is_active: bool = Field(default=True, description="Account active state")
    created_at: datetime = Field(default_factory=_utc_now, description="Account creation timestamp")
    updated_at: datetime = Field(default_factory=_utc_now, description="Last account update timestamp")

