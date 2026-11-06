"""Job Repository Interface Port.

Declares contract for persisting and querying JobEntity aggregate roots.
"""

from abc import ABC, abstractmethod

from julius.domain.models.job import JobEntity, JobStatus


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
        limit: int = 50,
        offset: int = 0,
    ) -> list[JobEntity]:
        """Lists jobs with optional filtering by execution status."""
