"""Mock Payment Rail Adapter for Local Development and Automated Testing.

Simulates instant checkout creation and webhook callbacks without external network calls.
"""

from datetime import UTC, datetime
import json
import uuid

from julius.config.settings import Settings
from julius.domain.models.billing import CreditPackageEntity, PaymentStatus
from julius.domain.models.user import UserEntity
from julius.infrastructure.payment.interface import (
    CheckoutSessionResult,
    IPaymentProvider,
    WebhookEvent,
)


class MockPaymentAdapter(IPaymentProvider):
    """Zero-dependency sandbox payment adapter."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def provider_name(self) -> str:
        return "mock"

    async def create_checkout_session(
        self,
        user: UserEntity,
        package: CreditPackageEntity,
        return_url: str | None = None,
    ) -> CheckoutSessionResult:
        """Returns a simulated checkout session."""
        order_id = f"mock_ord_{uuid.uuid4().hex[:12]}"
        return CheckoutSessionResult(
            checkout_url=return_url or f"/settings/billing?mock_order={order_id}",
            order_id=order_id,
            provider=self.provider_name,
            currency="USD",
            amount=package.price_usd_cents,
            client_token="mock_client_token",
            metadata={
                "user_id": user.id,
                "package_id": package.id,
                "credits": package.credits,
            },
        )

    async def verify_and_parse_webhook(
        self,
        raw_body: bytes,
        headers: dict[str, str],
    ) -> WebhookEvent | None:
        """Parses simulated test webhook payload."""
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise ValueError(f"Invalid JSON in mock webhook: {exc}") from exc

        user_id = payload.get("user_id")
        if not user_id:
            raise ValueError("Mock webhook payload requires 'user_id'")

        payment_id = payload.get("payment_id") or f"mock_pay_{uuid.uuid4().hex[:12]}"
        credits = int(payload.get("credits", 100))
        package_id = payload.get("package_id")

        return WebhookEvent(
            event_id=f"mock_evt_{uuid.uuid4().hex[:12]}",
            event_type="mock.payment.completed",
            provider=self.provider_name,
            user_id=user_id,
            package_id=package_id,
            credits_awarded=credits,
            payment_id=payment_id,
            order_id=payload.get("order_id"),
            amount=int(payload.get("amount", 1000)),
            currency=str(payload.get("currency", "USD")),
            status=PaymentStatus.COMPLETED,
            idempotency_key=f"mock_{payment_id}",
            raw_payload=payload,
        )

