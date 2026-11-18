"""Razorpay Payment Rail Adapter for Indian Domestic INR & UPI Payments.

Handles:
- Order generation for Razorpay Standard Checkout SDK.
- HMAC-SHA256 webhook signature verification via X-Razorpay-Signature.
- Extraction of user metadata from Order Notes.
- Idempotent wallet fulfillment.
"""

import hashlib
import hmac
import json
from typing import Any
import uuid

import httpx

from julius.config.settings import Settings
from julius.core.logging import get_logger
from julius.domain.models.billing import CreditPackageEntity, PaymentStatus
from julius.domain.models.user import UserEntity
from julius.infrastructure.payment.interface import (
    CheckoutSessionResult,
    IPaymentProvider,
    WebhookEvent,
)

logger = get_logger(__name__)


class RazorpayAdapter(IPaymentProvider):
    """Razorpay payment gateway adapter for Indian INR payments (UPI, Cards, NetBanking)."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.key_id = settings.razorpay_key_id
        self.key_secret = settings.razorpay_key_secret
        self.webhook_secret = settings.razorpay_webhook_secret
        self.base_url = "https://api.razorpay.com/v1"

    @property
    def provider_name(self) -> str:
        return "razorpay"

    async def create_checkout_session(
        self,
        user: UserEntity,
        package: CreditPackageEntity,
        return_url: str | None = None,
    ) -> CheckoutSessionResult:
        """Creates a Razorpay Order for frontend SDK initiation."""
        if package.price_inr_paise < 100:
            raise ValueError("Minimum order amount for Razorpay is 100 paise (₹1.00)")

        if not self.key_id or not self.key_secret:
            raise ValueError(
                "Razorpay Key ID and Secret are not configured. Please set RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET in .env"
            )

        notes = {
            "user_id": user.id,
            "package_id": package.id,
            "credits": str(package.credits),
            "user_email": user.email,
        }

        payload: dict[str, Any] = {
            "amount": package.price_inr_paise,
            "currency": "INR",
            "receipt": f"rcpt_{uuid.uuid4().hex[:12]}",
            "notes": notes,
        }

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{self.base_url}/orders",
                    auth=(self.key_id, self.key_secret),
                    json=payload,
                )
                if resp.status_code in (200, 201):
                    order_data = resp.json()
                    return CheckoutSessionResult(
                        order_id=order_data["id"],
                        provider=self.provider_name,
                        currency="INR",
                        amount=order_data["amount"],
                        client_token=self.key_id,
                        metadata=notes,
                    )

                logger.warning(
                    "razorpay_order_create_failed",
                    status=resp.status_code,
                    body=resp.text,
                )

                try:
                    err_json = resp.json().get("error", {})
                    err_desc = err_json.get("description", resp.text)
                except Exception:
                    err_desc = resp.text

                if resp.status_code == 401 or "authentication failed" in err_desc.lower():
                    raise PermissionError(
                        "Razorpay Authentication Failed: Your Key ID or Key Secret was rejected by Razorpay. "
                        "Please verify your RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET in .env from your Razorpay Dashboard (Settings > API Keys)."
                    )

                raise RuntimeError(f"Razorpay Order Creation Failed ({resp.status_code}): {err_desc}")

        except (PermissionError, RuntimeError, ValueError):
            raise
        except Exception as exc:
            logger.error("razorpay_api_exception", error=str(exc))
            raise RuntimeError(f"Failed to connect to Razorpay API: {exc}") from exc

    def verify_payment_signature(
        self,
        order_id: str,
        payment_id: str,
        signature: str,
    ) -> bool:
        """Verifies Razorpay Standard Checkout payment signature HMAC-SHA256(order_id + '|' + payment_id, secret)."""
        if not self.key_secret:
            raise ValueError("Razorpay key secret is not configured in environment")

        message = f"{order_id}|{payment_id}".encode("utf-8")
        expected = hmac.new(
            self.key_secret.encode("utf-8"),
            message,
            hashlib.sha256,
        ).hexdigest()
        return hmac.compare_digest(expected, signature)

    async def verify_and_parse_webhook(
        self,
        raw_body: bytes,
        headers: dict[str, str],
    ) -> WebhookEvent | None:
        """Verifies X-Razorpay-Signature and parses order.paid or payment.captured event."""
        signature = headers.get("x-razorpay-signature") or headers.get("X-Razorpay-Signature")
        if not signature:
            raise ValueError("Missing required X-Razorpay-Signature header")

        if self.webhook_secret:
            expected_sig = hmac.new(
                self.webhook_secret.encode("utf-8"),
                raw_body,
                hashlib.sha256,
            ).hexdigest()

            if not hmac.compare_digest(expected_sig, signature):
                logger.error("razorpay_signature_mismatch", expected=expected_sig[:8], got=signature[:8])
                raise ValueError("Razorpay webhook HMAC signature mismatch")

        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise ValueError(f"Invalid JSON in Razorpay webhook body: {exc}") from exc

        event_name = payload.get("event", "")
        # Handle order.paid or payment.captured
        if event_name not in ("order.paid", "payment.captured"):
            logger.info("razorpay_unhandled_event", event=event_name)
            return None

        event_payload = payload.get("payload", {})
        payment_entity = event_payload.get("payment", {}).get("entity", {})
        order_entity = event_payload.get("order", {}).get("entity", {})

        notes = payment_entity.get("notes") or order_entity.get("notes") or {}
        user_id = notes.get("user_id")
        if not user_id:
            logger.warning("razorpay_webhook_missing_user_id_in_notes", payload=payload)
            return None

        package_id = notes.get("package_id")
        credits_awarded = int(notes.get("credits", 0))

        payment_id = payment_entity.get("id") or f"pay_{uuid.uuid4().hex[:12]}"
        order_id = order_entity.get("id") or payment_entity.get("order_id")
        amount = int(payment_entity.get("amount") or order_entity.get("amount") or 0)
        currency = str(payment_entity.get("currency") or order_entity.get("currency") or "INR").upper()

        return WebhookEvent(
            event_id=str(payload.get("account_id") or payment_id),
            event_type=event_name,
            provider=self.provider_name,
            user_id=user_id,
            package_id=package_id,
            credits_awarded=credits_awarded,
            payment_id=payment_id,
            order_id=order_id,
            amount=amount,
            currency=currency,
            status=PaymentStatus.COMPLETED,
            idempotency_key=f"razorpay_{payment_id}",
            raw_payload=payload,
        )

