"""Unit tests for JobWorker pipeline execution, state transitions, cancellation, and WorkerPool."""

import asyncio
from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from julius.application.use_cases.analyze_transcript import AnalysisResult
from julius.application.use_cases.ingest_and_prepare_audio import IngestionResult
from julius.application.use_cases.render_clip import RenderResult
from julius.application.use_cases.transcribe_audio import TranscriptionResult
from julius.config.settings import Settings
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.job import JobEntity, JobStatus
from julius.domain.models.media import MediaProbeResult
from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment, WordTiming
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository
from julius.workers.worker import JobWorker
from julius.workers.worker_pool import WorkerPool


@pytest.fixture
async def repo():
    r = SqliteJobRepository(db_url="sqlite+aiosqlite:///:memory:")
    await r.init_db()
    yield r
    await r.close()


@pytest.fixture
def mock_queue():
    q = AsyncMock()
    q.consumer_name = "test-worker-1"
    q.acquire_lease.return_value = True
    q.release_lease.return_value = True
    q.ack_job.return_value = True
    q.nack_job.return_value = True
    return q


@pytest.fixture
def mock_use_cases(tmp_path: Path):
    ingest = AsyncMock()
    transcribe = AsyncMock()
    analyze = AsyncMock()
    render = AsyncMock()

    # Ingestion mock
    dummy_source = tmp_path / "source.mp4"
    dummy_source.write_bytes(b"dummy video")
    dummy_audio = tmp_path / "audio.wav"
    dummy_audio.write_bytes(b"dummy audio")

    probe = MediaProbeResult(
        duration=30.0,
        width=1920,
        height=1080,
        fps=30.0,
        video_codec="h264",
        audio_codec="aac",
        audio_sample_rate=44100,
        audio_channels=2,
    )
    from julius.infrastructure.audio.extractor import LoudnessMetrics

    loudness = LoudnessMetrics(
        integrated_loudness=-16.0,
        true_peak=-1.5,
        loudness_range=5.0,
    )
    ingest.execute.return_value = IngestionResult(
        job_id="job-wk-test",
        source_path=dummy_source,
        sha256="dummy-sha256",
        probe=probe,
        audio_wav_path=dummy_audio,
        loudness=loudness,
    )

    # Transcription mock
    words = [WordTiming(word="Test", start=0.0, end=0.5, probability=0.99)]
    segments = [TranscriptSegment(id=0, start=0.0, end=0.5, text="Test", words=words)]
    transcript = TranscriptEntity(text="Test", segments=segments, language="en", duration=30.0)
    transcribe.execute.return_value = TranscriptionResult(
        job_id="job-wk-test",
        transcript=transcript,
        cached=False,
        execution_time_seconds=1.2,
        device_used="cuda",
        detected_language="en",
    )

    # Analysis mock
    candidate = ClipCandidate(
        id="cand-001",
        job_id="job-wk-test",
        start_time=0.0,
        end_time=15.0,
        title="Epic Clip",
        hook="Check this out",
        summary="A test clip",
        rationale="High energy hook",
        virality_score=88,
        language="en",
    )
    analyze.execute.return_value = AnalysisResult(
        job_id="job-wk-test",
        candidates=[candidate],
        total_candidates=1,
        provider_used="gemini",
        model_used="gemini-2.0-flash",
        execution_time_seconds=0.8,
    )

    # Render mock
    render.execute.return_value = RenderResult(
        clip_id="clip-test-001",
        video_path=tmp_path / "clip.mp4",
        thumbnail_path=tmp_path / "thumb.webp",
        duration=15.0,
        width=1080,
        height=1920,
        render_time_seconds=2.5,
        encoder_used="h264_nvenc",
    )

    return ingest, transcribe, analyze, render


@pytest.mark.asyncio
async def test_worker_process_one_job_success(repo, mock_queue, mock_use_cases, tmp_path):
    ingest, transcribe, analyze, render = mock_use_cases
    job = JobEntity(id="job-wk-01", user_id="user-worker-test", source_url="https://youtube.com/watch?v=123")
    await repo.create(job)

    # Setup queue to return this job
    mock_queue.dequeue_message.return_value = ("msg-01", "job-wk-01", 0)

    settings = Settings(temp_dir=tmp_path)
    worker = JobWorker(
        worker_id="worker-test-1",
        queue=mock_queue,
        repository=repo,
        ingest_use_case=ingest,
        transcribe_use_case=transcribe,
        analyze_use_case=analyze,
        render_use_case=render,
        settings=settings,
    )

    handled = await worker.process_one_job()
    assert handled is True

    # Verify repository updated to COMPLETED
    reloaded = await repo.get_by_id("job-wk-01")
    assert reloaded is not None
    assert reloaded.status == JobStatus.COMPLETED
    assert reloaded.stage_progress == 1.0
    assert len(reloaded.clip_candidates) == 1
    assert len(reloaded.rendered_clips) == 1
    assert reloaded.clips == ["clip-test-001"]

    # Verify queue ACK called and lease released
    mock_queue.ack_job.assert_called_once_with("msg-01")
    mock_queue.release_lease.assert_called_once_with("job:job-wk-01")


