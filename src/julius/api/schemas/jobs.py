"""Job management request and response DTO schemas."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from julius.domain.models.job import JobEntity


class JobSubmitUrlRequest(BaseModel):
    """Payload to submit a video processing job via remote URL."""

    source_url: str = Field(..., description="Publicly accessible video URL or YouTube URL")
    priority: int = Field(default=0, ge=-10, le=10, description="Task scheduling priority")
    custom_job_id: str | None = Field(default=None, description="Optional custom job identifier")
    video_language: str = Field(
        default="auto", description="Spoken language code for transcription (e.g. en, hi, auto)"
    )
    target_clip_count: int = Field(
        default=5, ge=1, le=10, description="Target number of clips to generate"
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


class JobResponse(BaseModel):
    """Detailed job status and progress response."""

    id: str = Field(..., description="Unique job identifier")
    user_id: str | None = Field(default=None, description="Owner user ID")
    status: str = Field(..., description="Current lifecycle status")
    current_stage: str | None = Field(
        default=None, description="Current execution stage description"
    )
    stage_progress: float = Field(
        default=0.0, description="Current stage progress fraction (0.0 to 1.0)"
    )
    source_url: str | None = Field(
        default=None, description="Remote source URL if ingested via network"
    )
    local_source_path: str | None = Field(
        default=None, description="Path or indicator of ingested local media"
    )
    video_language: str = Field(default="auto", description="Spoken language code for transcription")
    target_clip_count: int = Field(default=5, description="Target number of clips to generate")
    min_clip_duration: float = Field(default=30.0, description="Minimum clip duration in seconds")
    max_clip_duration: float = Field(default=60.0, description="Maximum clip duration in seconds")
    copy_language: str = Field(default="en", description="Language for generated video hook copy overlay")
    retry_count: int = Field(default=0, description="Retry attempt counter")
    max_retries: int = Field(default=3, description="Maximum permitted retries")
    cancellation_requested: bool = Field(
        default=False, description="Whether cancellation has been requested"
    )
    error_message: str | None = Field(
        default=None, description="Diagnostic error message if failed"
    )
    error_details: dict[str, Any] | None = Field(
        default=None, description="Structured failure diagnostics"
    )
    media_metadata: dict[str, Any] | None = Field(
        default=None, description="Technical media metadata including duration, resolution, title"
    )
    clips_count: int = Field(default=0, description="Number of generated clips")
    created_at: datetime = Field(..., description="Job submission timestamp")
    updated_at: datetime = Field(..., description="Last status update timestamp")
    completed_at: datetime | None = Field(default=None, description="Terminal state timestamp")

    @classmethod
    def from_entity(cls, job: JobEntity) -> "JobResponse":
        return cls(
            id=job.id,
            user_id=job.user_id,
            status=job.status.value,
            current_stage=job.current_stage,
            stage_progress=job.stage_progress,
            source_url=job.source_url,
            local_source_path=job.local_source_path,
            video_language=job.video_language,
            target_clip_count=job.target_clip_count,
            min_clip_duration=job.min_clip_duration,
            max_clip_duration=job.max_clip_duration,
            copy_language=job.copy_language,
            retry_count=job.retry_count,
            max_retries=job.max_retries,
            cancellation_requested=job.cancellation_requested,
            error_message=job.error_message,
            error_details=job.error_details,
            media_metadata=job.media_metadata,
            clips_count=len(job.clips),
            created_at=job.created_at,
            updated_at=job.updated_at,
            completed_at=job.completed_at,
        )


class LibraryClipResponse(BaseModel):
    """Rendered clip item with parent job context for library browse/management."""

    clip_id: str
    job_id: str
    job_title: str
    job_created_at: str
    job_url: str | None = None
    video_language: str = "en"
    copy_language: str = "en"
    duration: float = 30.0
    aspect_ratio: str = "9:16"
    thumbnail_url: str
    video_url: str
    hook: str | None = None
    pov_en: str | None = None
    pov_hi: str | None = None
    virality_score: int | None = None
    summary: str | None = None


class JobListResponse(BaseModel):
    """Paginated list of job entities."""

    items: list[JobResponse] = Field(default_factory=list, description="Page items")
    total: int = Field(..., description="Total matching jobs count")
    limit: int = Field(..., description="Page limit applied")
    offset: int = Field(..., description="Page offset applied")


class JobResultsResponse(BaseModel):
    """Detailed output artifacts, clip proposals, and rendered outputs."""

    job_id: str = Field(..., description="Job identifier")
    status: str = Field(..., description="Job status")
    candidates: list[dict[str, Any]] = Field(
        default_factory=list, description="AI-selected clip candidates"
    )
    rendered_clips: list[dict[str, Any]] = Field(
        default_factory=list, description="Rendered video files and thumbnails"
    )
    clips: list[str] = Field(default_factory=list, description="List of clip IDs")


class JobEventMessage(BaseModel):
    """Real-time SSE event payload streamed to client."""

    job_id: str = Field(..., description="Job identifier")
    event_type: str = Field(
        ...,
        description="Event kind (STATUS_CHANGE, PROGRESS, COMPLETED, FAILED, CANCELLED, HEARTBEAT)",
    )
    status: str = Field(..., description="Job lifecycle status")
    current_stage: str | None = Field(default=None, description="Active pipeline stage")
    stage_progress: float = Field(default=0.0, description="Normalized progress fraction")
    timestamp: str = Field(..., description="ISO 8601 UTC timestamp")
    data: dict[str, Any] | None = Field(default=None, description="Optional stage payload")
