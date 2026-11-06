"""Task Queue Interface Port.

Declares contract for distributed background task brokering and distributed locks.
"""

from abc import ABC, abstractmethod


class ITaskQueue(ABC):
    """Abstract port for asynchronous background task scheduling and worker dispatch."""

    @abstractmethod
    async def enqueue_job(self, job_id: str, priority: int = 0) -> bool:
        """Pushes a job identifier to the processing queue.

        Args:
            job_id: Unique identifier of the job to process.
            priority: Scheduling priority (higher executes sooner).

        Returns:
            True if successfully enqueued.
        """

    @abstractmethod
    async def dequeue_job(self, timeout_seconds: int = 5) -> str | None:
        """Pulls the next available job identifier from the queue.

        Args:
            timeout_seconds: Blocking wait duration if queue is empty.

        Returns:
            job_id string if available, None on timeout.
        """

    @abstractmethod
    async def acquire_lease(self, resource_key: str, ttl_seconds: int = 180) -> bool:
        """Acquires an atomic distributed lease lock with an automatic TTL.

        Args:
            resource_key: Unique lock identifier.
            ttl_seconds: Lease duration before automatic release.

        Returns:
            True if lock was acquired, False if already held.
        """

    @abstractmethod
    async def release_lease(self, resource_key: str) -> bool:
        """Releases a distributed lease lock."""
