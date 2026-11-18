"""Unit Tests for Credit Accounting Domain Service.

Tests:
- Wallet auto-creation and balance checks.
- Two-phase credit reservation (Phase 1).
- Insufficient credits rejection (Available balance safety).
- Incremental capture per rendered clip (Phase 2).
- Strict idempotency (same clip or transaction cannot be double-charged).
- Partial completion release (unrendered clips refunded back to user).
- Full failure / cancellation release.
- Purchased credit fulfillment via payment webhooks.
- Promotional credit rewards.
- Wallet ledger reconciliation and mathematical consistency audits.
"""

from datetime import UTC, datetime
import pytest

from julius.domain.models.billing import (
    CreditReservationEntity,
    CreditWalletEntity,
    ReservationStatus,
    TransactionType,
)
from julius.domain.services.credit_service import (
    CREDITS_PER_REEL,
    CreditService,
    InsufficientCreditsError,
    ReservationNotFoundError,
)
from julius.infrastructure.storage.sqlite_repository import SqliteBillingRepository


@pytest.fixture
async def billing_repo():
    """Initializes in-memory SQLite billing repository for isolated testing."""
    repo = SqliteBillingRepository(db_url="sqlite+aiosqlite:///:memory:")
    await repo.init_db()
    yield repo
    await repo.close()


@pytest.fixture
def credit_service(billing_repo):
    return CreditService(billing_repo=billing_repo)


@pytest.mark.asyncio
async def test_get_or_create_wallet_initializes_zero_balance(credit_service):
    user_id = "user_test_1"
    wallet = await credit_service.get_wallet(user_id)

    assert wallet.user_id == user_id
    assert wallet.available_balance == 0
    assert wallet.reserved_balance == 0
    assert wallet.lifetime_purchased == 0
    assert wallet.lifetime_consumed == 0


@pytest.mark.asyncio
async def test_add_purchased_credits_updates_balance_and_ledger(credit_service, billing_repo):
    user_id = "user_test_purchaser"
    payment_id = "pay_12345"
    idempotency_key = "idemp_pay_1"

    # Add 500 credits
    wallet = await credit_service.add_purchased_credits(
        user_id=user_id,
        payment_id=payment_id,
        amount=500,
        idempotency_key=idempotency_key,
    )

    assert wallet.available_balance == 500
    assert wallet.lifetime_purchased == 500

    # Verify immutable ledger entry
    entries = await billing_repo.list_ledger_entries(user_id)
    assert len(entries) == 1
    assert entries[0].transaction_type == TransactionType.PURCHASE
    assert entries[0].amount == 500
    assert entries[0].balance_after == 500
    assert entries[0].reference_id == payment_id

    # Verify idempotency: duplicate webhook does not double credit
    wallet_dup = await credit_service.add_purchased_credits(
        user_id=user_id,
        payment_id=payment_id,
        amount=500,
        idempotency_key=idempotency_key,
    )
    assert wallet_dup.available_balance == 500
    entries_after = await billing_repo.list_ledger_entries(user_id)
    assert len(entries_after) == 1


@pytest.mark.asyncio
async def test_reserve_credits_insufficient_balance_raises_error(credit_service):
    user_id = "user_broke"
    job_id = "job_expensive"

    # Request 5 clips = 50 credits, but balance is 0
    with pytest.raises(InsufficientCreditsError) as exc_info:
        await credit_service.reserve_credits(
            user_id=user_id,
            job_id=job_id,
            target_clip_count=5,
        )

    assert exc_info.value.required == 50
    assert exc_info.value.available == 0


@pytest.mark.asyncio
async def test_reserve_credits_successful_hold(credit_service, billing_repo):
    user_id = "user_creator"
    job_id = "job_clip_run_1"

    # Seed wallet with 100 credits
    await credit_service.add_purchased_credits(
        user_id=user_id,
        payment_id="pay_init",
        amount=100,
        idempotency_key="idemp_init",
    )

    # Reserve 50 credits (5 clips)
    reservation = await credit_service.reserve_credits(
        user_id=user_id,
        job_id=job_id,
        target_clip_count=5,
    )

    assert reservation.job_id == job_id
    assert reservation.amount_reserved == 50
    assert reservation.amount_captured == 0
    assert reservation.remaining_held == 50
    assert reservation.status == ReservationStatus.ACTIVE

    # Check updated wallet balances
    wallet = await credit_service.get_wallet(user_id)
    assert wallet.available_balance == 50
    assert wallet.reserved_balance == 50

    # Check ledger records reservation
    entries = await billing_repo.list_ledger_entries(user_id)
    assert len(entries) == 2
    res_entry = entries[0]
    assert res_entry.transaction_type == TransactionType.RESERVATION
    assert res_entry.amount == -50
    assert res_entry.balance_after == 50


