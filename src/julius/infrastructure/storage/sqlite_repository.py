"""Async SQLAlchemy Repository for Job Entity Persistence.

Implements IJobRepository with support for SQLite and PostgreSQL via SQLAlchemy 2.0.
"""

from datetime import UTC, datetime
from typing import Any

import sqlalchemy as sa
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from julius.core.logging import get_logger
from julius.domain.interfaces.repository import IJobRepository
from julius.domain.models.job import JobEntity, JobStatus

logger = get_logger(__name__)


class Base(DeclarativeBase):
    """Base declarative class for persistence models."""


class JobModel(Base):
    """SQLAlchemy model representing a persistent video processing job record."""

    __tablename__ = "jobs"

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True, index=True)
    source_url: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    local_source_path: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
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
            connect_args: dict[str, Any] = {}
            if "sqlite" in db_url:
                connect_args = {"timeout": 30.0, "check_same_thread": False}
            self._engine = create_async_engine(db_url, echo=False, connect_args=connect_args)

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
        logger.info("sqlite_repository_initialized", status="tables_created_and_wal_enabled")

    async def create(self, job: JobEntity) -> JobEntity:
        """Persists a new JobEntity record transactionally."""
        model = JobModel(
            id=job.id,
            source_url=job.source_url,
            local_source_path=job.local_source_path,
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
        limit: int = 50,
        offset: int = 0,
    ) -> list[JobEntity]:
        """Lists jobs with optional status filter, ordered newest first."""
        query = sa.select(JobModel).order_by(JobModel.created_at.desc())
        if status is not None:
            query = query.where(JobModel.status == status.value)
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

    async def count_jobs(self, status: JobStatus | None = None) -> int:
        """Counts jobs with optional status filter."""
        query = sa.select(sa.func.count(JobModel.id))
        if status is not None:
            query = query.where(JobModel.status == status.value)

        async with self._session_factory() as session:
            result = await session.execute(query)
            return int(result.scalar() or 0)

    async def close(self) -> None:
        """Disposes the underlying database engine connections."""
        await self._engine.dispose()

    @staticmethod
    def _to_entity(model: JobModel) -> JobEntity:
        return JobEntity(
            id=model.id,
            source_url=model.source_url,
            local_source_path=model.local_source_path,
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
