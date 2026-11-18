"""Billing & Credit Domain Entity Models.

Defines core business entities for credit wallets, double-entry audit ledgers,
two-phase reservations, credit packages, and payment transactions.
"""

from datetime import UTC, datetime
from enum import Enum
from typing import Any
import uuid

from pydantic import BaseModel, ConfigDict, Field


def _utc_now() -> datetime:
    return datetime.now(UTC)


class TransactionType(str, Enum):
    """Classification of credit movements in the immutable ledger."""

    PURCHASE = "PURCHASE"
    PROMOTION = "PROMOTION"
    RESERVATION = "RESERVATION"
    CAPTURE = "CAPTURE"
    RELEASE = "RELEASE"
    REFUND = "REFUND"
    ADJUSTMENT = "ADJUSTMENT"


class ReservationStatus(str, Enum):
    """Lifecycle states of a credit hold during video processing."""

    ACTIVE = "ACTIVE"
    PARTIALLY_CAPTURED = "PARTIALLY_CAPTURED"
    CAPTURED = "CAPTURED"
    RELEASED = "RELEASED"
    CANCELLED = "CANCELLED"


class PaymentStatus(str, Enum):
    """Lifecycle states of external monetary checkouts."""

    PENDING = "PENDING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"


class CreditWalletEntity(BaseModel):
    """Domain model representing a user's credit balance and lifetime counters."""

    model_config = ConfigDict(frozen=False)

    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description="Unique wallet identifier",
    )
    user_id: str = Field(description="Foreign key to user account")
    available_balance: int = Field(
        default=0,
        ge=0,
        description="Liquid credits available for new job reservations",
    )
    reserved_balance: int = Field(
        default=0,
        ge=0,
        description="Credits currently locked in active processing jobs",
    )
    lifetime_purchased: int = Field(
        default=0,
        ge=0,
        description="Sum of all purchased credits awarded",
    )
    lifetime_consumed: int = Field(
        default=0,
        ge=0,
        description="Sum of all credits permanently captured for rendered reels",
    )
    lifetime_promotional: int = Field(
        default=0,
        ge=0,
        description="Sum of all promotional or gift credits awarded",
    )
    version: int = Field(
        default=1,
        description="Optimistic locking version counter",
    )
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)


class CreditLedgerEntity(BaseModel):
    """Immutable audit trail record for every credit modification."""

    model_config = ConfigDict(frozen=False)

    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description="Unique ledger entry identifier",
    )
    wallet_id: str = Field(description="Wallet affected by this entry")
    user_id: str = Field(description="User owner identifier")
    amount: int = Field(
        description="Signed change in available or reserved balance",
    )
    balance_after: int = Field(
        description="Available balance snapshot immediately following this entry",
    )
    transaction_type: TransactionType = Field(
        description="Classification of transaction",
    )
    reference_id: str | None = Field(
        default=None,
        description="Associated external entity (job_id, clip_id, payment_id)",
    )
    idempotency_key: str = Field(
        description="Cryptographic or unique key preventing duplicate posting",
    )
    description: str = Field(
        default="",
        description="Human-readable explanation of credit movement",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Arbitrary contextual metadata",
    )
    created_at: datetime = Field(default_factory=_utc_now)


class CreditReservationEntity(BaseModel):
    """Two-phase hold tracking credits reserved for in-flight video pipeline jobs."""

    model_config = ConfigDict(frozen=False)

    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description="Unique reservation identifier",
    )
    wallet_id: str = Field(description="User wallet identifier")
    user_id: str = Field(description="User identifier")
    job_id: str = Field(description="Target video processing job ID")
    amount_reserved: int = Field(
        ge=0,
        description="Initial upfront credit reservation",
    )
    amount_captured: int = Field(
        default=0,
        ge=0,
        description="Total credits permanently captured for rendered clips",
    )
    amount_released: int = Field(
        default=0,
        ge=0,
        description="Credits released back to available balance",
    )
    status: ReservationStatus = Field(
        default=ReservationStatus.ACTIVE,
        description="Current state of this reservation",
    )
    idempotency_key: str = Field(
        description="Unique submission key for idempotent reservation",
    )
    expires_at: datetime | None = Field(
        default=None,
        description="Optional timeout after which orphaned holds can be auto-released",
    )
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)

    @property
    def remaining_held(self) -> int:
        """Credits still locked in this reservation."""
        return max(0, self.amount_reserved - self.amount_captured - self.amount_released)


class CreditPackageEntity(BaseModel):
    """Predefined credit bundle available for user purchase."""

    model_config = ConfigDict(frozen=False)

    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description="Package slug / unique identifier",
    )
    name: str = Field(description="Display title (Starter, Creator, Pro, Studio)")
    credits: int = Field(gt=0, description="Number of video credits awarded")
    price_usd_cents: int = Field(ge=0, description="Price in USD cents (e.g. 1000 = $10.00)")
    price_inr_paise: int = Field(ge=0, description="Price in INR paise (e.g. 79900 = ₹799.00)")
    paddle_price_id: str | None = Field(default=None, description="Paddle product/price ID")
    badge: str | None = Field(default=None, description="Marketing highlight (e.g. 'Popular')")
    is_active: bool = Field(default=True, description="Whether package is purchasable")
    sort_order: int = Field(default=0, description="Display sorting priority")
    created_at: datetime = Field(default_factory=_utc_now)


class PaymentTransactionEntity(BaseModel):
    """Monetary checkout transaction audit record."""

    model_config = ConfigDict(frozen=False)

    id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description="Internal payment transaction UUID",
    )
    user_id: str = Field(description="User who initiated payment")
    package_id: str | None = Field(default=None, description="Purchased package identifier")
    provider: str = Field(description="Payment gateway (paddle, razorpay, mock)")
    provider_order_id: str | None = Field(default=None, description="External checkout/order ID")
    provider_payment_id: str | None = Field(default=None, description="External transaction ID")
    idempotency_key: str = Field(description="Unique key ensuring single fulfillment")
    amount: int = Field(ge=0, description="Amount in minor units (cents or paise)")
    currency: str = Field(default="USD", description="ISO 4217 currency code")
    credits_awarded: int = Field(ge=0, description="Credits fulfilled into wallet")
    status: PaymentStatus = Field(default=PaymentStatus.PENDING, description="Current payment status")
    metadata: dict[str, Any] = Field(default_factory=dict, description="Gateway payload metadata")
    created_at: datetime = Field(default_factory=_utc_now)
    updated_at: datetime = Field(default_factory=_utc_now)

