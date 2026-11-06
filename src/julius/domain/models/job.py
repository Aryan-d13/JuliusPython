"""Job Domain Model.

Defines the video processing job entity and its deterministic state machine.
"""

from datetime import UTC, datetime
from enum import Enum

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    """Lifecycle statuses for a Julius video processing job."""

    PENDING = "PENDING"
    INGESTING = "INGESTING"
    TRANSCRIBING = "TRANSCRIBING"
    ANALYZING = "ANALYZING"
    RENDERING = "RENDERING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"

    @property
    def is_terminal(self) -> bool:
        """Determines if the state is terminal (no further transitions permitted)."""
        return self in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED)


# Valid state transitions mapping
VALID_TRANSITIONS: dict[JobStatus, set[JobStatus]] = {
    JobStatus.PENDING: {JobStatus.INGESTING, JobStatus.CANCELLED, JobStatus.FAILED},
    JobStatus.INGESTING: {
        JobStatus.TRANSCRIBING,
        JobStatus.CANCELLED,
        JobStatus.FAILED,
    },
    JobStatus.TRANSCRIBING: {
        JobStatus.ANALYZING,
        JobStatus.CANCELLED,
        JobStatus.FAILED,
    },
    JobStatus.ANALYZING: {JobStatus.RENDERING, JobStatus.CANCELLED, JobStatus.FAILED},
    JobStatus.RENDERING: {JobStatus.COMPLETED, JobStatus.CANCELLED, JobStatus.FAILED},
    JobStatus.COMPLETED: set(),
    JobStatus.FAILED: set(),
    JobStatus.CANCELLED: set(),
}


def _utc_now() -> datetime:
    return datetime.now(UTC)


class JobEntity(BaseModel):
    """Aggregate root representing an end-to-end video processing job."""

    id: str = Field(..., description="Unique job identifier")
    source_url: str | None = Field(
        default=None, description="Remote source URL if ingested via network"
    )
    local_source_path: str | None = Field(
        default=None, description="Local path to downloaded or uploaded source file"
    )
    status: JobStatus = Field(
        default=JobStatus.PENDING, description="Current execution state"
    )
    stage_progress: float = Field(
        default=0.0,
        ge=0.0,
        le=1.0,
        description="Normalized progress of active stage (0.0 to 1.0)",
    )
    error_message: str | None = Field(
        default=None, description="Diagnostic error details if failed"
    )
    clips: list[str] = Field(default_factory=list, description="IDs of generated clips")
    created_at: datetime = Field(
        default_factory=_utc_now, description="Job submission timestamp"
    )
    updated_at: datetime = Field(
        default_factory=_utc_now, description="Last status update timestamp"
    )

    def transition_to(
        self, new_status: JobStatus, progress: float | None = None
    ) -> None:
        """Transitions the job to a new state validating the state machine rules."""
        if self.status.is_terminal:
            raise ValueError(
                f"Cannot transition from terminal state {self.status} to {new_status}"
            )

        # Allow transitioning directly to FAILED or CANCELLED from any non-terminal state
        allowed = VALID_TRANSITIONS.get(self.status, set())
        if new_status not in allowed:
            raise ValueError(f"Invalid state transition: {self.status} -> {new_status}")

        self.status = new_status
        if progress is not None:
            self.stage_progress = max(0.0, min(1.0, progress))
        self.updated_at = _utc_now()

    def mark_failed(self, error: str) -> None:
        """Transitions the job to FAILED and records the error description."""
        self.transition_to(JobStatus.FAILED)
        self.error_message = error
        self.updated_at = _utc_now()
