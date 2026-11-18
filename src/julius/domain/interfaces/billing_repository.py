"""Billing Repository Interface Port.

Declares the persistence contract for wallets, immutable ledgers,
two-phase job reservations, credit packages, and payment transactions.
"""

from abc import ABC, abstractmethod

from julius.domain.models.billing import (
    CreditLedgerEntity,
    CreditPackageEntity,
    CreditReservationEntity,
    CreditWalletEntity,
    PaymentTransactionEntity,
)


class IBillingRepository(ABC):
    """Abstract port for durable credit accounting and payment persistence."""

    # --- Wallet Lifecycle ---
    @abstractmethod
    async def get_or_create_wallet(self, user_id: str) -> CreditWalletEntity:
        """Retrieves user wallet, automatically initializing an empty one if non-existent."""

    @abstractmethod
    async def get_wallet_by_user_id(self, user_id: str) -> CreditWalletEntity | None:
        """Retrieves wallet by user ID without creation."""

    @abstractmethod
    async def update_wallet(self, wallet: CreditWalletEntity) -> CreditWalletEntity:
        """Persists updated balance and version with optimistic concurrency checks."""

    # --- Immutable Ledger ---
    @abstractmethod
    async def record_ledger_entry(self, entry: CreditLedgerEntity) -> CreditLedgerEntity:
        """Appends an immutable audit entry into the ledger."""

    @abstractmethod
    async def get_ledger_by_idempotency_key(self, idempotency_key: str) -> CreditLedgerEntity | None:
        """Checks whether a transaction with this idempotency key was already recorded."""

    @abstractmethod
    async def list_ledger_entries(
        self,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[CreditLedgerEntity]:
        """Returns ordered ledger history for a user (newest first)."""

    @abstractmethod
    async def count_ledger_entries(self, user_id: str) -> int:
        """Returns total ledger record count for pagination."""

    # --- Two-Phase Reservations ---
    @abstractmethod
    async def create_reservation(
        self,
        reservation: CreditReservationEntity,
    ) -> CreditReservationEntity:
        """Saves a new credit reservation for an in-flight processing job."""

    @abstractmethod
    async def get_reservation_by_job_id(
        self,
        job_id: str,
    ) -> CreditReservationEntity | None:
        """Retrieves active or completed reservation for a specific job."""

    @abstractmethod
    async def update_reservation(
        self,
        reservation: CreditReservationEntity,
    ) -> CreditReservationEntity:
        """Updates captured or released amounts and reservation status."""

    @abstractmethod
    async def list_active_reservations(
        self,
        user_id: str | None = None,
    ) -> list[CreditReservationEntity]:
        """Lists currently active reservations for audits or orphaned hold recovery."""

    # --- Packages ---
    @abstractmethod
    async def list_packages(self, active_only: bool = True) -> list[CreditPackageEntity]:
        """Returns purchasable credit packages sorted by display order."""

    @abstractmethod
    async def get_package_by_id(self, package_id: str) -> CreditPackageEntity | None:
        """Retrieves a specific package by ID or slug."""

    @abstractmethod
    async def upsert_package(self, package: CreditPackageEntity) -> CreditPackageEntity:
        """Creates or updates a package definition."""

    # --- Payments ---
    @abstractmethod
    async def create_payment(
        self,
        payment: PaymentTransactionEntity,
    ) -> PaymentTransactionEntity:
        """Initializes a new payment transaction record."""

    @abstractmethod
    async def get_payment_by_id(self, payment_id: str) -> PaymentTransactionEntity | None:
        """Retrieves payment record by internal UUID."""

    @abstractmethod
    async def get_payment_by_idempotency_key(
        self,
        idempotency_key: str,
    ) -> PaymentTransactionEntity | None:
        """Retrieves payment by unique fulfillment idempotency key."""

    @abstractmethod
    async def get_payment_by_provider_order(
        self,
        provider: str,
        order_id: str,
    ) -> PaymentTransactionEntity | None:
        """Retrieves payment record by external gateway order ID."""

    @abstractmethod
    async def update_payment(
        self,
        payment: PaymentTransactionEntity,
    ) -> PaymentTransactionEntity:
        """Updates payment status and external transaction identifiers."""

    @abstractmethod
    async def list_payments(
        self,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[PaymentTransactionEntity]:
        """Lists user payment transactions ordered by creation date."""

