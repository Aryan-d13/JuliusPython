"""Payment Gateway Provider Interfaces.

Defines the contract for creating checkout sessions and verifying/parsing
webhook callbacks across multiple payment gateways (Paddle, Razorpay, Mock).
"""

from abc import ABC, abstractmethod
from typing import Any

from pydantic import BaseModel, Field

from julius.domain.models.billing import CreditPackageEntity, PaymentStatus
from julius.domain.models.user import UserEntity


class CheckoutSessionResult(BaseModel):
    """Result of initializing an external payment checkout."""

    checkout_url: str | None = Field(
        default=None,
        description="Hosted checkout redirect URL (Paddle, etc.)",
    )
    order_id: str | None = Field(
        default=None,
        description="Provider order or session ID for client-side SDK (Razorpay order_id, etc.)",
    )
    provider: str = Field(description="Payment provider identifier")
    currency: str = Field(description="ISO currency code (USD, INR)")
    amount: int = Field(description="Charge amount in minor currency units (cents or paise)")
    client_token: str | None = Field(
        default=None,
        description="Public API key or client token needed by frontend SDK",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="Associated metadata",
    )


class WebhookEvent(BaseModel):
    """Standardized payment lifecycle event parsed from gateway webhooks."""

    event_id: str = Field(description="Gateway event UUID or signature nonce")
    event_type: str = Field(description="Raw event name (e.g. transaction.completed, order.paid)")
    provider: str = Field(description="Gateway name (paddle, razorpay, mock)")
    user_id: str = Field(description="Julius user account identifier")
    package_id: str | None = Field(default=None, description="Purchased package slug")
    credits_awarded: int = Field(ge=0, description="Credits to fulfill into user wallet")
    payment_id: str = Field(description="Unique payment/transaction ID from gateway")
    order_id: str | None = Field(default=None, description="Gateway order ID")
    amount: int = Field(ge=0, description="Amount in minor units")
    currency: str = Field(default="USD", description="Currency code")
    status: PaymentStatus = Field(description="Normalized payment status")
    idempotency_key: str = Field(description="Unique string ensuring single fulfillment")
    raw_payload: dict[str, Any] = Field(default_factory=dict, description="Raw JSON payload")


class IPaymentProvider(ABC):
    """Abstract interface for payment rail adapters."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Name identifier of this payment provider."""

    @abstractmethod
    async def create_checkout_session(
        self,
        user: UserEntity,
        package: CreditPackageEntity,
        return_url: str | None = None,
    ) -> CheckoutSessionResult:
        """Initializes a checkout order or session."""

    @abstractmethod
    async def verify_and_parse_webhook(
        self,
        raw_body: bytes,
        headers: dict[str, str],
    ) -> WebhookEvent | None:
        """Cryptographically verifies webhook signature and parses event payload.

        Returns None if event is unhandled or not a successful payment.
        Raises ValueError or SecurityError on invalid signature.
        """

