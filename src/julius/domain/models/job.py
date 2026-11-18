"""Job Domain Model.

Defines the video processing job entity and its deterministic state machine.
"""

from datetime import UTC, datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


class JobStatus(str, Enum):
    """Lifecycle statuses for a Julius video processing job."""

    PENDING = "PENDING"
    DOWNLOADING = "DOWNLOADING"
    PREPARING_AUDIO = "PREPARING_AUDIO"  # Retained for legacy compatibility
    TRANSCRIBING = "TRANSCRIBING"
    ANALYZING = "ANALYZING"
    RENDERING = "RENDERING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"

    # Backward compatibility aliases
    QUEUED = "PENDING"  # noqa: PIE796
    INGESTING = "DOWNLOADING"  # noqa: PIE796

    @classmethod
    def _missing_(cls, value: object) -> Any:
        if isinstance(value, str):
            val_upper = value.upper()
            if val_upper == "QUEUED":
                return cls.PENDING
            if val_upper == "INGESTING":
                return cls.DOWNLOADING
        return None

    @property
    def is_terminal(self) -> bool:
        """Determines if the state is terminal (no further transitions permitted)."""
        return self in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED)


# Valid forward state transitions mapping
VALID_TRANSITIONS: dict[JobStatus, set[JobStatus]] = {
    JobStatus.PENDING: {JobStatus.DOWNLOADING, JobStatus.CANCELLED, JobStatus.FAILED},
    JobStatus.DOWNLOADING: {
        JobStatus.PREPARING_AUDIO,
        JobStatus.TRANSCRIBING,  # Backwards compatibility if audio extraction is combined
        JobStatus.CANCELLED,
        JobStatus.FAILED,
    },
    JobStatus.PREPARING_AUDIO: {
        JobStatus.TRANSCRIBING,
        JobStatus.CANCELLED,
        JobStatus.FAILED,
    },
    JobStatus.TRANSCRIBING: {
        JobStatus.ANALYZING,
        JobStatus.CANCELLED,
        JobStatus.FAILED,
    },
    JobStatus.ANALYZING: {
        JobStatus.RENDERING,
        JobStatus.CANCELLED,
        JobStatus.FAILED,
    },
    JobStatus.RENDERING: {
        JobStatus.COMPLETED,
        JobStatus.CANCELLED,
        JobStatus.FAILED,
    },
    JobStatus.COMPLETED: set(),
    JobStatus.FAILED: set(),
    JobStatus.CANCELLED: set(),
}


def _utc_now() -> datetime:
    return datetime.now(UTC)


class JobEntity(BaseModel):
    """Aggregate root representing an end-to-end video processing job."""

    id: str = Field(..., description="Unique job identifier")
    user_id: str = Field(
        default="default-user", description="Owner user ID for strict multi-tenant isolation"
    )
    source_url: str | None = Field(
        default=None, description="Remote source URL if ingested via network"
    )
    local_source_path: str | None = Field(
        default=None, description="Local path to downloaded or uploaded source file"
    )
    video_language: str = Field(
        default="auto", description="Spoken language code for transcription (e.g. en, hi, auto)"
    )
    target_clip_count: int = Field(
        default=3, ge=1, le=10, description="Target number of clips to generate"
    )
    min_clip_duration: float = Field(
        default=30.0, ge=0.0, le=3600.0, description="Minimum clip duration in seconds"
    )
    max_clip_duration: float = Field(
        default=60.0, ge=0.0, le=3600.0, description="Maximum clip duration in seconds"
    )
    copy_language: str = Field(
        default="en", description="Language for generated video hook copy overlay ('en' or 'hi')"
    )
    status: JobStatus = Field(
        default=JobStatus.PENDING, description="Current execution state"
    )
    current_stage: str = Field(
        default="Waiting for available worker...",
        description="Human-readable sub-phase label within active stage",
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
    error_details: dict[str, Any] | None = Field(
        default=None, description="Structured diagnostics/stack traces for debugging"
    )
    retry_count: int = Field(
        default=0,
        ge=0,
        description="Number of retry attempts executed so far",
    )
    max_retries: int = Field(
        default=3,
        ge=0,
        description="Maximum retry attempts permitted before dead-lettering",
    )
    cancellation_requested: bool = Field(
        default=False,
        description="Indicates whether operator requested job cancellation",
    )
    media_metadata: dict[str, Any] | None = Field(
        default=None, description="Input media technical metadata"
    )
    transcript_path: str | None = Field(
        default=None, description="Filesystem path to generated transcript JSON"
    )
    clip_candidates: list[dict[str, Any]] = Field(
        default_factory=list, description="Extracted clip candidate proposals"
    )
    rendered_clips: list[dict[str, Any]] = Field(
        default_factory=list, description="Rendered output clip artifacts and metadata"
    )
    clips: list[str] = Field(default_factory=list, description="IDs of generated clips")
    created_at: datetime = Field(default_factory=_utc_now, description="Job submission timestamp")
    updated_at: datetime = Field(
        default_factory=_utc_now, description="Last status update timestamp"
    )
    completed_at: datetime | None = Field(
        default=None, description="Timestamp when job reached terminal state"
    )

    def transition_to(
        self,
        new_status: JobStatus,
        progress: float | None = None,
        stage: str | None = None,
    ) -> None:
        """Transitions the job to a new state validating the state machine rules."""
        if self.status.is_terminal:
            raise ValueError(f"Cannot transition from terminal state {self.status} to {new_status}")

        allowed = VALID_TRANSITIONS.get(self.status, set())
        if new_status not in allowed:
            raise ValueError(f"Invalid state transition: {self.status} -> {new_status}")

        self.status = new_status
        if progress is not None:
            self.stage_progress = max(0.0, min(1.0, progress))
        if stage is not None:
            self.current_stage = stage
        self.updated_at = _utc_now()
        if new_status in (JobStatus.COMPLETED, JobStatus.FAILED, JobStatus.CANCELLED):
            self.completed_at = _utc_now()

    def mark_failed(self, error: str, error_details: dict[str, Any] | None = None) -> None:
        """Transitions the job to FAILED and records diagnostic error details."""
        self.transition_to(JobStatus.FAILED)
        self.error_message = error
        self.error_details = error_details
        self.completed_at = _utc_now()

    def request_cancellation(self) -> None:
        """Requests cancellation of the job, immediately transitioning if still PENDING."""
        self.cancellation_requested = True
        if self.status in (JobStatus.PENDING, JobStatus.QUEUED):
            self.transition_to(JobStatus.CANCELLED)
        self.updated_at = _utc_now()

    def reset_for_retry(self) -> None:
        """Explicitly resets a failed or cancelled job back to PENDING for re-execution."""
        if not self.status.is_terminal and not self.cancellation_requested:
            raise ValueError(f"Cannot retry job in active non-terminal status: {self.status}")
        if self.retry_count >= self.max_retries:
            raise ValueError(
                f"Job {self.id} has reached maximum retries ({self.max_retries}); cannot retry"
            )

        self.retry_count += 1
        self.status = JobStatus.PENDING
        self.current_stage = "QUEUED_FOR_RETRY"
        self.stage_progress = 0.0
        self.error_message = None
        self.error_details = None
        self.cancellation_requested = False
        self.completed_at = None
        self.updated_at = _utc_now()
