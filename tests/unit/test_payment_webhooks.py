"""Unit Tests for Payment Provider Adapters and Webhook Verifications."""

import hashlib
import hmac
import json
import time
import pytest

from julius.config.settings import Settings
from julius.domain.models.billing import CreditPackageEntity, PaymentStatus
from julius.domain.models.user import UserEntity
from julius.infrastructure.payment.mock_adapter import MockPaymentAdapter
from julius.infrastructure.payment.paddle_adapter import PaddleBillingAdapter
from julius.infrastructure.payment.razorpay_adapter import RazorpayAdapter


@pytest.fixture
def test_settings():
    return Settings(
        paddle_api_key="pdl_test_apikey",
        paddle_webhook_secret_key="secret_paddle_hmac_key",
        paddle_sandbox=True,
        razorpay_key_id="rzp_test_12345",
        razorpay_key_secret="rzp_secret_secret",
        razorpay_webhook_secret="secret_razorpay_hmac_key",
    )


@pytest.fixture
def sample_user():
    return UserEntity(
        id="usr_buyer_1",
        email="buyer@example.com",
        full_name="Alex Buyer",
    )


@pytest.fixture
def sample_package():
    return CreditPackageEntity(
        id="creator_500",
        name="Creator Pack",
        credits=500,
        price_usd_cents=4000,
        price_inr_paise=299900,
        paddle_price_id="pri_creator_500",
    )


@pytest.mark.asyncio
async def test_paddle_webhook_signature_verification_success(test_settings):
    adapter = PaddleBillingAdapter(settings=test_settings)
    now_ts = int(time.time())

    payload = {
        "event_id": "evt_paddle_123",
        "event_type": "transaction.completed",
        "data": {
            "id": "txn_001",
            "currency_code": "USD",
            "details": {"totals": {"total": "40.00"}},
            "custom_data": {
                "user_id": "usr_buyer_1",
                "package_id": "creator_500",
                "credits": 500,
            },
        },
    }
    raw_body = json.dumps(payload).encode("utf-8")

    # Generate valid Paddle-Signature: ts=...;h1=...
    signed_payload = f"{now_ts}:{raw_body.decode('utf-8')}".encode("utf-8")
    h1 = hmac.new(
        test_settings.paddle_webhook_secret_key.encode("utf-8"),
        signed_payload,
        hashlib.sha256,
    ).hexdigest()

    headers = {"Paddle-Signature": f"ts={now_ts};h1={h1}"}

    event = await adapter.verify_and_parse_webhook(raw_body=raw_body, headers=headers)
    assert event is not None
    assert event.user_id == "usr_buyer_1"
    assert event.credits_awarded == 500
    assert event.payment_id == "txn_001"
    assert event.amount == 4000
    assert event.status == PaymentStatus.COMPLETED


@pytest.mark.asyncio
async def test_paddle_webhook_signature_mismatch_raises_error(test_settings):
    adapter = PaddleBillingAdapter(settings=test_settings)
    now_ts = int(time.time())
    raw_body = b'{"event_type": "transaction.completed"}'
    headers = {"Paddle-Signature": f"ts={now_ts};h1=tampered_invalid_signature"}

    with pytest.raises(ValueError, match="HMAC signature mismatch"):
        await adapter.verify_and_parse_webhook(raw_body=raw_body, headers=headers)


@pytest.mark.asyncio
async def test_paddle_webhook_replay_attack_rejected(test_settings):
    adapter = PaddleBillingAdapter(settings=test_settings)
    expired_ts = int(time.time()) - 600  # 10 minutes ago
    raw_body = b'{"event_type": "transaction.completed"}'
    headers = {"Paddle-Signature": f"ts={expired_ts};h1=some_hash"}

    with pytest.raises(ValueError, match="clock drift exceeded"):
        await adapter.verify_and_parse_webhook(raw_body=raw_body, headers=headers)


@pytest.mark.asyncio
async def test_razorpay_webhook_signature_verification_success(test_settings):
    adapter = RazorpayAdapter(settings=test_settings)

    payload = {
        "event": "order.paid",
        "account_id": "acc_rzp_99",
        "payload": {
            "payment": {
                "entity": {
                    "id": "pay_rzp_001",
                    "amount": 299900,
                    "currency": "INR",
                    "notes": {
                        "user_id": "usr_buyer_1",
                        "package_id": "creator_500",
                        "credits": "500",
                    },
                }
            },
            "order": {
                "entity": {
                    "id": "order_rzp_001",
                    "amount": 299900,
                }
            },
        },
    }
    raw_body = json.dumps(payload).encode("utf-8")

    # Generate valid X-Razorpay-Signature
    signature = hmac.new(
        test_settings.razorpay_webhook_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()

    headers = {"X-Razorpay-Signature": signature}

    event = await adapter.verify_and_parse_webhook(raw_body=raw_body, headers=headers)
    assert event is not None
    assert event.user_id == "usr_buyer_1"
    assert event.credits_awarded == 500
    assert event.payment_id == "pay_rzp_001"
    assert event.amount == 299900
    assert event.currency == "INR"


@pytest.mark.asyncio
async def test_mock_payment_adapter_checkout_and_webhook(test_settings, sample_user, sample_package):
    adapter = MockPaymentAdapter(settings=test_settings)

    checkout = await adapter.create_checkout_session(sample_user, sample_package)
    assert checkout.provider == "mock"
    assert checkout.amount == sample_package.price_usd_cents

    webhook_payload = json.dumps({
        "user_id": sample_user.id,
        "payment_id": "mock_pay_99",
        "credits": sample_package.credits,
        "amount": sample_package.price_usd_cents,
        "currency": "USD",
    }).encode("utf-8")

    event = await adapter.verify_and_parse_webhook(webhook_payload, headers={})
    assert event is not None
    assert event.user_id == sample_user.id
    assert event.credits_awarded == 500
    assert event.payment_id == "mock_pay_99"


@pytest.mark.asyncio
async def test_razorpay_client_signature_verification(test_settings):
    adapter = RazorpayAdapter(settings=test_settings)

    order_id = "order_rzp_test_123"
    payment_id = "pay_rzp_test_456"

    # Compute valid signature
    msg = f"{order_id}|{payment_id}".encode("utf-8")
    secret = test_settings.razorpay_key_secret.encode("utf-8")
    valid_sig = hmac.new(secret, msg, hashlib.sha256).hexdigest()

    # Success case
    assert adapter.verify_payment_signature(order_id, payment_id, valid_sig) is True

    # Tampered signature case
    assert adapter.verify_payment_signature(order_id, payment_id, "invalid_sig_abc123") is False

    # Tampered order_id case
    assert adapter.verify_payment_signature("order_tampered", payment_id, valid_sig) is False


@pytest.mark.asyncio
async def test_razorpay_create_checkout_validations(test_settings, sample_user, sample_package):
    adapter = RazorpayAdapter(settings=test_settings)

    # 1. Minimum amount validation
    low_amount_pkg = sample_package.model_copy(update={"price_inr_paise": 50})
    with pytest.raises(ValueError, match="Minimum order amount for Razorpay is 100 paise"):
        await adapter.create_checkout_session(sample_user, low_amount_pkg)

    # 2. Missing credentials validation
    unconfigured_settings = test_settings.model_copy(
        update={"razorpay_key_id": None, "razorpay_key_secret": None}
    )
    unconfigured_adapter = RazorpayAdapter(settings=unconfigured_settings)
    with pytest.raises(ValueError, match="Razorpay Key ID and Secret are not configured"):
        await unconfigured_adapter.create_checkout_session(sample_user, sample_package)



