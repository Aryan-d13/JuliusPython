"""Credit Management REST API Routes.

Provides endpoints for:
- User wallet balance queries.
- Purchasable credit package catalog.
- Immutable ledger transaction history.
- Pre-submission cost estimation.
- Hosted checkout session generation (Paddle, Razorpay, Mock).
"""

from typing import Annotated
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status

from julius.api.dependencies import (
    get_billing_repository,
    get_credit_service,
    get_current_user,
    verify_api_key,
)
from julius.api.schemas.billing import (
    CreateCheckoutRequest,
    CreateCheckoutResponse,
    CreditBalanceResponse,
    CreditEstimateResponse,
    CreditPackageResponse,
    LedgerEntryResponse,
    LedgerHistoryResponse,
)
from julius.config.settings import Settings, get_settings
from julius.domain.interfaces.billing_repository import IBillingRepository
from julius.domain.models.billing import PaymentStatus, PaymentTransactionEntity
from julius.domain.models.user import UserEntity
from julius.domain.services.credit_service import CreditService
from julius.infrastructure.payment.factory import get_payment_provider

router = APIRouter(prefix="/credits", tags=["Credits & Billing"])


@router.get(
    "/balance",
    response_model=CreditBalanceResponse,
    summary="Retrieve current user credit balance and metrics",
)
async def get_user_balance(
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    credit_service: Annotated[CreditService, Depends(get_credit_service)],
) -> CreditBalanceResponse:
    """Returns available, reserved, and lifetime credit counters for the authenticated user."""
    settings = get_settings()
    if settings.welcome_credits > 0:
        await credit_service.add_promotional_credits(
            user_id=current_user.id,
            amount=settings.welcome_credits,
            reason="Welcome Trial Bonus",
            idempotency_key=f"welcome_bonus_{current_user.id}",
            metadata={"source": "onboarding_welcome_bonus", "credits": settings.welcome_credits},
        )

    summary = await credit_service.get_balance_summary(current_user.id)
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


@router.get(
    "/packages",
    response_model=list[CreditPackageResponse],
    summary="List purchasable credit packages",
)
async def list_credit_packages(
    repo: Annotated[IBillingRepository, Depends(get_billing_repository)],
) -> list[CreditPackageResponse]:
    """Retrieves all active credit package pricing bundles."""
    packages = await repo.list_packages(active_only=True)
    return [
        CreditPackageResponse(
            id=p.id,
            name=p.name,
            credits=p.credits,
            price_usd_cents=p.price_usd_cents,
            price_inr_paise=p.price_inr_paise,
            price_usd_formatted=f"${p.price_usd_cents / 100:.2f}",
            price_inr_formatted=f"₹{p.price_inr_paise / 100:,.0f}",
            price_per_clip_usd=round((p.price_usd_cents / 100) / (p.credits / 10), 2),
            badge=p.badge,
            paddle_price_id=p.paddle_price_id,
        )
        for p in packages
    ]


@router.get(
    "/estimate",
    response_model=CreditEstimateResponse,
    summary="Estimate credit requirements for a proposed job",
)
async def estimate_credit_cost(
    target_clip_count: Annotated[int, Query(ge=1, le=50)] = 3,
    current_user: Annotated[UserEntity, Depends(get_current_user)] = None,
    credit_service: Annotated[CreditService, Depends(get_credit_service)] = None,
) -> CreditEstimateResponse:
    """Checks whether user has sufficient credits to execute a job with N clips."""
    wallet = await credit_service.get_wallet(current_user.id)
    cost_info = await credit_service.estimate_job_cost(target_clip_count)
    estimated = cost_info["estimated_credits"]

    return CreditEstimateResponse(
        target_clip_count=target_clip_count,
        credits_per_reel=cost_info["credits_per_reel"],
        estimated_credits=estimated,
        has_sufficient_credits=wallet.available_balance >= estimated,
        available_balance=wallet.available_balance,
    )


@router.get(
    "/transactions",
    response_model=LedgerHistoryResponse,
    summary="Retrieve user credit ledger history",
)
async def get_transaction_history(
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    repo: Annotated[IBillingRepository, Depends(get_billing_repository)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> LedgerHistoryResponse:
    """Returns paginated list of immutable ledger entries for the authenticated user."""
    items = await repo.list_ledger_entries(user_id=current_user.id, limit=limit, offset=offset)
    total = await repo.count_ledger_entries(user_id=current_user.id)

    return LedgerHistoryResponse(
        items=[
            LedgerEntryResponse(
                id=item.id,
                amount=item.amount,
                balance_after=item.balance_after,
                transaction_type=item.transaction_type.value,
                reference_id=item.reference_id,
                description=item.description,
                metadata=item.metadata,
                created_at=item.created_at,
            )
            for item in items
        ],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/checkout",
    response_model=CreateCheckoutResponse,
    summary="Create checkout session for credit purchase",
)
async def create_checkout_session(
    payload: CreateCheckoutRequest,
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    repo: Annotated[IBillingRepository, Depends(get_billing_repository)],
    credit_service: Annotated[CreditService, Depends(get_credit_service)],
) -> CreateCheckoutResponse:
    """Generates an external checkout order with Paddle, Razorpay, or simulated sandbox."""
    package = await repo.get_package_by_id(payload.package_id)
    if package is None or not package.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "PACKAGE_NOT_FOUND", "message": f"Package '{payload.package_id}' not found."}},
        )

    provider = get_payment_provider(provider_name=payload.provider)
    try:
        result = await provider.create_checkout_session(
            user=current_user,
            package=package,
            return_url=payload.return_url,
        )
    except HTTPException:
        raise
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "RAZORPAY_AUTH_FAILED", "message": str(exc)}},
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_CHECKOUT_REQUEST", "message": str(exc)}},
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": {"code": "CHECKOUT_INITIALIZATION_FAILED", "message": str(exc)}},
        ) from exc

    # Persist initial pending payment transaction record
    idempotency_key = f"chk_{current_user.id}_{package.id}_{uuid.uuid4().hex[:8]}"
    payment = PaymentTransactionEntity(
        id=uuid.uuid4().hex,
        user_id=current_user.id,
        package_id=package.id,
        provider=provider.provider_name,
        provider_order_id=result.order_id,
        idempotency_key=idempotency_key,
        amount=result.amount,
        currency=result.currency,
        credits_awarded=package.credits,
        status=PaymentStatus.PENDING,
        metadata={"package_name": package.name, "user_email": current_user.email},
    )

    if provider.provider_name == "mock":
        # In mock sandbox mode: instantly fulfill the purchase and add credits to user's wallet
        payment.status = PaymentStatus.COMPLETED
        await repo.create_payment(payment)
        await credit_service.add_purchased_credits(
            user_id=current_user.id,
            payment_id=payment.id,
            amount=package.credits,
            idempotency_key=f"mock_fulfill_{payment.id}",
            metadata={"package_name": package.name, "price": package.price_usd_cents},
        )
        return CreateCheckoutResponse(
            checkout_url=None,  # No external redirection needed in mock mode
            order_id=result.order_id,
            provider="mock",
            currency=result.currency,
            amount=result.amount,
            client_token=None,
            package_id=package.id,
            credits=package.credits,
        )

    await repo.create_payment(payment)

    return CreateCheckoutResponse(
        checkout_url=result.checkout_url,
        order_id=result.order_id,
        provider=result.provider,
        currency=result.currency,
        amount=result.amount,
        client_token=result.client_token,
        package_id=package.id,
        credits=package.credits,
    )

