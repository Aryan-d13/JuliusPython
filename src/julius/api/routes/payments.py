"""Payment Webhook Ingestion & Billing Administration REST Routes.

Handles:
- Inbound cryptographic webhook verification for Paddle and Razorpay.
- Strict HMAC validation on raw request bytes.
- Idempotent wallet fulfillment preventing duplicate crediting.
- Administrative wallet inspection, manual adjustments, and ledger reconciliation.
"""

from typing import Annotated, Any
import uuid

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, status

from julius.api.dependencies import (
    get_billing_repository,
    get_credit_service,
    get_current_user,
    verify_api_key,
)
from julius.api.schemas.billing import (
    AdminCreditAdjustRequest,
    AdminReconcileResponse,
    CreditBalanceResponse,
    RazorpayVerifyPaymentRequest,
    RazorpayVerifyPaymentResponse,
)
from julius.core.logging import get_logger
from julius.domain.interfaces.billing_repository import IBillingRepository
from julius.domain.models.billing import PaymentStatus, PaymentTransactionEntity
from julius.domain.models.user import UserEntity
from julius.domain.services.credit_service import CreditService
from julius.infrastructure.payment.factory import get_payment_provider

logger = get_logger("julius.api.payments")

payments_router = APIRouter(prefix="/payments", tags=["Payments & Webhooks"])
admin_credits_router = APIRouter(prefix="/admin/credits", tags=["Admin Billing"])


@payments_router.post(
    "/webhook/{provider_name}",
    summary="Inbound webhook callback receiver for payment gateways",
)
async def handle_payment_webhook(
    provider_name: str,
    request: Request,
    credit_service: Annotated[CreditService, Depends(get_credit_service)],
    repo: Annotated[IBillingRepository, Depends(get_billing_repository)],
) -> dict[str, Any]:
    """Ingests raw webhook payload, cryptographically verifies signature, and fulfills wallet."""
    provider_slug = provider_name.lower().strip()
    try:
        provider = get_payment_provider(provider_name=provider_slug)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Unsupported payment provider: {provider_name}",
        ) from exc

    raw_body = await request.body()
    headers = dict(request.headers)

    try:
        event = await provider.verify_and_parse_webhook(raw_body=raw_body, headers=headers)
    except ValueError as val_err:
        logger.warning(
            "webhook_verification_failed",
            provider=provider_slug,
            error=str(val_err),
        )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_WEBHOOK_SIGNATURE", "message": str(val_err)}},
        ) from val_err

    if event is None:
        # Event successfully verified but not a billable completion (e.g. order.created)
        return {"received": True, "status": "ignored"}

    logger.info(
        "webhook_payment_verified",
        provider=provider_slug,
        event_id=event.event_id,
        user_id=event.user_id,
        credits=event.credits_awarded,
        payment_id=event.payment_id,
    )

    # 1. Update or record PaymentTransactionEntity
    existing_payment = await repo.get_payment_by_provider_order(
        provider=provider_slug,
        order_id=event.order_id or event.payment_id,
    )
    if existing_payment:
        existing_payment.status = PaymentStatus.COMPLETED
        existing_payment.provider_payment_id = event.payment_id
        await repo.update_payment(existing_payment)
    else:
        new_payment = PaymentTransactionEntity(
            id=uuid.uuid4().hex,
            user_id=event.user_id,
            package_id=event.package_id,
            provider=provider_slug,
            provider_order_id=event.order_id,
            provider_payment_id=event.payment_id,
            idempotency_key=event.idempotency_key,
            amount=event.amount,
            currency=event.currency,
            credits_awarded=event.credits_awarded,
            status=PaymentStatus.COMPLETED,
            metadata=event.raw_payload,
        )
        await repo.create_payment(new_payment)

    # 2. Idempotently fulfill wallet with purchased credits
    await credit_service.add_purchased_credits(
        user_id=event.user_id,
        payment_id=event.payment_id,
        amount=event.credits_awarded,
        idempotency_key=event.idempotency_key,
        metadata={
            "provider": provider_slug,
            "order_id": event.order_id,
            "event_id": event.event_id,
            "amount": event.amount,
            "currency": event.currency,
        },
    )

    return {
        "received": True,
        "event_id": event.event_id,
        "payment_id": event.payment_id,
        "credits_awarded": event.credits_awarded,
    }