@pytest.mark.asyncio
async def test_worker_handles_cancellation_during_pipeline(
    repo, mock_queue, mock_use_cases, tmp_path
):
    ingest, transcribe, analyze, render = mock_use_cases
    job = JobEntity(id="job-wk-cancel", user_id="user-worker-test", source_url="https://youtube.com/watch?v=123")
    await repo.create(job)

    mock_queue.dequeue_message.return_value = ("msg-02", "job-wk-cancel", 0)

    # Set up cancellation right after ingestion
    async def ingest_and_cancel(*args, **kwargs):
        # Operator cancels job while downloading/ingesting
        j = await repo.get_by_id("job-wk-cancel")
        j.request_cancellation()
        await repo.update(j)
        return ingest.execute.return_value

    ingest.execute.side_effect = ingest_and_cancel

    settings = Settings(temp_dir=tmp_path)
    worker = JobWorker(
        worker_id="worker-test-1",
        queue=mock_queue,
        repository=repo,
        ingest_use_case=ingest,
        transcribe_use_case=transcribe,
        analyze_use_case=analyze,
        render_use_case=render,
        settings=settings,
    )

    handled = await worker.process_one_job()
    assert handled is True

    # Verify job ended in CANCELLED state
    reloaded = await repo.get_by_id("job-wk-cancel")
    assert reloaded is not None
    assert reloaded.status == JobStatus.CANCELLED
    mock_queue.ack_job.assert_called_once_with("msg-02")


@pytest.mark.asyncio
async def test_worker_handles_pipeline_failure_and_nacks(
    repo, mock_queue, mock_use_cases, tmp_path
):
    ingest, transcribe, analyze, render = mock_use_cases
    job = JobEntity(id="job-wk-fail", user_id="user-worker-test", source_url="https://youtube.com/watch?v=123", max_retries=3)
    await repo.create(job)

    mock_queue.dequeue_message.return_value = ("msg-03", "job-wk-fail", 1)

    # Ingestion fails
    ingest.execute.side_effect = RuntimeError("Network timeout during download")

    settings = Settings(temp_dir=tmp_path)
    worker = JobWorker(
        worker_id="worker-test-1",
        queue=mock_queue,
        repository=repo,
        ingest_use_case=ingest,
        transcribe_use_case=transcribe,
        analyze_use_case=analyze,
        render_use_case=render,
        settings=settings,
    )

    handled = await worker.process_one_job()
    assert handled is True

    # Verify job marked FAILED with structured error details
    reloaded = await repo.get_by_id("job-wk-fail")
    assert reloaded is not None
    assert reloaded.status == JobStatus.FAILED
    assert "Network timeout during download" in reloaded.error_message
    assert reloaded.error_details["error_type"] == "RuntimeError"

    # Verify nack_job called with retry_count=1 and max_retries=3
    mock_queue.nack_job.assert_called_once_with(
        message_id="msg-03",
        job_id="job-wk-fail",
        error="Network timeout during download",
        retry_count=1,
        max_retries=3,
    )


@pytest.mark.asyncio
async def test_worker_skips_when_lease_cannot_be_acquired(repo, mock_queue, tmp_path):
    job = JobEntity(id="job-wk-no-lease", user_id="user-worker-test", source_url="https://youtube.com/watch?v=123")
    await repo.create(job)

    mock_queue.dequeue_message.return_value = ("msg-04", "job-wk-no-lease", 0)
    mock_queue.acquire_lease.return_value = False  # Held by another worker!

    settings = Settings(temp_dir=tmp_path)
    worker = JobWorker(
        worker_id="worker-test-1",
        queue=mock_queue,
        repository=repo,
        settings=settings,
    )

    handled = await worker.process_one_job()
    assert handled is False  # Skipped!

    # Status must still be QUEUED
    reloaded = await repo.get_by_id("job-wk-no-lease")
    assert reloaded.status == JobStatus.QUEUED


@pytest.mark.asyncio
async def test_worker_pool_start_and_graceful_stop(repo, mock_queue, mock_use_cases, tmp_path):
    ingest, transcribe, analyze, render = mock_use_cases
    mock_queue.dequeue_message.return_value = None  # Queue empty

    settings = Settings(temp_dir=tmp_path)
    pool = WorkerPool(
        queue=mock_queue,
        repository=repo,
        concurrency=2,
        gpu_concurrency=1,
        ingest_use_case=ingest,
        transcribe_use_case=transcribe,
        analyze_use_case=analyze,
        render_use_case=render,
        settings=settings,
    )

    await pool.start()
    assert len(pool._worker_tasks) == 2
    assert not pool.stop_event.is_set()

    # Let it run briefly
    await asyncio.sleep(0.1)

    # Graceful stop
    await pool.stop(timeout_seconds=2.0)
    assert pool.stop_event.is_set()
    assert len(pool._worker_tasks) == 0
