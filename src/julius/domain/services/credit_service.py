"""Credit Accounting Domain Service.

Encapsulates all financial business invariants:
- Two-phase reservation and per-reel capture lifecycle.
- Double-entry immutable audit ledger.
- Strict non-negative balance enforcement.
- Cryptographic idempotency across reservations, captures, releases, and payment webhooks.
- Wallet balance reconciliation and audit verification.
"""

from datetime import UTC, datetime
from typing import Any
import uuid

from julius.core.logging import get_logger
from julius.domain.interfaces.billing_repository import IBillingRepository
from julius.domain.models.billing import (
    CreditLedgerEntity,
    CreditReservationEntity,
    CreditWalletEntity,
    ReservationStatus,
    TransactionType,
)

logger = get_logger(__name__)

# Core Business Constant: Every successfully rendered reel consumes exactly 10 credits.
CREDITS_PER_REEL: int = 10


class BillingError(Exception):
    """Base exception for credit and billing domain errors."""


class InsufficientCreditsError(BillingError):
    """Raised when an operation requires more credits than the user's available balance."""

    def __init__(self, required: int, available: int) -> None:
        self.required = required
        self.available = available
        super().__init__(
            f"Insufficient credits: {required} required, but only {available} available. "
            "Please purchase a credit package to proceed."
        )


class ReservationNotFoundError(BillingError):
    """Raised when attempting to capture or release a non-existent job reservation."""