@payments_router.post(
    "/verify/razorpay",
    response_model=RazorpayVerifyPaymentResponse,
    summary="Cryptographically verify Razorpay checkout signature and fulfill credits",
)
@payments_router.post(
    "/verify-payment",
    response_model=RazorpayVerifyPaymentResponse,
    summary="Standard alias for Razorpay signature verification endpoint",
)
async def verify_razorpay_payment(
    payload: RazorpayVerifyPaymentRequest,
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    credit_service: Annotated[CreditService, Depends(get_credit_service)],
    repo: Annotated[IBillingRepository, Depends(get_billing_repository)],
) -> RazorpayVerifyPaymentResponse:
    """Verifies HMAC-SHA256 signature for Razorpay checkout and fulfills credits into user wallet."""
    provider = get_payment_provider(provider_name="razorpay")
    if not hasattr(provider, "verify_payment_signature"):
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "CONFIG_ERROR", "message": "Razorpay adapter not available"}},
        )

    try:
        is_valid = provider.verify_payment_signature(
            order_id=payload.razorpay_order_id,
            payment_id=payload.razorpay_payment_id,
            signature=payload.razorpay_signature,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "VERIFICATION_ERROR", "message": str(exc)}},
        ) from exc

    if not is_valid:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_SIGNATURE", "message": "Payment signature verification failed"}},
        )

    # 1. Find the pending PaymentTransactionEntity
    payment = await repo.get_payment_by_provider_order(
        provider="razorpay",
        order_id=payload.razorpay_order_id,
    )
    if payment is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "ORDER_NOT_FOUND", "message": f"Order {payload.razorpay_order_id} not found"}},
        )

    # 2. Complete payment record and add credits
    if payment.status != PaymentStatus.COMPLETED:
        payment.status = PaymentStatus.COMPLETED
        payment.provider_payment_id = payload.razorpay_payment_id
        await repo.update_payment(payment)

        # Fulfill credits into wallet
        idempotency_key = f"rzp_verify_{payload.razorpay_payment_id}"
        updated_wallet = await credit_service.add_purchased_credits(
            user_id=payment.user_id,
            payment_id=payment.id,
            amount=payment.credits_awarded,
            idempotency_key=idempotency_key,
            metadata={
                "provider": "razorpay",
                "order_id": payload.razorpay_order_id,
                "payment_id": payload.razorpay_payment_id,
                "amount": payment.amount,
                "currency": payment.currency,
            },
        )
    else:
        wallet = await credit_service.get_wallet(payment.user_id)
        updated_wallet = wallet

    return RazorpayVerifyPaymentResponse(
        success=True,
        order_id=payload.razorpay_order_id,
        payment_id=payload.razorpay_payment_id,
        credits_awarded=payment.credits_awarded,
        available_balance=updated_wallet.available_balance,
    )


# =====================================================================
# Administrative Operations
# =====================================================================

@admin_credits_router.get(
    "/wallets/{user_id}",
    response_model=CreditBalanceResponse,
    summary="Inspect arbitrary user credit wallet",
)
async def admin_get_user_wallet(
    user_id: str,
    _auth: Annotated[bool, Depends(verify_api_key)],
    credit_service: Annotated[CreditService, Depends(get_credit_service)],
) -> CreditBalanceResponse:
    """Administrative retrieval of any user's balance and lifetime metrics."""
    summary = await credit_service.get_balance_summary(user_id)
    return CreditBalanceResponse(
        wallet_id=summary["wallet_id"],
        user_id=summary["user_id"],
        available_balance=summary["available_balance"],
        reserved_balance=summary["reserved_balance"],
        total_balance=summary["total_balance"],
        lifetime_purchased=summary["lifetime_purchased"],
        lifetime_consumed=summary["lifetime_consumed"],
        lifetime_promotional=summary["lifetime_promotional"],
        cost_per_reel=summary["cost_per_reel"],
    )


@admin_credits_router.post(
    "/adjust",
    response_model=CreditBalanceResponse,
    summary="Manually adjust user credit balance",
)
async def admin_adjust_user_credits(
    payload: AdminCreditAdjustRequest,
    _auth: Annotated[bool, Depends(verify_api_key)],
    credit_service: Annotated[CreditService, Depends(get_credit_service)],
) -> CreditBalanceResponse:
    """Manually adds or removes credits with administrative audit justification."""
    idempotency_key = f"admin_adj_{payload.user_id}_{uuid.uuid4().hex[:8]}"
    await credit_service.admin_adjust_credits(
        user_id=payload.user_id,
        delta=payload.amount,
        reason=payload.reason,
        admin_user_id="operator",
        idempotency_key=idempotency_key,
    )
    summary = await credit_service.get_balance_summary(payload.user_id)
    return CreditBalanceResponse(
        wallet_id=summary["wallet_id"],
        user_id=summary["user_id"],
        available_balance=summary["available_balance"],
        reserved_balance=summary["reserved_balance"],
        total_balance=summary["total_balance"],
        lifetime_purchased=summary["lifetime_purchased"],
        lifetime_consumed=summary["lifetime_consumed"],
        lifetime_promotional=summary["lifetime_promotional"],
        cost_per_reel=summary["cost_per_reel"],
    )


@admin_credits_router.post(
    "/reconcile/{user_id}",
    response_model=AdminReconcileResponse,
    summary="Audit wallet consistency against immutable ledger records",
)
async def admin_reconcile_wallet(
    user_id: str,
    _auth: Annotated[bool, Depends(verify_api_key)],
    credit_service: Annotated[CreditService, Depends(get_credit_service)],
) -> AdminReconcileResponse:
    """Compares wallet state against the sum of ledger transactions to prove mathematical balance."""
    report = await credit_service.reconcile_wallet(user_id)
    return AdminReconcileResponse(
        user_id=report["user_id"],
        status=report["status"],
        wallet_available=report["wallet_available"],
        calculated_available=report["calculated_available"],
        wallet_reserved=report["wallet_reserved"],
        calculated_reserved=report["calculated_reserved"],
        discrepancy_amount=report["discrepancy_amount"],
        total_ledger_records=report["total_ledger_records"],
    )

