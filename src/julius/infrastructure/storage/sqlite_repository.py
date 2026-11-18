"""Async SQLAlchemy Repository for Job Entity Persistence.

Implements IJobRepository with support for SQLite and PostgreSQL via SQLAlchemy 2.0.
"""

from datetime import UTC, datetime, timedelta
from typing import Any

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

import uuid

from julius.core.logging import get_logger
from julius.domain.interfaces.billing_repository import IBillingRepository
from julius.domain.interfaces.repository import IJobRepository, IUserRepository
from julius.domain.models.billing import (
    CreditLedgerEntity,
    CreditPackageEntity,
    CreditReservationEntity,
    CreditWalletEntity,
    PaymentStatus,
    PaymentTransactionEntity,
    ReservationStatus,
    TransactionType,
)
from julius.domain.models.job import JobEntity, JobStatus
from julius.domain.models.user import UserEntity

logger = get_logger(__name__)


class Base(DeclarativeBase):
    """Base declarative class for persistence models."""


class UserModel(Base):
    """SQLAlchemy model representing a registered user account."""

    __tablename__ = "users"

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True, index=True)
    email: Mapped[str] = mapped_column(sa.String(255), unique=True, index=True, nullable=False)
    google_sub: Mapped[str | None] = mapped_column(
        sa.String(255), unique=True, index=True, nullable=True
    )
    hashed_password: Mapped[str] = mapped_column(sa.String(255), default="", nullable=False)
    full_name: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(sa.String(512), nullable=True)
    is_verified: Mapped[bool] = mapped_column(sa.Boolean, default=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(sa.Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)


class JobModel(Base):
    """SQLAlchemy model representing a persistent video processing job record."""

    __tablename__ = "jobs"
    __table_args__ = (
        sa.Index("ix_jobs_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True, index=True)
    user_id: Mapped[str] = mapped_column(sa.String(64), index=True, nullable=False)
    source_url: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    local_source_path: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    video_language: Mapped[str] = mapped_column(sa.String(16), default="auto", nullable=False)
    target_clip_count: Mapped[int] = mapped_column(sa.Integer, default=5, nullable=False)
    min_clip_duration: Mapped[float] = mapped_column(sa.Float, default=30.0, nullable=False)
    max_clip_duration: Mapped[float] = mapped_column(sa.Float, default=60.0, nullable=False)
    copy_language: Mapped[str] = mapped_column(sa.String(16), default="en", nullable=False)
    status: Mapped[str] = mapped_column(sa.String(32), nullable=False, index=True)
    current_stage: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    stage_progress: Mapped[float] = mapped_column(sa.Float, default=0.0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    error_details: Mapped[dict[str, Any] | None] = mapped_column(sa.JSON, nullable=True)
    retry_count: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    max_retries: Mapped[int] = mapped_column(sa.Integer, default=3, nullable=False)
    cancellation_requested: Mapped[bool] = mapped_column(
        sa.Boolean, default=False, nullable=False, index=True
    )
    media_metadata: Mapped[dict[str, Any] | None] = mapped_column(sa.JSON, nullable=True)
    transcript_path: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    clip_candidates: Mapped[list[dict[str, Any]]] = mapped_column(
        sa.JSON, default=list, nullable=False
    )
    rendered_clips: Mapped[list[dict[str, Any]]] = mapped_column(
        sa.JSON, default=list, nullable=False
    )
    clips: Mapped[list[str]] = mapped_column(sa.JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, index=True
    )
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)


class CreditWalletModel(Base):
    """SQLAlchemy model representing a user's credit wallet."""

    __tablename__ = "credit_wallets"

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True, index=True)
    user_id: Mapped[str] = mapped_column(sa.String(64), unique=True, index=True, nullable=False)
    available_balance: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False, index=True)
    reserved_balance: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    lifetime_purchased: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    lifetime_consumed: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    lifetime_promotional: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    version: Mapped[int] = mapped_column(sa.Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)


class CreditLedgerModel(Base):
    """SQLAlchemy model representing an immutable credit ledger entry."""

    __tablename__ = "credit_ledger"
    __table_args__ = (
        sa.Index("ix_credit_ledger_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True, index=True)
    wallet_id: Mapped[str] = mapped_column(sa.String(64), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(sa.String(64), index=True, nullable=False)
    amount: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    balance_after: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    transaction_type: Mapped[str] = mapped_column(sa.String(32), nullable=False, index=True)
    reference_id: Mapped[str | None] = mapped_column(sa.String(128), nullable=True, index=True)
    idempotency_key: Mapped[str] = mapped_column(sa.String(128), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(sa.Text, default="", nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(sa.JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, index=True)


class CreditReservationModel(Base):
    """SQLAlchemy model representing a two-phase credit hold for active jobs."""

    __tablename__ = "credit_reservations"
    __table_args__ = (
        sa.Index("ix_credit_reservations_user_id_status", "user_id", "status"),
    )

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True, index=True)
    wallet_id: Mapped[str] = mapped_column(sa.String(64), index=True, nullable=False)
    user_id: Mapped[str] = mapped_column(sa.String(64), index=True, nullable=False)
    job_id: Mapped[str] = mapped_column(sa.String(64), unique=True, index=True, nullable=False)
    amount_reserved: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    amount_captured: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    amount_released: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(sa.String(32), default="ACTIVE", nullable=False, index=True)
    idempotency_key: Mapped[str] = mapped_column(sa.String(128), index=True, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)


class CreditPackageModel(Base):
    """SQLAlchemy model representing purchasable credit bundles."""

    __tablename__ = "credit_packages"

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True, index=True)
    name: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    credits: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    price_usd_cents: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    price_inr_paise: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    paddle_price_id: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    badge: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    is_active: Mapped[bool] = mapped_column(sa.Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)


class PaymentTransactionModel(Base):
    """SQLAlchemy model representing monetary payments."""

    __tablename__ = "payment_transactions"
    __table_args__ = (
        sa.Index("ix_payments_user_id_created_at", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True, index=True)
    user_id: Mapped[str] = mapped_column(sa.String(64), index=True, nullable=False)
    package_id: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    provider: Mapped[str] = mapped_column(sa.String(32), index=True, nullable=False)
    provider_order_id: Mapped[str | None] = mapped_column(sa.String(128), nullable=True, index=True)
    provider_payment_id: Mapped[str | None] = mapped_column(sa.String(128), nullable=True, index=True)
    idempotency_key: Mapped[str] = mapped_column(sa.String(128), unique=True, index=True, nullable=False)
    amount: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(8), default="USD", nullable=False)
    credits_awarded: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    status: Mapped[str] = mapped_column(sa.String(32), default="PENDING", nullable=False, index=True)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(sa.JSON, default=dict, nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt


class SqliteJobRepository(IJobRepository):
    """Asynchronous SQLAlchemy 2.0 implementation of IJobRepository."""

    def __init__(
        self,
        db_url: str = "sqlite+aiosqlite:///julius.db",
        engine: AsyncEngine | None = None,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ) -> None:
        if engine is not None:
            self._engine = engine
        elif ":memory:" in db_url:
            from sqlalchemy.pool import StaticPool

            self._engine = create_async_engine(
                db_url,
                echo=False,
                poolclass=StaticPool,
                connect_args={"check_same_thread": False, "timeout": 30.0},
            )
        else:
            if "sqlite" in db_url:
                connect_args = {"timeout": 30.0, "check_same_thread": False}
                self._engine = create_async_engine(db_url, echo=False, connect_args=connect_args)
            elif "postgresql" in db_url or "postgres" in db_url:
                normalized_url = db_url
                if normalized_url.startswith("postgres://"):
                    normalized_url = normalized_url.replace("postgres://", "postgresql+asyncpg://", 1)
                elif normalized_url.startswith("postgresql://") and not normalized_url.startswith("postgresql+"):
                    normalized_url = normalized_url.replace("postgresql://", "postgresql+asyncpg://", 1)
                self._engine = create_async_engine(
                    normalized_url,
                    echo=False,
                    pool_size=10,
                    max_overflow=20,
                    pool_pre_ping=True,
                    pool_recycle=300,
                )
            else:
                self._engine = create_async_engine(db_url, echo=False)

        if session_factory is not None:
            self._session_factory = session_factory
        else:
            self._session_factory = async_sessionmaker(
                self._engine,
                expire_on_commit=False,
                autoflush=False,
            )

    async def init_db(self) -> None:
        """Creates table schemas if they do not exist and enables WAL mode on SQLite."""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            if "sqlite" in str(self._engine.url):
                await conn.execute(sa.text("PRAGMA journal_mode=WAL;"))
                await conn.execute(sa.text("PRAGMA synchronous=NORMAL;"))
                await conn.execute(sa.text("PRAGMA busy_timeout=30000;"))
                for col_stmt in (
                    "ALTER TABLE jobs ADD COLUMN video_language VARCHAR(16) DEFAULT 'auto'",
                    "ALTER TABLE jobs ADD COLUMN target_clip_count INTEGER DEFAULT 5",
                    "ALTER TABLE jobs ADD COLUMN min_clip_duration FLOAT DEFAULT 30.0",
                    "ALTER TABLE jobs ADD COLUMN max_clip_duration FLOAT DEFAULT 60.0",
                    "ALTER TABLE jobs ADD COLUMN copy_language VARCHAR(16) DEFAULT 'en'",
                ):
                    try:
                        await conn.execute(sa.text(col_stmt))
                    except Exception:
                        pass
        billing_repo = SqliteBillingRepository(
            engine=self._engine,
            session_factory=self._session_factory,
        )
        await billing_repo.seed_default_packages()
        logger.info("sqlite_repository_initialized", status="tables_created_and_wal_enabled")

    async def create(self, job: JobEntity) -> JobEntity:
        """Persists a new JobEntity record transactionally."""
        model = JobModel(
            id=job.id,
            user_id=job.user_id,
            source_url=job.source_url,
            local_source_path=job.local_source_path,
            video_language=job.video_language,
            target_clip_count=job.target_clip_count,
            min_clip_duration=job.min_clip_duration,
            max_clip_duration=job.max_clip_duration,
            copy_language=job.copy_language,
            status=job.status.value,
            current_stage=job.current_stage,
            stage_progress=job.stage_progress,
            error_message=job.error_message,
            error_details=job.error_details,
            retry_count=job.retry_count,
            max_retries=job.max_retries,
            cancellation_requested=job.cancellation_requested,
            media_metadata=job.media_metadata,
            transcript_path=job.transcript_path,
            clip_candidates=job.clip_candidates,
            rendered_clips=job.rendered_clips,
            clips=job.clips,
            created_at=job.created_at,
            updated_at=job.updated_at,
            completed_at=job.completed_at,
        )
        async with self._session_factory() as session, session.begin():
            session.add(model)
        logger.debug("job_created_in_db", job_id=job.id, status=job.status.value)
        return job

    async def get_by_id(self, job_id: str) -> JobEntity | None:
        """Retrieves a JobEntity by unique ID."""
        async with self._session_factory() as session:
            model = await session.get(JobModel, job_id)
            if model is None:
                return None
            return self._to_entity(model)

    async def update(self, job: JobEntity) -> JobEntity:
        """Updates an existing JobEntity record with fresh status, progress, and metadata."""
        async with self._session_factory() as session, session.begin():
            model = await session.get(JobModel, job.id)
            if model is None:
                raise KeyError(f"Job with id {job.id} not found in database")

            model.source_url = job.source_url
            model.local_source_path = job.local_source_path
            model.status = job.status.value
            model.current_stage = job.current_stage
            model.stage_progress = job.stage_progress
            model.error_message = job.error_message
            model.error_details = job.error_details
            model.retry_count = job.retry_count
            model.max_retries = job.max_retries
            model.cancellation_requested = job.cancellation_requested
            model.media_metadata = job.media_metadata
            model.transcript_path = job.transcript_path
            model.clip_candidates = job.clip_candidates
            model.rendered_clips = job.rendered_clips
            model.clips = job.clips
            model.updated_at = job.updated_at
            model.completed_at = job.completed_at

        logger.debug("job_updated_in_db", job_id=job.id, status=job.status.value)
        return job

    async def list_jobs(
        self,
        status: JobStatus | None = None,
        user_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[JobEntity]:
        """Lists jobs with optional status and user filter, ordered newest first."""
        query = sa.select(JobModel).order_by(JobModel.created_at.desc())
        if status is not None:
            query = query.where(JobModel.status == status.value)
        if user_id is not None:
            query = query.where(JobModel.user_id == user_id)
        query = query.limit(limit).offset(offset)

        async with self._session_factory() as session:
            result = await session.execute(query)
            models = result.scalars().all()
            return [self._to_entity(m) for m in models]

    async def delete(self, job_id: str) -> bool:
        """Deletes a job record by ID."""
        async with self._session_factory() as session, session.begin():
            model = await session.get(JobModel, job_id)
            if model is None:
                return False
            await session.delete(model)
            return True

    async def count_jobs(
        self,
        status: JobStatus | None = None,
        user_id: str | None = None,
    ) -> int:
        """Counts jobs with optional status and user filter."""
        query = sa.select(sa.func.count(JobModel.id))
        if status is not None:
            query = query.where(JobModel.status == status.value)
        if user_id is not None:
            query = query.where(JobModel.user_id == user_id)

        async with self._session_factory() as session:
            result = await session.execute(query)
            return int(result.scalar() or 0)

    async def reconcile_stale_jobs(self, max_age_hours: float = 2.0) -> int:
        """Marks any non-terminal jobs older than max_age_hours (default 2 hours) without active updates as CANCELLED."""
        cutoff = datetime.now(UTC) - timedelta(hours=max_age_hours)
        async with self._session_factory() as session, session.begin():
            query = (
                sa.update(JobModel)
                .where(
                    JobModel.status.in_([
                        JobStatus.DOWNLOADING.value,
                        JobStatus.TRANSCRIBING.value,
                        JobStatus.ANALYZING.value,
                        JobStatus.RENDERING.value,
                        JobStatus.PENDING.value,
                    ]),
                    JobModel.updated_at < cutoff,
                )
                .values(
                    status=JobStatus.CANCELLED.value,
                    current_stage="Job abandoned (process terminated or inactive)",
                    error_message=f"Job was inactive with no worker heartbeat for >{int(max_age_hours * 60)} minutes.",
                    completed_at=datetime.now(UTC),
                )
            )
            result = await session.execute(query)
            reconciled = result.rowcount or 0
            if reconciled > 0:
                logger.info("reconciled_stale_jobs", count=reconciled, cutoff=cutoff.isoformat())
            return reconciled

    async def purge_expired_clips(self, max_age_hours: float = 24.0) -> list[str]:
        """Finds completed jobs older than max_age_hours, marks rendered clips as expired,

        and returns the list of purged job IDs so cloud assets can be deleted.
        """
        cutoff = datetime.now(UTC) - timedelta(hours=max_age_hours)
        purged_job_ids: list[str] = []
        async with self._session_factory() as session, session.begin():
            query = (
                sa.select(JobModel)
                .where(
                    JobModel.status == JobStatus.COMPLETED.value,
                    JobModel.completed_at < cutoff,
                )
            )
            result = await session.execute(query)
            jobs = result.scalars().all()
            for job_model in jobs:
                if job_model.rendered_clips:
                    has_active = any(not c.get("expired") for c in job_model.rendered_clips if isinstance(c, dict))
                    if has_active:
                        purged_job_ids.append(job_model.id)
                        expired_clips = []
                        for c in job_model.rendered_clips:
                            if isinstance(c, dict):
                                c_copy = dict(c)
                                c_copy["expired"] = True
                                c_copy.pop("video_url", None)
                                c_copy.pop("thumbnail_url", None)
                                c_copy.pop("video_path", None)
                                expired_clips.append(c_copy)
                        job_model.rendered_clips = expired_clips

        if purged_job_ids:
            logger.info("purged_expired_clips_records", count=len(purged_job_ids), cutoff=cutoff.isoformat())
        return purged_job_ids

    async def close(self) -> None:
        """Disposes the underlying database engine connections."""
        await self._engine.dispose()

    @staticmethod
    def _to_entity(model: JobModel) -> JobEntity:
        return JobEntity(
            id=model.id,
            user_id=model.user_id,
            source_url=model.source_url,
            local_source_path=model.local_source_path,
            video_language=getattr(model, "video_language", "auto") or "auto",
            target_clip_count=getattr(model, "target_clip_count", 5) or 5,
            min_clip_duration=getattr(model, "min_clip_duration", 30.0) or 30.0,
            max_clip_duration=getattr(model, "max_clip_duration", 60.0) or 60.0,
            copy_language=getattr(model, "copy_language", "en") or "en",
            status=JobStatus(model.status),
            current_stage=model.current_stage,
            stage_progress=model.stage_progress,
            error_message=model.error_message,
            error_details=model.error_details,
            retry_count=model.retry_count,
            max_retries=model.max_retries,
            cancellation_requested=model.cancellation_requested,
            media_metadata=model.media_metadata,
            transcript_path=model.transcript_path,
            clip_candidates=model.clip_candidates or [],
            rendered_clips=model.rendered_clips or [],
            clips=model.clips or [],
            created_at=_ensure_utc(model.created_at) or datetime.now(UTC),
            updated_at=_ensure_utc(model.updated_at) or datetime.now(UTC),
            completed_at=_ensure_utc(model.completed_at),
        )


class SqliteUserRepository(IUserRepository):
    """Asynchronous SQLAlchemy 2.0 implementation of IUserRepository."""

    def __init__(
        self,
        db_url: str = "sqlite+aiosqlite:///julius.db",
        engine: AsyncEngine | None = None,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ) -> None:
        if engine is not None:
            self._engine = engine
        elif ":memory:" in db_url:
            from sqlalchemy.pool import StaticPool

            self._engine = create_async_engine(
                db_url,
                echo=False,
                poolclass=StaticPool,
                connect_args={"check_same_thread": False, "timeout": 30.0},
            )
        else:
            if "sqlite" in db_url:
                connect_args = {"timeout": 30.0, "check_same_thread": False}
                self._engine = create_async_engine(db_url, echo=False, connect_args=connect_args)
            elif "postgresql" in db_url or "postgres" in db_url:
                normalized_url = db_url
                if normalized_url.startswith("postgres://"):
                    normalized_url = normalized_url.replace("postgres://", "postgresql+asyncpg://", 1)
                elif normalized_url.startswith("postgresql://") and not normalized_url.startswith("postgresql+"):
                    normalized_url = normalized_url.replace("postgresql://", "postgresql+asyncpg://", 1)
                self._engine = create_async_engine(
                    normalized_url,
                    echo=False,
                    pool_size=10,
                    max_overflow=20,
                    pool_pre_ping=True,
                    pool_recycle=300,
                )
            else:
                self._engine = create_async_engine(db_url, echo=False)

        if session_factory is not None:
            self._session_factory = session_factory
        else:
            self._session_factory = async_sessionmaker(
                self._engine,
                expire_on_commit=False,
                autoflush=False,
            )

    async def init_db(self) -> None:
        """Creates table schemas if they do not exist."""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            if "sqlite" in str(self._engine.url):
                await conn.execute(sa.text("PRAGMA journal_mode=WAL;"))
                await conn.execute(sa.text("PRAGMA synchronous=NORMAL;"))
                await conn.execute(sa.text("PRAGMA busy_timeout=30000;"))

    async def create(self, user: UserEntity) -> UserEntity:
        """Persists a new UserEntity record."""
        model = UserModel(
            id=user.id,
            email=user.email.lower().strip(),
            google_sub=user.google_sub,
            hashed_password=user.hashed_password,
            full_name=user.full_name,
            avatar_url=user.avatar_url,
            is_verified=user.is_verified,
            is_active=user.is_active,
            created_at=user.created_at,
            updated_at=user.updated_at,
        )
        async with self._session_factory() as session, session.begin():
            session.add(model)
        logger.debug("user_created_in_db", user_id=user.id, email=user.email)
        return user

    async def get_by_id(self, user_id: str) -> UserEntity | None:
        """Retrieves a UserEntity by unique ID."""
        async with self._session_factory() as session:
            model = await session.get(UserModel, user_id)
            if model is None:
                return None
            return self._to_entity(model)

    async def get_by_email(self, email: str) -> UserEntity | None:
        """Retrieves a UserEntity by unique email address (case-insensitive)."""
        clean_email = email.strip().lower()
        query = sa.select(UserModel).where(sa.func.lower(UserModel.email) == clean_email)
        async with self._session_factory() as session:
            result = await session.execute(query)
            model = result.scalar_one_or_none()
            if model is None:
                return None
            return self._to_entity(model)

    async def get_by_google_sub(self, google_sub: str) -> UserEntity | None:
        """Retrieves a UserEntity by unique Google account subject ID."""
        clean_sub = google_sub.strip()
        query = sa.select(UserModel).where(UserModel.google_sub == clean_sub)
        async with self._session_factory() as session:
            result = await session.execute(query)
            model = result.scalar_one_or_none()
            if model is None:
                return None
            return self._to_entity(model)

    async def update(self, user: UserEntity) -> UserEntity:
        """Updates an existing UserEntity record."""
        async with self._session_factory() as session, session.begin():
            model = await session.get(UserModel, user.id)
            if model is None:
                raise KeyError(f"User with id {user.id} not found in database")

            model.email = user.email.lower().strip()
            model.google_sub = user.google_sub
            model.hashed_password = user.hashed_password
            model.full_name = user.full_name
            model.avatar_url = user.avatar_url
            model.is_verified = user.is_verified
            model.is_active = user.is_active
            model.updated_at = user.updated_at

        logger.debug("user_updated_in_db", user_id=user.id, email=user.email)
        return user

    async def close(self) -> None:
        """Disposes the underlying database engine connections."""
        await self._engine.dispose()

    @staticmethod
    def _to_entity(model: UserModel) -> UserEntity:
        return UserEntity(
            id=model.id,
            email=model.email,
            google_sub=model.google_sub,
            hashed_password=model.hashed_password,
            full_name=model.full_name,
            avatar_url=model.avatar_url,
            is_verified=model.is_verified,
            is_active=model.is_active,
            created_at=_ensure_utc(model.created_at) or datetime.now(UTC),
            updated_at=_ensure_utc(model.updated_at) or datetime.now(UTC),
        )


class SqliteBillingRepository(IBillingRepository):
    """Asynchronous SQLAlchemy 2.0 implementation of IBillingRepository."""

    def __init__(
        self,
        db_url: str = "sqlite+aiosqlite:///julius.db",
        engine: AsyncEngine | None = None,
        session_factory: async_sessionmaker[AsyncSession] | None = None,
    ) -> None:
        if engine is not None:
            self._engine = engine
        elif ":memory:" in db_url:
            from sqlalchemy.pool import StaticPool

            self._engine = create_async_engine(
                db_url,
                echo=False,
                poolclass=StaticPool,
                connect_args={"check_same_thread": False, "timeout": 30.0},
            )
        else:
            if "sqlite" in db_url:
                connect_args = {"timeout": 30.0, "check_same_thread": False}
                self._engine = create_async_engine(db_url, echo=False, connect_args=connect_args)
            elif "postgresql" in db_url or "postgres" in db_url:
                normalized_url = db_url
                if normalized_url.startswith("postgres://"):
                    normalized_url = normalized_url.replace("postgres://", "postgresql+asyncpg://", 1)
                elif normalized_url.startswith("postgresql://") and not normalized_url.startswith("postgresql+"):
                    normalized_url = normalized_url.replace("postgresql://", "postgresql+asyncpg://", 1)
                self._engine = create_async_engine(
                    normalized_url,
                    echo=False,
                    pool_size=10,
                    max_overflow=20,
                    pool_pre_ping=True,
                    pool_recycle=300,
                )
            else:
                self._engine = create_async_engine(db_url, echo=False)

        if session_factory is not None:
            self._session_factory = session_factory
        else:
            self._session_factory = async_sessionmaker(
                self._engine,
                expire_on_commit=False,
                autoflush=False,
            )

    async def init_db(self) -> None:
        """Creates table schemas if they do not exist and seeds initial packages."""
        async with self._engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
            if "sqlite" in str(self._engine.url):
                await conn.execute(sa.text("PRAGMA journal_mode=WAL;"))
                await conn.execute(sa.text("PRAGMA synchronous=NORMAL;"))
                await conn.execute(sa.text("PRAGMA busy_timeout=30000;"))
        await self.seed_default_packages()

    async def seed_default_packages(self) -> None:
        """Seeds standard credit packages if no packages exist."""
        default_packages = [
            CreditPackageEntity(
                id="starter_100",
                name="Starter Pack",
                credits=100,
                price_usd_cents=1000,   # $10.00 ($1.00/clip)
                price_inr_paise=79900,  # ₹799.00
                paddle_price_id="pri_01m7j9caesmfwchgb0hqh28f2a",
                badge=None,
                sort_order=1,
            ),
            CreditPackageEntity(
                id="creator_500",
                name="Creator Pack",
                credits=500,
                price_usd_cents=4000,   # $40.00 ($0.80/clip, 20% off)
                price_inr_paise=299900, # ₹2,999.00
                paddle_price_id="pri_01m7j9cbyfy1mvyxbnf45ecknm",
                badge="Popular",
                sort_order=2,
            ),
            CreditPackageEntity(
                id="pro_1500",
                name="Pro Studio",
                credits=1500,
                price_usd_cents=9900,   # $99.00 ($0.66/clip, 34% off)
                price_inr_paise=749900, # ₹7,499.00
                paddle_price_id="pri_01m7j9ccjz42pdh5d63je6waxn",
                badge="Best Value",
                sort_order=3,
            ),
            CreditPackageEntity(
                id="studio_5000",
                name="Agency Scale",
                credits=5000,
                price_usd_cents=24900,  # $249.00 ($0.50/clip, 50% off)
                price_inr_paise=1899900,# ₹18,999.00
                paddle_price_id="pri_01m7j9cd85cdtk9nytn8q7gd54",
                badge="Agency",
                sort_order=4,
            ),
        ]

        async with self._session_factory() as session, session.begin():
            existing = await session.execute(sa.select(CreditPackageModel).limit(1))
            if existing.scalar_one_or_none() is None:
                for pkg in default_packages:
                    model = CreditPackageModel(
                        id=pkg.id,
                        name=pkg.name,
                        credits=pkg.credits,
                        price_usd_cents=pkg.price_usd_cents,
                        price_inr_paise=pkg.price_inr_paise,
                        paddle_price_id=pkg.paddle_price_id,
                        badge=pkg.badge,
                        is_active=pkg.is_active,
                        sort_order=pkg.sort_order,
                        created_at=pkg.created_at,
                    )
                    session.add(model)
                logger.info("seeded_default_credit_packages", count=len(default_packages))

    # --- Wallet Lifecycle ---
    async def get_or_create_wallet(self, user_id: str) -> CreditWalletEntity:
        """Retrieves user wallet, automatically creating an empty one if not found."""
        async with self._session_factory() as session, session.begin():
            query = sa.select(CreditWalletModel).where(CreditWalletModel.user_id == user_id)
            result = await session.execute(query)
            model = result.scalar_one_or_none()
            if model is None:
                now = datetime.now(UTC)
                model = CreditWalletModel(
                    id=uuid.uuid4().hex,
                    user_id=user_id,
                    available_balance=0,
                    reserved_balance=0,
                    lifetime_purchased=0,
                    lifetime_consumed=0,
                    lifetime_promotional=0,
                    version=1,
                    created_at=now,
                    updated_at=now,
                )
                session.add(model)
                await session.flush()
                logger.info("created_new_credit_wallet", user_id=user_id, wallet_id=model.id)
            return self._wallet_to_entity(model)

    async def get_wallet_by_user_id(self, user_id: str) -> CreditWalletEntity | None:
        """Retrieves wallet by user ID without creation."""
        async with self._session_factory() as session:
            query = sa.select(CreditWalletModel).where(CreditWalletModel.user_id == user_id)
            result = await session.execute(query)
            model = result.scalar_one_or_none()
            return self._wallet_to_entity(model) if model else None

    async def update_wallet(self, wallet: CreditWalletEntity) -> CreditWalletEntity:
        """Persists updated balance and increments optimistic version."""
        async with self._session_factory() as session, session.begin():
            model = await session.get(CreditWalletModel, wallet.id)
            if model is None:
                raise KeyError(f"Wallet with ID {wallet.id} not found")

            if model.version != wallet.version:
                raise ValueError(
                    f"Optimistic lock conflict on wallet {wallet.id}: "
                    f"expected version {wallet.version}, found {model.version}"
                )

            model.available_balance = wallet.available_balance
            model.reserved_balance = wallet.reserved_balance
            model.lifetime_purchased = wallet.lifetime_purchased
            model.lifetime_consumed = wallet.lifetime_consumed
            model.lifetime_promotional = wallet.lifetime_promotional
            model.version = wallet.version + 1
            model.updated_at = datetime.now(UTC)

            wallet.version = model.version
            wallet.updated_at = model.updated_at
            return wallet

    # --- Immutable Ledger ---
    async def record_ledger_entry(self, entry: CreditLedgerEntity) -> CreditLedgerEntity:
        """Records an immutable audit entry into the ledger with idempotency check."""
        async with self._session_factory() as session, session.begin():
            existing_q = sa.select(CreditLedgerModel).where(
                CreditLedgerModel.idempotency_key == entry.idempotency_key
            )
            existing_res = await session.execute(existing_q)
            existing = existing_res.scalar_one_or_none()
            if existing is not None:
                return self._ledger_to_entity(existing)

            model = CreditLedgerModel(
                id=entry.id,
                wallet_id=entry.wallet_id,
                user_id=entry.user_id,
                amount=entry.amount,
                balance_after=entry.balance_after,
                transaction_type=entry.transaction_type.value,
                reference_id=entry.reference_id,
                idempotency_key=entry.idempotency_key,
                description=entry.description,
                metadata_json=entry.metadata,
                created_at=entry.created_at,
            )
            session.add(model)
        return entry

    async def get_ledger_by_idempotency_key(
        self,
        idempotency_key: str,
    ) -> CreditLedgerEntity | None:
        """Checks whether a ledger entry with this idempotency key already exists."""
        async with self._session_factory() as session:
            query = sa.select(CreditLedgerModel).where(
                CreditLedgerModel.idempotency_key == idempotency_key
            )
            result = await session.execute(query)
            model = result.scalar_one_or_none()
            return self._ledger_to_entity(model) if model else None

    async def list_ledger_entries(
        self,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[CreditLedgerEntity]:
        """Returns ordered ledger history for a user (newest first)."""
        async with self._session_factory() as session:
            query = (
                sa.select(CreditLedgerModel)
                .where(CreditLedgerModel.user_id == user_id)
                .order_by(CreditLedgerModel.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            result = await session.execute(query)
            return [self._ledger_to_entity(m) for m in result.scalars().all()]

    async def count_ledger_entries(self, user_id: str) -> int:
        """Returns total ledger count for user pagination."""
        async with self._session_factory() as session:
            query = (
                sa.select(sa.func.count(CreditLedgerModel.id))
                .where(CreditLedgerModel.user_id == user_id)
            )
            result = await session.execute(query)
            return int(result.scalar_one() or 0)

    # --- Two-Phase Reservations ---
    async def create_reservation(
        self,
        reservation: CreditReservationEntity,
    ) -> CreditReservationEntity:
        """Saves a new credit hold."""
        async with self._session_factory() as session, session.begin():
            model = CreditReservationModel(
                id=reservation.id,
                wallet_id=reservation.wallet_id,
                user_id=reservation.user_id,
                job_id=reservation.job_id,
                amount_reserved=reservation.amount_reserved,
                amount_captured=reservation.amount_captured,
                amount_released=reservation.amount_released,
                status=reservation.status.value,
                idempotency_key=reservation.idempotency_key,
                expires_at=reservation.expires_at,
                created_at=reservation.created_at,
                updated_at=reservation.updated_at,
            )
            session.add(model)
        return reservation

    async def get_reservation_by_job_id(
        self,
        job_id: str,
    ) -> CreditReservationEntity | None:
        """Retrieves credit reservation by job ID."""
        async with self._session_factory() as session:
            query = sa.select(CreditReservationModel).where(
                CreditReservationModel.job_id == job_id
            )
            result = await session.execute(query)
            model = result.scalar_one_or_none()
            return self._reservation_to_entity(model) if model else None

    async def update_reservation(
        self,
        reservation: CreditReservationEntity,
    ) -> CreditReservationEntity:
        """Updates reservation amounts and status."""
        async with self._session_factory() as session, session.begin():
            model = await session.get(CreditReservationModel, reservation.id)
            if model is None:
                raise KeyError(f"Reservation with ID {reservation.id} not found")
            model.amount_captured = reservation.amount_captured
            model.amount_released = reservation.amount_released
            model.status = reservation.status.value
            model.updated_at = datetime.now(UTC)

            reservation.updated_at = model.updated_at
            return reservation

    async def list_active_reservations(
        self,
        user_id: str | None = None,
    ) -> list[CreditReservationEntity]:
        """Lists active holds."""
        async with self._session_factory() as session:
            query = sa.select(CreditReservationModel).where(
                CreditReservationModel.status.in_(["ACTIVE", "PARTIALLY_CAPTURED"])
            )
            if user_id:
                query = query.where(CreditReservationModel.user_id == user_id)
            result = await session.execute(query)
            return [self._reservation_to_entity(m) for m in result.scalars().all()]

    # --- Packages ---
    async def list_packages(self, active_only: bool = True) -> list[CreditPackageEntity]:
        """Returns credit packages."""
        async with self._session_factory() as session:
            query = sa.select(CreditPackageModel).order_by(CreditPackageModel.sort_order.asc())
            if active_only:
                query = query.where(CreditPackageModel.is_active == True)  # noqa: E712
            result = await session.execute(query)
            return [self._package_to_entity(m) for m in result.scalars().all()]

    async def get_package_by_id(self, package_id: str) -> CreditPackageEntity | None:
        """Retrieves package by ID."""
        async with self._session_factory() as session:
            model = await session.get(CreditPackageModel, package_id)
            return self._package_to_entity(model) if model else None

    async def upsert_package(self, package: CreditPackageEntity) -> CreditPackageEntity:
        """Creates or updates a package."""
        async with self._session_factory() as session, session.begin():
            model = await session.get(CreditPackageModel, package.id)
            if model is None:
                model = CreditPackageModel(
                    id=package.id,
                    name=package.name,
                    credits=package.credits,
                    price_usd_cents=package.price_usd_cents,
                    price_inr_paise=package.price_inr_paise,
                    paddle_price_id=package.paddle_price_id,
                    badge=package.badge,
                    is_active=package.is_active,
                    sort_order=package.sort_order,
                    created_at=package.created_at,
                )
                session.add(model)
            else:
                model.name = package.name
                model.credits = package.credits
                model.price_usd_cents = package.price_usd_cents
                model.price_inr_paise = package.price_inr_paise
                model.paddle_price_id = package.paddle_price_id
                model.badge = package.badge
                model.is_active = package.is_active
                model.sort_order = package.sort_order
        return package

    # --- Payments ---
    async def create_payment(
        self,
        payment: PaymentTransactionEntity,
    ) -> PaymentTransactionEntity:
        """Records initial payment transaction."""
        async with self._session_factory() as session, session.begin():
            model = PaymentTransactionModel(
                id=payment.id,
                user_id=payment.user_id,
                package_id=payment.package_id,
                provider=payment.provider,
                provider_order_id=payment.provider_order_id,
                provider_payment_id=payment.provider_payment_id,
                idempotency_key=payment.idempotency_key,
                amount=payment.amount,
                currency=payment.currency,
                credits_awarded=payment.credits_awarded,
                status=payment.status.value,
                metadata_json=payment.metadata,
                created_at=payment.created_at,
                updated_at=payment.updated_at,
            )
            session.add(model)
        return payment

    async def get_payment_by_id(self, payment_id: str) -> PaymentTransactionEntity | None:
        """Retrieves payment by UUID."""
        async with self._session_factory() as session:
            model = await session.get(PaymentTransactionModel, payment_id)
            return self._payment_to_entity(model) if model else None

    async def get_payment_by_idempotency_key(
        self,
        idempotency_key: str,
    ) -> PaymentTransactionEntity | None:
        """Retrieves payment by idempotency key."""
        async with self._session_factory() as session:
            query = sa.select(PaymentTransactionModel).where(
                PaymentTransactionModel.idempotency_key == idempotency_key
            )
            result = await session.execute(query)
            model = result.scalar_one_or_none()
            return self._payment_to_entity(model) if model else None

    async def get_payment_by_provider_order(
        self,
        provider: str,
        order_id: str,
    ) -> PaymentTransactionEntity | None:
        """Retrieves payment by external provider order ID."""
        async with self._session_factory() as session:
            query = sa.select(PaymentTransactionModel).where(
                sa.and_(
                    PaymentTransactionModel.provider == provider,
                    PaymentTransactionModel.provider_order_id == order_id,
                )
            )
            result = await session.execute(query)
            model = result.scalar_one_or_none()
            return self._payment_to_entity(model) if model else None

    async def update_payment(
        self,
        payment: PaymentTransactionEntity,
    ) -> PaymentTransactionEntity:
        """Updates payment transaction status and external IDs."""
        async with self._session_factory() as session, session.begin():
            model = await session.get(PaymentTransactionModel, payment.id)
            if model is None:
                raise KeyError(f"Payment with ID {payment.id} not found")
            model.provider_order_id = payment.provider_order_id
            model.provider_payment_id = payment.provider_payment_id
            model.status = payment.status.value
            model.metadata_json = payment.metadata
            model.updated_at = datetime.now(UTC)

            payment.updated_at = model.updated_at
            return payment

    async def list_payments(
        self,
        user_id: str,
        limit: int = 50,
        offset: int = 0,
    ) -> list[PaymentTransactionEntity]:
        """Lists payments for user."""
        async with self._session_factory() as session:
            query = (
                sa.select(PaymentTransactionModel)
                .where(PaymentTransactionModel.user_id == user_id)
                .order_by(PaymentTransactionModel.created_at.desc())
                .limit(limit)
                .offset(offset)
            )
            result = await session.execute(query)
            return [self._payment_to_entity(m) for m in result.scalars().all()]

    async def close(self) -> None:
        """Disposes engine."""
        await self._engine.dispose()

    # --- Internal Entity Mappers ---
    @staticmethod
    def _wallet_to_entity(model: CreditWalletModel) -> CreditWalletEntity:
        return CreditWalletEntity(
            id=model.id,
            user_id=model.user_id,
            available_balance=model.available_balance,
            reserved_balance=model.reserved_balance,
            lifetime_purchased=model.lifetime_purchased,
            lifetime_consumed=model.lifetime_consumed,
            lifetime_promotional=model.lifetime_promotional,
            version=model.version,
            created_at=_ensure_utc(model.created_at) or datetime.now(UTC),
            updated_at=_ensure_utc(model.updated_at) or datetime.now(UTC),
        )

    @staticmethod
    def _ledger_to_entity(model: CreditLedgerModel) -> CreditLedgerEntity:
        return CreditLedgerEntity(
            id=model.id,
            wallet_id=model.wallet_id,
            user_id=model.user_id,
            amount=model.amount,
            balance_after=model.balance_after,
            transaction_type=TransactionType(model.transaction_type),
            reference_id=model.reference_id,
            idempotency_key=model.idempotency_key,
            description=model.description,
            metadata=dict(model.metadata_json or {}),
            created_at=_ensure_utc(model.created_at) or datetime.now(UTC),
        )

    @staticmethod
    def _reservation_to_entity(model: CreditReservationModel) -> CreditReservationEntity:
        return CreditReservationEntity(
            id=model.id,
            wallet_id=model.wallet_id,
            user_id=model.user_id,
            job_id=model.job_id,
            amount_reserved=model.amount_reserved,
            amount_captured=model.amount_captured,
            amount_released=model.amount_released,
            status=ReservationStatus(model.status),
            idempotency_key=model.idempotency_key,
            expires_at=_ensure_utc(model.expires_at),
            created_at=_ensure_utc(model.created_at) or datetime.now(UTC),
            updated_at=_ensure_utc(model.updated_at) or datetime.now(UTC),
        )

    @staticmethod
    def _package_to_entity(model: CreditPackageModel) -> CreditPackageEntity:
        return CreditPackageEntity(
            id=model.id,
            name=model.name,
            credits=model.credits,
            price_usd_cents=model.price_usd_cents,
            price_inr_paise=model.price_inr_paise,
            paddle_price_id=model.paddle_price_id,
            badge=model.badge,
            is_active=model.is_active,
            sort_order=model.sort_order,
            created_at=_ensure_utc(model.created_at) or datetime.now(UTC),
        )

    @staticmethod
    def _payment_to_entity(model: PaymentTransactionModel) -> PaymentTransactionEntity:
        return PaymentTransactionEntity(
            id=model.id,
            user_id=model.user_id,
            package_id=model.package_id,
            provider=model.provider,
            provider_order_id=model.provider_order_id,
            provider_payment_id=model.provider_payment_id,
            idempotency_key=model.idempotency_key,
            amount=model.amount,
            currency=model.currency,
            credits_awarded=model.credits_awarded,
            status=PaymentStatus(model.status),
            metadata=dict(model.metadata_json or {}),
            created_at=_ensure_utc(model.created_at) or datetime.now(UTC),
            updated_at=_ensure_utc(model.updated_at) or datetime.now(UTC),
        )