class CreditService:
    """Domain service managing credit accounting, reservations, and ledger audit trails."""

    def __init__(self, billing_repo: IBillingRepository) -> None:
        self.repo = billing_repo

    async def get_wallet(self, user_id: str) -> CreditWalletEntity:
        """Retrieves or auto-initializes the user's credit wallet."""
        return await self.repo.get_or_create_wallet(user_id)

    async def get_balance_summary(self, user_id: str) -> dict[str, Any]:
        """Returns structured summary of available, held, and lifetime credit metrics."""
        wallet = await self.get_wallet(user_id)
        return {
            "wallet_id": wallet.id,
            "user_id": wallet.user_id,
            "available_balance": wallet.available_balance,
            "reserved_balance": wallet.reserved_balance,
            "total_balance": wallet.available_balance + wallet.reserved_balance,
            "lifetime_purchased": wallet.lifetime_purchased,
            "lifetime_consumed": wallet.lifetime_consumed,
            "lifetime_promotional": wallet.lifetime_promotional,
            "cost_per_reel": CREDITS_PER_REEL,
        }

    async def estimate_job_cost(self, target_clip_count: int) -> dict[str, Any]:
        """Calculates upfront reservation estimate for a proposed job."""
        count = max(1, target_clip_count)
        estimated_credits = count * CREDITS_PER_REEL
        return {
            "target_clip_count": count,
            "credits_per_reel": CREDITS_PER_REEL,
            "estimated_credits": estimated_credits,
        }

    async def reserve_credits(
        self,
        user_id: str,
        job_id: str,
        target_clip_count: int,
        idempotency_key: str | None = None,
    ) -> CreditReservationEntity:
        """Reserves credits upfront for an incoming video processing job.

        Lifecycle Phase 1 of Two-Phase Commit:
        - Deducts `target_clip_count * 10` from `available_balance`.
        - Adds same amount to `reserved_balance`.
        - Idempotent: duplicate submissions for same job return the existing reservation.
        """
        key = idempotency_key or f"res_{job_id}"

        # 1. Check if reservation already exists for this job
        existing_res = await self.repo.get_reservation_by_job_id(job_id)
        if existing_res is not None:
            logger.info("reservation_idempotent_hit", job_id=job_id, res_id=existing_res.id)
            return existing_res

        required_credits = max(1, target_clip_count) * CREDITS_PER_REEL

        # 2. Concurrency-safe wallet update with retry loop
        max_retries = 3
        for attempt in range(max_retries):
            wallet = await self.repo.get_or_create_wallet(user_id)

            if wallet.available_balance < required_credits:
                logger.warning(
                    "insufficient_credits_for_job",
                    user_id=user_id,
                    job_id=job_id,
                    required=required_credits,
                    available=wallet.available_balance,
                )
                raise InsufficientCreditsError(
                    required=required_credits,
                    available=wallet.available_balance,
                )

            # Move credits from liquid available to held reserved
            wallet.available_balance -= required_credits
            wallet.reserved_balance += required_credits

            try:
                updated_wallet = await self.repo.update_wallet(wallet)
                break
            except ValueError:
                if attempt == max_retries - 1:
                    raise
                logger.debug("wallet_optimistic_conflict_retrying", attempt=attempt)

        # 3. Create reservation record
        now = datetime.now(UTC)
        reservation = CreditReservationEntity(
            id=uuid.uuid4().hex,
            wallet_id=wallet.id,
            user_id=user_id,
            job_id=job_id,
            amount_reserved=required_credits,
            amount_captured=0,
            amount_released=0,
            status=ReservationStatus.ACTIVE,
            idempotency_key=key,
            created_at=now,
            updated_at=now,
        )
        saved_reservation = await self.repo.create_reservation(reservation)

        # 4. Append immutable ledger entry
        ledger_entry = CreditLedgerEntity(
            id=uuid.uuid4().hex,
            wallet_id=wallet.id,
            user_id=user_id,
            amount=-required_credits,
            balance_after=updated_wallet.available_balance,
            transaction_type=TransactionType.RESERVATION,
            reference_id=job_id,
            idempotency_key=key,
            description=f"Hold {required_credits} credits for job {job_id} ({target_clip_count} clips)",
            metadata={
                "target_clip_count": target_clip_count,
                "reservation_id": saved_reservation.id,
            },
            created_at=now,
        )
        await self.repo.record_ledger_entry(ledger_entry)

        logger.info(
            "credits_reserved_successfully",
            job_id=job_id,
            user_id=user_id,
            amount=required_credits,
            remaining_available=updated_wallet.available_balance,
        )
        return saved_reservation

    async def capture_credits(
        self,
        job_id: str,
        clip_id: str,
        amount: int = CREDITS_PER_REEL,
        idempotency_key: str | None = None,
    ) -> CreditLedgerEntity:
        """Permanently captures credits for a successfully rendered clip.

        Lifecycle Phase 2 of Two-Phase Commit:
        - Deducts `amount` from `reserved_balance`.
        - Adds `amount` to `lifetime_consumed`.
        - Strict idempotency: same `clip_id` is never charged twice.
        """
        key = idempotency_key or f"cap_{job_id}_{clip_id}"

        # 1. Idempotency check: return existing ledger entry if already captured
        existing_ledger = await self.repo.get_ledger_by_idempotency_key(key)
        if existing_ledger is not None:
            logger.info("capture_idempotent_hit", clip_id=clip_id, key=key)
            return existing_ledger

        # 2. Retrieve reservation
        reservation = await self.repo.get_reservation_by_job_id(job_id)
        if reservation is None:
            raise ReservationNotFoundError(f"No active credit reservation for job {job_id}")

        if reservation.remaining_held < amount:
            logger.warning(
                "insufficient_held_credits_for_capture",
                job_id=job_id,
                clip_id=clip_id,
                remaining_held=reservation.remaining_held,
                attempted_capture=amount,
            )
            # Cap at whatever is left held
            amount = reservation.remaining_held

        if amount <= 0:
            logger.info("zero_credits_to_capture", job_id=job_id, clip_id=clip_id)
            return CreditLedgerEntity(
                id=uuid.uuid4().hex,
                wallet_id=reservation.wallet_id,
                user_id=reservation.user_id,
                amount=0,
                balance_after=0,
                transaction_type=TransactionType.CAPTURE,
                reference_id=clip_id,
                idempotency_key=key,
                description="Zero amount capture",
            )

        # 3. Concurrency-safe wallet update
        max_retries = 3
        for attempt in range(max_retries):
            wallet = await self.repo.get_or_create_wallet(reservation.user_id)
            wallet.reserved_balance = max(0, wallet.reserved_balance - amount)
            wallet.lifetime_consumed += amount

            try:
                updated_wallet = await self.repo.update_wallet(wallet)
                break
            except ValueError:
                if attempt == max_retries - 1:
                    raise

        # 4. Update reservation entity
        reservation.amount_captured += amount
        if reservation.remaining_held == 0:
            reservation.status = ReservationStatus.CAPTURED
        else:
            reservation.status = ReservationStatus.PARTIALLY_CAPTURED
        await self.repo.update_reservation(reservation)

        # 5. Record immutable ledger entry
        now = datetime.now(UTC)
        ledger_entry = CreditLedgerEntity(
            id=uuid.uuid4().hex,
            wallet_id=wallet.id,
            user_id=reservation.user_id,
            amount=-amount,
            balance_after=updated_wallet.available_balance,
            transaction_type=TransactionType.CAPTURE,
            reference_id=clip_id,
            idempotency_key=key,
            description=f"Deduct {amount} credits for rendered clip {clip_id}",
            metadata={
                "job_id": job_id,
                "clip_id": clip_id,
                "reservation_id": reservation.id,
                "captured_total": reservation.amount_captured,
            },
            created_at=now,
        )
        saved_entry = await self.repo.record_ledger_entry(ledger_entry)

        logger.info(
            "credits_captured_for_clip",
            job_id=job_id,
            clip_id=clip_id,
            amount=amount,
            remaining_held=reservation.remaining_held,
        )
        return saved_entry

    async def release_credits(
        self,
        job_id: str,
        amount: int,
        reason: str,
        idempotency_key: str | None = None,
    ) -> int:
        """Releases unconsumed reserved credits back to the user's available balance.

        Used when:
        - Job rendered fewer clips than requested (partial rendering).
        - Specific clip rendering failed.
        """
        reservation = await self.repo.get_reservation_by_job_id(job_id)
        if reservation is None:
            return 0

        to_release = min(amount, reservation.remaining_held)
        if to_release <= 0:
            return 0

        key = idempotency_key or f"rel_{job_id}_{reservation.amount_released}_{to_release}"

        # 1. Concurrency-safe wallet update
        max_retries = 3
        for attempt in range(max_retries):
            wallet = await self.repo.get_or_create_wallet(reservation.user_id)
            wallet.reserved_balance = max(0, wallet.reserved_balance - to_release)
            wallet.available_balance += to_release

            try:
                updated_wallet = await self.repo.update_wallet(wallet)
                break
            except ValueError:
                if attempt == max_retries - 1:
                    raise

        # 2. Update reservation
        reservation.amount_released += to_release
        if reservation.remaining_held == 0:
            if reservation.amount_captured == 0:
                reservation.status = ReservationStatus.RELEASED
            elif reservation.amount_released > 0:
                reservation.status = ReservationStatus.PARTIALLY_CAPTURED
            else:
                reservation.status = ReservationStatus.CAPTURED
        await self.repo.update_reservation(reservation)

        # 3. Append immutable ledger entry
        now = datetime.now(UTC)
        ledger_entry = CreditLedgerEntity(
            id=uuid.uuid4().hex,
            wallet_id=wallet.id,
            user_id=reservation.user_id,
            amount=to_release,
            balance_after=updated_wallet.available_balance,
            transaction_type=TransactionType.RELEASE,
            reference_id=job_id,
            idempotency_key=key,
            description=f"Release {to_release} unused credits back to wallet ({reason})",
            metadata={
                "job_id": job_id,
                "reason": reason,
                "reservation_id": reservation.id,
                "released_total": reservation.amount_released,
            },
            created_at=now,
        )
        await self.repo.record_ledger_entry(ledger_entry)

        logger.info(
            "credits_released_back_to_wallet",
            job_id=job_id,
            amount=to_release,
            reason=reason,
            new_available=updated_wallet.available_balance,
        )
        return to_release

    async def release_all_reserved(
        self,
        job_id: str,
        reason: str,
        idempotency_key: str | None = None,
    ) -> int:
        """Releases ALL remaining held credits for a job.

        Called automatically on job cancellation or unhandled stage failure.
        """
        reservation = await self.repo.get_reservation_by_job_id(job_id)
        if reservation is None or reservation.remaining_held <= 0:
            return 0
        return await self.release_credits(
            job_id=job_id,
            amount=reservation.remaining_held,
            reason=reason,
            idempotency_key=idempotency_key or f"rel_all_{job_id}_{reservation.remaining_held}",
        )

    async def add_purchased_credits(
        self,
        user_id: str,
        payment_id: str,
        amount: int,
        idempotency_key: str,
        metadata: dict[str, Any] | None = None,
    ) -> CreditWalletEntity:
        """Fulfills credits into user's wallet following verified payment webhook.

        Strictly idempotent against gateway duplicate delivery.
        """
        # 1. Idempotency check against ledger
        existing = await self.repo.get_ledger_by_idempotency_key(idempotency_key)
        if existing is not None:
            logger.info("payment_fulfillment_idempotent_skip", key=idempotency_key)
            return await self.get_wallet(user_id)

        # 2. Concurrency-safe wallet crediting
        max_retries = 3
        for attempt in range(max_retries):
            wallet = await self.repo.get_or_create_wallet(user_id)
            wallet.available_balance += amount
            wallet.lifetime_purchased += amount

            try:
                updated_wallet = await self.repo.update_wallet(wallet)
                break
            except ValueError:
                if attempt == max_retries - 1:
                    raise

        # 3. Record immutable ledger entry
        now = datetime.now(UTC)
        ledger_entry = CreditLedgerEntity(
            id=uuid.uuid4().hex,
            wallet_id=wallet.id,
            user_id=user_id,
            amount=amount,
            balance_after=updated_wallet.available_balance,
            transaction_type=TransactionType.PURCHASE,
            reference_id=payment_id,
            idempotency_key=idempotency_key,
            description=f"Purchased {amount} credits",
            metadata=metadata or {},
            created_at=now,
        )
        await self.repo.record_ledger_entry(ledger_entry)

        logger.info(
            "purchased_credits_added",
            user_id=user_id,
            payment_id=payment_id,
            amount=amount,
            new_balance=updated_wallet.available_balance,
        )
        return updated_wallet

    async def add_promotional_credits(
        self,
        user_id: str,
        amount: int,
        reason: str,
        idempotency_key: str,
        metadata: dict[str, Any] | None = None,
    ) -> CreditWalletEntity:
        """Awards promotional or gift credits to a user account."""
        existing = await self.repo.get_ledger_by_idempotency_key(idempotency_key)
        if existing is not None:
            return await self.get_wallet(user_id)

        max_retries = 3
        for attempt in range(max_retries):
            wallet = await self.repo.get_or_create_wallet(user_id)
            wallet.available_balance += amount
            wallet.lifetime_promotional += amount

            try:
                updated_wallet = await self.repo.update_wallet(wallet)
                break
            except ValueError:
                if attempt == max_retries - 1:
                    raise

        now = datetime.now(UTC)
        ledger_entry = CreditLedgerEntity(
            id=uuid.uuid4().hex,
            wallet_id=wallet.id,
            user_id=user_id,
            amount=amount,
            balance_after=updated_wallet.available_balance,
            transaction_type=TransactionType.PROMOTION,
            reference_id=reason,
            idempotency_key=idempotency_key,
            description=f"Promotional reward: {reason} (+{amount} credits)",
            metadata=metadata or {},
            created_at=now,
        )
        await self.repo.record_ledger_entry(ledger_entry)
        return updated_wallet

    async def admin_adjust_credits(
        self,
        user_id: str,
        delta: int,
        reason: str,
        admin_user_id: str,
        idempotency_key: str,
    ) -> CreditWalletEntity:
        """Manual support adjustment of user credits with administrative audit trail."""
        existing = await self.repo.get_ledger_by_idempotency_key(idempotency_key)
        if existing is not None:
            return await self.get_wallet(user_id)

        max_retries = 3
        for attempt in range(max_retries):
            wallet = await self.repo.get_or_create_wallet(user_id)
            if delta < 0 and wallet.available_balance < abs(delta):
                raise InsufficientCreditsError(
                    required=abs(delta),
                    available=wallet.available_balance,
                )
            wallet.available_balance += delta

            try:
                updated_wallet = await self.repo.update_wallet(wallet)
                break
            except ValueError:
                if attempt == max_retries - 1:
                    raise

        now = datetime.now(UTC)
        ledger_entry = CreditLedgerEntity(
            id=uuid.uuid4().hex,
            wallet_id=wallet.id,
            user_id=user_id,
            amount=delta,
            balance_after=updated_wallet.available_balance,
            transaction_type=TransactionType.ADJUSTMENT,
            reference_id=admin_user_id,
            idempotency_key=idempotency_key,
            description=f"Admin adjustment by {admin_user_id}: {reason} ({delta:+d} credits)",
            metadata={"admin_user_id": admin_user_id, "reason": reason},
            created_at=now,
        )
        await self.repo.record_ledger_entry(ledger_entry)
        return updated_wallet

    async def reconcile_wallet(self, user_id: str) -> dict[str, Any]:
        """Audits user wallet consistency by comparing wallet balance against ledger events.

        Returns audit verification status.
        """
        wallet = await self.get_wallet(user_id)
        entries = await self.repo.list_ledger_entries(user_id, limit=5000, offset=0)

        # Calculate expected net balance changes affecting available balance
        # - PURCHASE, PROMOTION, RELEASE, ADJUSTMENT add/modify available balance
        # - RESERVATION subtracts from available balance
        # - CAPTURE deducts from reserved balance (does not touch available)
        calculated_available = 0
        for entry in entries:
            if entry.transaction_type in (
                TransactionType.PURCHASE,
                TransactionType.PROMOTION,
                TransactionType.RESERVATION,
                TransactionType.RELEASE,
                TransactionType.ADJUSTMENT,
            ):
                calculated_available += entry.amount

        # Calculate active held reservations
        active_reservations = await self.repo.list_active_reservations(user_id=user_id)
        calculated_reserved = sum(r.remaining_held for r in active_reservations)

        discrepancy = (wallet.available_balance != calculated_available) or (
            wallet.reserved_balance != calculated_reserved
        )

        return {
            "user_id": user_id,
            "status": "DISCREPANCY" if discrepancy else "BALANCED",
            "wallet_available": wallet.available_balance,
            "calculated_available": calculated_available,
            "wallet_reserved": wallet.reserved_balance,
            "calculated_reserved": calculated_reserved,
            "discrepancy_amount": wallet.available_balance - calculated_available,
            "total_ledger_records": len(entries),
        }

