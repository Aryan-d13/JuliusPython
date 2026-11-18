"""Repository Interface Ports for Jobs and Users.

Declares contracts for persisting and querying JobEntity and UserEntity aggregate roots.
"""

from abc import ABC, abstractmethod

from julius.domain.models.job import JobEntity, JobStatus
from julius.domain.models.user import UserEntity


class IJobRepository(ABC):
    """Abstract port for durable Job metadata persistence."""

    @abstractmethod
    async def create(self, job: JobEntity) -> JobEntity:
        """Persists a new JobEntity record."""

    @abstractmethod
    async def get_by_id(self, job_id: str) -> JobEntity | None:
        """Retrieves a JobEntity by its unique identifier."""

    @abstractmethod
    async def update(self, job: JobEntity) -> JobEntity:
        """Updates an existing JobEntity record with fresh status and progress."""

    @abstractmethod
    async def list_jobs(
        self,
        status: JobStatus | None = None,
        user_id: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[JobEntity]:
        """Lists jobs with optional filtering by execution status and user ID."""

    @abstractmethod
    async def count_jobs(
        self,
        status: JobStatus | None = None,
        user_id: str | None = None,
    ) -> int:
        """Counts jobs with optional status and user ID filters."""

    @abstractmethod
    async def reconcile_stale_jobs(self, max_age_hours: float = 2.0) -> int:
        """Reconciles stale non-terminal jobs older than max_age_hours to terminal state."""

    @abstractmethod
    async def purge_expired_clips(self, max_age_hours: float = 24.0) -> list[str]:
        """Purges rendered clip URLs for completed jobs older than max_age_hours."""


class IUserRepository(ABC):
    """Abstract port for durable User entity persistence."""

    @abstractmethod
    async def create(self, user: UserEntity) -> UserEntity:
        """Persists a new UserEntity record."""

    @abstractmethod
    async def get_by_id(self, user_id: str) -> UserEntity | None:
        """Retrieves a UserEntity by its unique identifier."""

    @abstractmethod
    async def get_by_email(self, email: str) -> UserEntity | None:
        """Retrieves a UserEntity by its unique email address."""

    @abstractmethod
    async def get_by_google_sub(self, google_sub: str) -> UserEntity | None:
        """Retrieves a UserEntity by its immutable Google account subject ID."""

    @abstractmethod
    async def update(self, user: UserEntity) -> UserEntity:
        """Updates an existing UserEntity record."""