@pytest.mark.asyncio
async def test_capture_credits_per_clip_and_idempotency(credit_service, billing_repo):
    user_id = "user_rendering"
    job_id = "job_render_test"
    clip_id = "clip_viral_01"

    # Seed and reserve
    await credit_service.add_purchased_credits(user_id, "pay_1", 100, "k_pay_1")
    await credit_service.reserve_credits(user_id, job_id, 3)  # 30 credits held

    # Capture clip 1 (10 credits)
    entry = await credit_service.capture_credits(job_id=job_id, clip_id=clip_id, amount=10)
    assert entry.amount == -10

    # Wallet check
    wallet = await credit_service.get_wallet(user_id)
    assert wallet.available_balance == 70
    assert wallet.reserved_balance == 20
    assert wallet.lifetime_consumed == 10

    # Reservation check
    res = await billing_repo.get_reservation_by_job_id(job_id)
    assert res.amount_captured == 10
    assert res.remaining_held == 20
    assert res.status == ReservationStatus.PARTIALLY_CAPTURED

    # Idempotent repeat: charging same clip_id again must be a no-op
    entry_dup = await credit_service.capture_credits(job_id=job_id, clip_id=clip_id, amount=10)
    assert entry_dup.id == entry.id

    wallet_after = await credit_service.get_wallet(user_id)
    assert wallet_after.reserved_balance == 20
    assert wallet_after.lifetime_consumed == 10


@pytest.mark.asyncio
async def test_partial_completion_unrendered_clips_released(credit_service, billing_repo):
    """User requested 5 clips (50 credits held), but only 3 rendered (30 consumed).

    20 unconsumed credits must be released back to available balance.
    """
    user_id = "user_partial"
    job_id = "job_partial_5"

    await credit_service.add_purchased_credits(user_id, "pay_1", 100, "k_pay_1")
    await credit_service.reserve_credits(user_id, job_id, 5)  # 50 credits held

    # Render 3 clips
    await credit_service.capture_credits(job_id, "clip_1", 10)
    await credit_service.capture_credits(job_id, "clip_2", 10)
    await credit_service.capture_credits(job_id, "clip_3", 10)

    # Release remaining held credits
    released = await credit_service.release_all_reserved(job_id, reason="Partial rendering finished")
    assert released == 20

    # Final wallet audit: available should be 100 - 30 = 70. Reserved should be 0.
    wallet = await credit_service.get_wallet(user_id)
    assert wallet.available_balance == 70
    assert wallet.reserved_balance == 0
    assert wallet.lifetime_consumed == 30

    res = await billing_repo.get_reservation_by_job_id(job_id)
    assert res.amount_captured == 30
    assert res.amount_released == 20
    assert res.remaining_held == 0


@pytest.mark.asyncio
async def test_job_cancelled_or_failed_releases_all_held(credit_service):
    user_id = "user_cancel"
    job_id = "job_cancelled"

    await credit_service.add_purchased_credits(user_id, "pay_1", 100, "k_pay_1")
    await credit_service.reserve_credits(user_id, job_id, 4)  # 40 credits held

    wallet_mid = await credit_service.get_wallet(user_id)
    assert wallet_mid.available_balance == 60
    assert wallet_mid.reserved_balance == 40

    # Cancellation triggers complete release
    released = await credit_service.release_all_reserved(job_id, reason="Cancelled by user")
    assert released == 40

    wallet_final = await credit_service.get_wallet(user_id)
    assert wallet_final.available_balance == 100
    assert wallet_final.reserved_balance == 0


@pytest.mark.asyncio
async def test_reconcile_wallet_proves_mathematical_balance(credit_service):
    user_id = "user_reconcile"
    job_id = "job_rec_1"

    await credit_service.add_purchased_credits(user_id, "pay_1", 200, "k_p1")
    await credit_service.add_promotional_credits(user_id, 50, "welcome_bonus", "k_promo")
    await credit_service.reserve_credits(user_id, job_id, 5)  # 50 held
    await credit_service.capture_credits(job_id, "clip_1", 10)
    await credit_service.capture_credits(job_id, "clip_2", 10)
    await credit_service.release_all_reserved(job_id, reason="Done")

    # Run full reconciliation
    report = await credit_service.reconcile_wallet(user_id)
    assert report["status"] == "BALANCED"
    assert report["wallet_available"] == 230  # 200 + 50 - 20 consumed = 230
    assert report["calculated_available"] == 230
    assert report["wallet_reserved"] == 0
    assert report["calculated_reserved"] == 0
    assert report["discrepancy_amount"] == 0

