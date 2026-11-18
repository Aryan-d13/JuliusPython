"""Pydantic DTO Request & Response Schemas for Credit Billing Endpoints."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class CreditBalanceResponse(BaseModel):
    """User credit balance metrics."""

    wallet_id: str
    user_id: str
    available_balance: int = Field(ge=0, description="Credits available for new job submissions")
    reserved_balance: int = Field(ge=0, description="Credits currently locked in active jobs")
    total_balance: int = Field(ge=0, description="Sum of available and reserved credits")
    lifetime_purchased: int = Field(ge=0, description="Total credits ever purchased")
    lifetime_consumed: int = Field(ge=0, description="Total credits permanently deducted for clips")
    lifetime_promotional: int = Field(ge=0, description="Total promotional bonus credits awarded")
    cost_per_reel: int = Field(default=10, description="Standard credit cost per rendered clip")


class CreditPackageResponse(BaseModel):
    """Purchasable credit package option."""

    id: str
    name: str
    credits: int
    price_usd_cents: int
    price_inr_paise: int
    price_usd_formatted: str
    price_inr_formatted: str
    price_per_clip_usd: float
    badge: str | None = None
    paddle_price_id: str | None = None


class CreditEstimateRequest(BaseModel):
    """Payload to estimate credit consumption for proposed job."""

    target_clip_count: int = Field(default=5, ge=1, le=50)


class CreditEstimateResponse(BaseModel):
    """Cost estimation breakdown for job submission."""

    target_clip_count: int
    credits_per_reel: int
    estimated_credits: int
    has_sufficient_credits: bool
    available_balance: int


class CreateCheckoutRequest(BaseModel):
    """Payload to initiate credit purchase checkout."""

    package_id: str = Field(description="Selected package slug (e.g. starter_100, creator_500)")
    provider: str | None = Field(default=None, description="Preferred gateway: 'paddle' or 'razorpay'")
    return_url: str | None = Field(default=None, description="Post-payment redirect URL")


class CreateCheckoutResponse(BaseModel):
    """Checkout session response payload."""

    checkout_url: str | None = None
    order_id: str | None = None
    provider: str
    currency: str
    amount: int
    client_token: str | None = None
    package_id: str
    credits: int


class LedgerEntryResponse(BaseModel):
    """Single item in the credit audit ledger."""

    id: str
    amount: int
    balance_after: int
    transaction_type: str
    reference_id: str | None = None
    description: str
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime


class LedgerHistoryResponse(BaseModel):
    """Paginated ledger transaction audit history."""

    items: list[LedgerEntryResponse]
    total: int
    limit: int
    offset: int


class AdminCreditAdjustRequest(BaseModel):
    """Administrative manual credit adjustment payload."""

    user_id: str
    amount: int = Field(description="Credits delta (+100 to add, -50 to subtract)")
    reason: str = Field(description="Operational justification for audit logging")


class AdminReconcileResponse(BaseModel):
    """Wallet ledger reconciliation report."""

    user_id: str
    status: str
    wallet_available: int
    calculated_available: int
    wallet_reserved: int
    calculated_reserved: int
    discrepancy_amount: int
    total_ledger_records: int


class RazorpayVerifyPaymentRequest(BaseModel):
    """Payload to verify Razorpay checkout signature."""

    razorpay_order_id: str = Field(description="Razorpay Order ID")
    razorpay_payment_id: str = Field(description="Razorpay Payment ID")
    razorpay_signature: str = Field(description="Cryptographic HMAC-SHA256 signature from Razorpay")


class RazorpayVerifyPaymentResponse(BaseModel):
    """Verification result and balance response."""

    success: bool
    order_id: str
    payment_id: str
    credits_awarded: int
    available_balance: int

