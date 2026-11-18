"""Paddle Billing Merchant of Record (MoR) Payment Rail Adapter.

Handles:
- Hosted checkout session generation.
- Strict HMAC-SHA256 signature verification against Paddle-Signature header.
- Replay attack prevention via timestamp drift validation.
- Idempotent event extraction for transaction.completed events.
"""

from datetime import UTC, datetime
import hashlib
import hmac
import json
import time
from typing import Any
from urllib.parse import urlparse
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


class PaddleBillingAdapter(IPaymentProvider):
    """Paddle Billing adapter for global multi-currency payments with automated tax compliance."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.api_key = settings.paddle_api_key
        self.webhook_secret = settings.paddle_webhook_secret_key
        self.is_sandbox = settings.paddle_sandbox
        self.base_url = (
            "https://sandbox-api.paddle.com" if self.is_sandbox else "https://api.paddle.com"
        )

    @property
    def provider_name(self) -> str:
        return "paddle"

    async def create_checkout_session(
        self,
        user: UserEntity,
        package: CreditPackageEntity,
        return_url: str | None = None,
    ) -> CheckoutSessionResult:
        """Initializes a Paddle checkout transaction."""
        custom_data = {
            "user_id": user.id,
            "package_id": package.id,
            "credits": package.credits,
        }

        if not self.api_key:
            raise ValueError(
                "Paddle API key is not configured. Please set JULIUS_PADDLE_API_KEY in .env, "
                "or switch to Mock Sandbox mode."
            )

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: dict[str, Any] = {
            "items": [
                {
                    "price_id": package.paddle_price_id or f"pri_{package.id}",
                    "quantity": 1,
                }
            ],
            "customer": {
                "email": user.email,
            },
            "custom_data": custom_data,
        }

        # Validate return_url: Paddle rejects localhost/127.0.0.1 as unapproved checkout domains
        if return_url:
            parsed = urlparse(return_url)
            is_local = (
                parsed.hostname in ("localhost", "127.0.0.1")
                or (parsed.hostname and parsed.hostname.endswith(".local"))
            )
            if not is_local:
                payload["checkout"] = {"url": return_url}

        try:
            async with httpx.AsyncClient(timeout=15.0) as client:
                resp = await client.post(
                    f"{self.base_url}/transactions",
                    headers=headers,
                    json=payload,
                )

                # If Paddle rejected custom checkout url domain, retry without checkout.url
                if resp.status_code == 400 and "checkout" in payload:
                    try:
                        err_code = resp.json().get("error", {}).get("code")
                    except Exception:
                        err_code = None
                    if err_code == "transaction_checkout_url_domain_is_not_approved":
                        logger.info("retrying_paddle_transaction_without_custom_checkout_url")
                        payload.pop("checkout", None)
                        resp = await client.post(
                            f"{self.base_url}/transactions",
                            headers=headers,
                            json=payload,
                        )

                if resp.status_code in (200, 201):
                    data = resp.json().get("data", {})
                    checkout_url = (
                        data.get("checkout", {}).get("url")
                        or f"https://sandbox-checkout.paddle.com/{data.get('id')}"
                    )
                    return CheckoutSessionResult(
                        checkout_url=checkout_url,
                        order_id=data.get("id"),
                        provider=self.provider_name,
                        currency="USD",
                        amount=package.price_usd_cents,
                        metadata=custom_data,
                    )

                # Extract exact error detail from Paddle API
                try:
                    err_info = resp.json().get("error", {})
                    detail = err_info.get("detail") or err_info.get("message") or resp.text
                except Exception:
                    detail = resp.text

                logger.warning(
                    "paddle_transaction_create_failed",
                    status=resp.status_code,
                    detail=detail,
                )
                raise ValueError(f"Paddle error ({resp.status_code}): {detail}")
        except ValueError:
            raise
        except Exception as exc:
            logger.warning("paddle_api_call_exception", error=str(exc))
            raise ValueError(f"Paddle connection failed: {exc}") from exc

    async def verify_and_parse_webhook(
        self,
        raw_body: bytes,
        headers: dict[str, str],
    ) -> WebhookEvent | None:
        """Verifies Paddle-Signature HMAC-SHA256 and extracts credit fulfillment event."""
        sig_header = headers.get("paddle-signature") or headers.get("Paddle-Signature")
        if not sig_header:
            raise ValueError("Missing required Paddle-Signature header")

        # Parse 'ts=1671542400;h1=5d41402abc4b2a76b9719d911017c592...'
        parts = dict(part.split("=", 1) for part in sig_header.split(";") if "=" in part)
        ts = parts.get("ts")
        h1 = parts.get("h1")

        if not ts or not h1:
            raise ValueError(f"Malformed Paddle-Signature header format: {sig_header}")

        # Replay attack protection: ensure timestamp is within 5 minutes (300s)
        try:
            event_timestamp = int(ts)
            drift = abs(time.time() - event_timestamp)
            if drift > 300:
                raise ValueError(f"Webhook timestamp expired or clock drift exceeded ({drift:.0f}s)")
        except ValueError as err:
            if "clock drift" in str(err):
                raise
            raise ValueError(f"Invalid timestamp in Paddle-Signature: {ts}") from err

        # HMAC Verification: secret is required if configured
        if self.webhook_secret:
            signed_payload = f"{ts}:{raw_body.decode('utf-8', errors='replace')}".encode("utf-8")
            expected_sig = hmac.new(
                self.webhook_secret.encode("utf-8"),
                signed_payload,
                hashlib.sha256,
            ).hexdigest()

            if not hmac.compare_digest(expected_sig, h1):
                logger.error("paddle_signature_mismatch", expected=expected_sig[:8], got=h1[:8])
                raise ValueError("Paddle webhook HMAC signature mismatch")

        # Parse JSON event
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except Exception as exc:
            raise ValueError(f"Invalid JSON in Paddle webhook body: {exc}") from exc

        event_id = payload.get("event_id") or f"pad_evt_{uuid.uuid4().hex[:12]}"
        event_type = payload.get("event_type", "")
        data = payload.get("data", {})

        # Only process completed monetary transactions
        if event_type not in ("transaction.completed", "transaction.paid"):
            logger.info("paddle_unhandled_event_type", event_type=event_type)
            return None

        custom_data = data.get("custom_data", {})
        user_id = custom_data.get("user_id")
        if not user_id:
            logger.warning("paddle_webhook_missing_user_id", event_id=event_id)
            return None

        package_id = custom_data.get("package_id")
        credits_awarded = int(custom_data.get("credits", 0))

        # Extract payment amounts
        txn_id = str(data.get("id") or event_id)
        currency = str(data.get("currency_code", "USD")).upper()
        totals = data.get("details", {}).get("totals", {})
        amount = int(float(totals.get("total", totals.get("subtotal", 0))) * 100)

        return WebhookEvent(
            event_id=event_id,
            event_type=event_type,
            provider=self.provider_name,
            user_id=user_id,
            package_id=package_id,
            credits_awarded=credits_awarded,
            payment_id=txn_id,
            order_id=txn_id,
            amount=amount,
            currency=currency,
            status=PaymentStatus.COMPLETED,
            idempotency_key=f"paddle_{event_id}_{txn_id}",
            raw_payload=payload,
        )

