"""Payment Provider Factory.

Instantiates and returns the appropriate IPaymentProvider implementation
based on requested provider name or environment settings.
"""

from julius.config.settings import Settings, get_settings
from julius.infrastructure.payment.interface import IPaymentProvider
from julius.infrastructure.payment.mock_adapter import MockPaymentAdapter
from julius.infrastructure.payment.paddle_adapter import PaddleBillingAdapter
from julius.infrastructure.payment.razorpay_adapter import RazorpayAdapter


def get_payment_provider(
    provider_name: str | None = None,
    settings: Settings | None = None,
) -> IPaymentProvider:
    """Returns initialized payment gateway adapter."""
    active_settings = settings or get_settings()
    requested = (provider_name or active_settings.payment_provider_default).lower().strip()

    # If Paddle requested but no API key configured, fallback to mock sandbox
    if requested == "paddle":
        if active_settings.paddle_api_key:
            return PaddleBillingAdapter(settings=active_settings)
        return MockPaymentAdapter(settings=active_settings)

    # If Razorpay requested but no Key ID configured, fallback to mock sandbox
    if requested == "razorpay":
        if active_settings.razorpay_key_id:
            return RazorpayAdapter(settings=active_settings)
        return MockPaymentAdapter(settings=active_settings)

    return MockPaymentAdapter(settings=active_settings)

