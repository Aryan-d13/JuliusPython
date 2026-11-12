"""Unit tests for JobEntity state machine transitions, cancellation, and retry policies."""

import pytest

from julius.domain.models.job import JobEntity, JobStatus


def test_job_default_initial_state():
    job = JobEntity(id="job-sm-01", user_id="user-sm")
    assert job.status in (JobStatus.QUEUED, JobStatus.PENDING)
    assert job.current_stage == "Waiting for available worker..."
    assert job.stage_progress == 0.0
    assert job.retry_count == 0
    assert not job.cancellation_requested
    assert job.completed_at is None


def test_valid_forward_lifecycle_transitions():
    job = JobEntity(id="job-sm-02", user_id="user-sm")

    # QUEUED -> DOWNLOADING
    job.transition_to(JobStatus.DOWNLOADING, progress=0.1, stage="Downloading source media")
    assert job.status == JobStatus.DOWNLOADING
    assert job.stage_progress == 0.1
    assert job.current_stage == "Downloading source media"
    assert job.completed_at is None

    # DOWNLOADING -> PREPARING_AUDIO
    job.transition_to(
        JobStatus.PREPARING_AUDIO, progress=0.25, stage="Extracting and normalizing audio"
    )
    assert job.status == JobStatus.PREPARING_AUDIO
    assert job.stage_progress == 0.25

    # PREPARING_AUDIO -> TRANSCRIBING
    job.transition_to(JobStatus.TRANSCRIBING, progress=0.45, stage="Transcribing speech")
    assert job.status == JobStatus.TRANSCRIBING

    # TRANSCRIBING -> ANALYZING
    job.transition_to(JobStatus.ANALYZING, progress=0.7, stage="Identifying viral moments")
    assert job.status == JobStatus.ANALYZING

    # ANALYZING -> RENDERING
    job.transition_to(JobStatus.RENDERING, progress=0.85, stage="Composing vertical video")
    assert job.status == JobStatus.RENDERING

    # RENDERING -> COMPLETED
    job.transition_to(JobStatus.COMPLETED, progress=1.0, stage="Done")
    assert job.status == JobStatus.COMPLETED
    assert job.stage_progress == 1.0
    assert job.completed_at is not None
    assert job.status.is_terminal


def test_invalid_state_transitions_raise_value_error():
    job = JobEntity(id="job-sm-03", user_id="user-sm")

    # Cannot jump directly from QUEUED to RENDERING or COMPLETED
    with pytest.raises(
        ValueError, match=r"Invalid state transition: JobStatus\.(QUEUED|PENDING) -> JobStatus\.RENDERING"
    ):
        job.transition_to(JobStatus.RENDERING)

    with pytest.raises(
        ValueError, match=r"Invalid state transition: JobStatus\.(QUEUED|PENDING) -> JobStatus\.COMPLETED"
    ):
        job.transition_to(JobStatus.COMPLETED)

    # Move to DOWNLOADING
    job.transition_to(JobStatus.DOWNLOADING)

    # Cannot transition backward to QUEUED
    with pytest.raises(ValueError, match="Invalid state transition"):
        job.transition_to(JobStatus.QUEUED)


def test_terminal_state_rejects_further_transitions():
    job = JobEntity(id="job-sm-04", user_id="user-sm")
    job.transition_to(JobStatus.DOWNLOADING)
    job.transition_to(JobStatus.PREPARING_AUDIO)
    job.transition_to(JobStatus.TRANSCRIBING)
    job.transition_to(JobStatus.ANALYZING)
    job.transition_to(JobStatus.RENDERING)
    job.transition_to(JobStatus.COMPLETED)

    assert job.status.is_terminal

    # Any further transition attempt should raise
    with pytest.raises(ValueError, match="Cannot transition from terminal state"):
        job.transition_to(JobStatus.DOWNLOADING)

    with pytest.raises(ValueError, match="Cannot transition from terminal state"):
        job.transition_to(JobStatus.FAILED)


def test_mark_failed_records_structured_diagnostics():
    job = JobEntity(id="job-sm-05", user_id="user-sm")
    job.transition_to(JobStatus.DOWNLOADING)

    error_diag = {
        "exception_type": "DownloadError",
        "http_code": 404,
        "detail": "Video unavailable",
    }
    job.mark_failed("Download failed: 404 Not Found", error_details=error_diag)

    assert job.status == JobStatus.FAILED
    assert job.error_message == "Download failed: 404 Not Found"
    assert job.error_details == error_diag
    assert job.completed_at is not None
    assert job.status.is_terminal


def test_request_cancellation_queued_job():
    job = JobEntity(id="job-sm-06", user_id="user-sm")
    assert job.status == JobStatus.QUEUED

    job.request_cancellation()
    assert job.cancellation_requested
    assert job.status == JobStatus.CANCELLED
    assert job.status.is_terminal


def test_request_cancellation_active_job():
    job = JobEntity(id="job-sm-07", user_id="user-sm")
    job.transition_to(JobStatus.DOWNLOADING)

    job.request_cancellation()
    assert job.cancellation_requested
    # Stays in DOWNLOADING until worker handles it
    assert job.status == JobStatus.DOWNLOADING

    # Worker cancels it
    job.transition_to(JobStatus.CANCELLED)
    assert job.status == JobStatus.CANCELLED
    assert job.status.is_terminal


def test_reset_for_retry_policy():
    job = JobEntity(id="job-sm-08", user_id="user-sm", max_retries=2)
    job.transition_to(JobStatus.DOWNLOADING)
    job.mark_failed("Temporary network timeout")

    assert job.retry_count == 0

    # First retry
    job.reset_for_retry()
    assert job.status == JobStatus.QUEUED
    assert job.retry_count == 1
    assert job.error_message is None
    assert job.error_details is None
    assert job.completed_at is None

    # Fail again and second retry
    job.transition_to(JobStatus.DOWNLOADING)
    job.mark_failed("Second timeout")
    job.reset_for_retry()
    assert job.retry_count == 2
    assert job.status == JobStatus.QUEUED

    # Fail third time: exceeds max_retries (2)
    job.transition_to(JobStatus.DOWNLOADING)
    job.mark_failed("Third timeout")
    with pytest.raises(ValueError, match="has reached maximum retries"):
        job.reset_for_retry()


def test_cannot_retry_active_job():
    job = JobEntity(id="job-sm-09", user_id="user-sm")
    job.transition_to(JobStatus.DOWNLOADING)

    with pytest.raises(ValueError, match="Cannot retry job in active"):
        job.reset_for_retry()


def test_progress_clamping():
    job = JobEntity(id="job-sm-10", user_id="user-sm")
    job.transition_to(JobStatus.DOWNLOADING, progress=1.5)
    assert job.stage_progress == 1.0

    job.transition_to(JobStatus.PREPARING_AUDIO, progress=-0.5)
    assert job.stage_progress == 0.0
