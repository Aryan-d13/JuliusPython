from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
import asyncio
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
from julius.workers.worker import JobWorker
from julius.infrastructure.audio.extractor import LoudnessMetrics
from julius.workers.worker_pool import WorkerPool


@pytest.fixture
def mock_queue():
    q = AsyncMock()
    q.consumer_name = "test-consumer"
    q.acquire_lease = AsyncMock(return_value=True)
    q.release_lease = AsyncMock(return_value=True)
    q.renew_lease = AsyncMock(return_value=True)
    q.ack_stage_job = AsyncMock(return_value=True)
    q.enqueue_stage_job = AsyncMock(return_value=True)
    q.ensure_stage_group_exists = AsyncMock(return_value=None)
    return q


@pytest.fixture
def mock_repo():
    repo = AsyncMock()
    jobs = {}

    async def _get_by_id(job_id):
        return jobs.get(job_id)

    async def _update(job):
        jobs[job.id] = job
        return job

    async def _create(job):
        jobs[job.id] = job
        return job

    repo.get_by_id.side_effect = _get_by_id
    repo.update.side_effect = _update
    repo.create.side_effect = _create
    repo._jobs = jobs
    return repo


@pytest.fixture
def sample_transcript():
    words = [
        WordTiming(word="Hello", start=0.0, end=0.5, probability=0.9),
        WordTiming(word="world", start=0.6, end=1.0, probability=0.9),
    ]
    segments = [
        TranscriptSegment(id=0, seek=0, start=0.0, end=1.0, text="Hello world", words=words)
    ]
    return TranscriptEntity(
        text="Hello world",
        language="en",
        duration=1.0,
        words=words,
        segments=segments,
    )


@pytest.fixture
def sample_candidate():
    return ClipCandidate(
        id="clip-test-1",
        job_id="job-1",
        start_time=0.0,
        end_time=1.0,
        title="Amazing Clip",
        hook="Amazing intro",
        virality_score=95,
        rationale="High hook score and retention",
        pov_en="Watch this!",
        pov_hi="Yeh dekho!",
    )


@pytest.mark.asyncio
async def test_job_worker_process_stage_job_interface():
    repo = AsyncMock()
    queue = AsyncMock()
    worker = JobWorker(worker_id="test-w1", queue=queue, repository=repo)
    assert hasattr(worker, "process_stage_job")


@pytest.mark.asyncio
async def test_worker_pool_stage_concurrency_defaults():
    queue = AsyncMock()
    repo = AsyncMock()
    pool = WorkerPool(
        queue=queue,
        repository=repo,
        download_concurrency=3,
        transcribe_concurrency=1,
        analyze_concurrency=5,
        render_concurrency=2,
    )
    assert pool.download_concurrency == 3
    assert pool.transcribe_concurrency == 1
    assert pool.analyze_concurrency == 5
    assert pool.render_concurrency == 2


@pytest.mark.asyncio
async def test_stage_download_worker_success(mock_queue, mock_repo, tmp_path):
    job = JobEntity(id="job-dl-1", source_url="https://youtube.com/watch?v=123")
    await mock_repo.create(job)

    mock_queue.dequeue_stage_message.return_value = ("msg-dl-1", "job-dl-1", 0)

    source_file = tmp_path / "source.mp4"
    source_file.write_bytes(b"dummy video data")

    ingest_uc = AsyncMock()
    ingest_uc.execute.return_value = IngestionResult(
        job_id="job-dl-1",
        source_path=source_file,
        sha256="sha256_dummy",
        audio_wav_path=source_file,
        loudness=LoudnessMetrics(integrated_loudness=-16.0, true_peak=-1.5, loudness_range=7.0),
        probe=MediaProbeResult(
            duration=60.0,
            width=1920,
            height=1080,
            fps=30.0,
            video_codec="h264",
            audio_codec="aac",
            bitrate_kbps=4000,
            has_audio=True,
            channels=2,
            sample_rate=44100,
            container_format="mp4",
        ),
    )

    worker = JobWorker(
        worker_id="w-dl",
        queue=mock_queue,
        repository=mock_repo,
        ingest_use_case=ingest_uc,
        settings=Settings(temp_dir=tmp_path),
    )

    handled = await worker.process_stage_job("download")
    assert handled is True

    # Check job transitioned to TRANSCRIBING and local_source_path recorded
    updated = await mock_repo.get_by_id("job-dl-1")
    assert updated.status == JobStatus.TRANSCRIBING
    assert updated.local_source_path == str(source_file)

    # Check enqueued to transcribe and acked download
    mock_queue.enqueue_stage_job.assert_awaited_once_with("transcribe", "job-dl-1")
    mock_queue.ack_stage_job.assert_awaited_once_with("download", "msg-dl-1")


@pytest.mark.asyncio
async def test_stage_transcribe_worker_success(mock_queue, mock_repo, tmp_path, sample_transcript):
    source_file = tmp_path / "source.mp4"
    source_file.write_bytes(b"dummy video data")

    job = JobEntity(
        id="job-tr-1",
        status=JobStatus.TRANSCRIBING,
        local_source_path=str(source_file),
    )
    await mock_repo.create(job)

    mock_queue.dequeue_stage_message.return_value = ("msg-tr-1", "job-tr-1", 0)

    transcribe_uc = AsyncMock()
    transcribe_uc.execute.return_value = TranscriptionResult(
        job_id="job-tr-1",
        transcript=sample_transcript,
        engine="faster-whisper",
        model_name="small",
        execution_time_seconds=1.5,
        cached=False,
        device_used="cpu",
        detected_language="en",
    )

    worker = JobWorker(
        worker_id="w-tr",
        queue=mock_queue,
        repository=mock_repo,
        transcribe_use_case=transcribe_uc,
        settings=Settings(temp_dir=tmp_path),
    )

    handled = await worker.process_stage_job("transcribe")
    assert handled is True

    updated = await mock_repo.get_by_id("job-tr-1")
    assert updated.status == JobStatus.ANALYZING
    assert updated.transcript_path is not None
    assert Path(updated.transcript_path).exists()

    mock_queue.enqueue_stage_job.assert_awaited_once_with("analyze", "job-tr-1")
    mock_queue.ack_stage_job.assert_awaited_once_with("transcribe", "msg-tr-1")


@pytest.mark.asyncio
async def test_stage_analyze_worker_success(mock_queue, mock_repo, tmp_path, sample_transcript, sample_candidate):
    transcript_file = tmp_path / "transcript.json"
    transcript_file.write_text(sample_transcript.model_dump_json(), encoding="utf-8")

    job = JobEntity(
        id="job-an-1",
        status=JobStatus.ANALYZING,
        transcript_path=str(transcript_file),
    )
    await mock_repo.create(job)

    mock_queue.dequeue_stage_message.return_value = ("msg-an-1", "job-an-1", 0)

    analyze_uc = AsyncMock()
    analyze_uc.execute.return_value = AnalysisResult(
        job_id="job-an-1",
        candidates=[sample_candidate],
        total_candidates=1,
        provider_used="gemini",
        model_used="gemini-2.5-flash",
        execution_time_seconds=2.0,
    )

    worker = JobWorker(
        worker_id="w-an",
        queue=mock_queue,
        repository=mock_repo,
        analyze_use_case=analyze_uc,
        settings=Settings(temp_dir=tmp_path),
    )

    handled = await worker.process_stage_job("analyze")
    assert handled is True

    updated = await mock_repo.get_by_id("job-an-1")
    assert updated.status == JobStatus.RENDERING
    assert len(updated.clip_candidates) == 1

    mock_queue.enqueue_stage_job.assert_awaited_once_with("render", "job-an-1")
    mock_queue.ack_stage_job.assert_awaited_once_with("analyze", "msg-an-1")


@pytest.mark.asyncio
async def test_stage_analyze_worker_no_clips_completes(mock_queue, mock_repo, tmp_path, sample_transcript):
    transcript_file = tmp_path / "transcript.json"
    transcript_file.write_text(sample_transcript.model_dump_json(), encoding="utf-8")

    job = JobEntity(
        id="job-an-noclips",
        status=JobStatus.ANALYZING,
        transcript_path=str(transcript_file),
    )
    await mock_repo.create(job)

    mock_queue.dequeue_stage_message.return_value = ("msg-an-2", "job-an-noclips", 0)

    analyze_uc = AsyncMock()
    analyze_uc.execute.return_value = AnalysisResult(
        job_id="job-an-noclips",
        candidates=[],
        total_candidates=0,
        provider_used="gemini",
        model_used="gemini-2.5-flash",
        execution_time_seconds=1.0,
    )

    worker = JobWorker(
        worker_id="w-an",
        queue=mock_queue,
        repository=mock_repo,
        analyze_use_case=analyze_uc,
        settings=Settings(temp_dir=tmp_path),
    )

    handled = await worker.process_stage_job("analyze")
    assert handled is True

    updated = await mock_repo.get_by_id("job-an-noclips")
    assert updated.status == JobStatus.COMPLETED
    assert len(updated.clip_candidates) == 0

    mock_queue.enqueue_stage_job.assert_not_called()
    mock_queue.ack_stage_job.assert_awaited_once_with("analyze", "msg-an-2")


@pytest.mark.asyncio
async def test_stage_render_worker_success(mock_queue, mock_repo, tmp_path, sample_transcript, sample_candidate):
    source_file = tmp_path / "source.mp4"
    source_file.write_bytes(b"dummy video data")

    transcript_file = tmp_path / "transcript.json"
    transcript_file.write_text(sample_transcript.model_dump_json(), encoding="utf-8")

    job = JobEntity(
        id="job-rn-1",
        status=JobStatus.RENDERING,
        local_source_path=str(source_file),
        transcript_path=str(transcript_file),
        clip_candidates=[sample_candidate.model_dump(mode="json")],
    )
    await mock_repo.create(job)

    mock_queue.dequeue_stage_message.return_value = ("msg-rn-1", "job-rn-1", 0)

    render_uc = AsyncMock()
    render_uc.execute.return_value = RenderResult(
        clip_id="clip-test-1",
        video_path=tmp_path / "clip-test-1.mp4",
        thumbnail_path=tmp_path / "thumb.webp",
        duration=1.0,
        width=1080,
        height=1920,
        render_time_seconds=0.5,
        encoder_used="h264_nvenc",
    )

    worker = JobWorker(
        worker_id="w-rn",
        queue=mock_queue,
        repository=mock_repo,
        render_use_case=render_uc,
        settings=Settings(temp_dir=tmp_path),
    )

    handled = await worker.process_stage_job("render")
    assert handled is True

    updated = await mock_repo.get_by_id("job-rn-1")
    assert updated.status == JobStatus.COMPLETED
    assert len(updated.rendered_clips) == 1
    assert updated.clips == ["clip-test-1"]

    mock_queue.ack_stage_job.assert_awaited_once_with("render", "msg-rn-1")


@pytest.mark.asyncio
async def test_stage_render_worker_progressive_delivery(mock_queue, mock_repo, tmp_path, sample_transcript, sample_candidate):
    source_file = tmp_path / "source.mp4"
    source_file.write_bytes(b"dummy video data")

    transcript_file = tmp_path / "transcript.json"
    transcript_file.write_text(sample_transcript.model_dump_json(), encoding="utf-8")

    candidate_2 = sample_candidate.model_copy(update={"clip_id": "clip-test-2", "hook": "Second viral hook"})

    job = JobEntity(
        id="job-rn-prog",
        status=JobStatus.RENDERING,
        local_source_path=str(source_file),
        transcript_path=str(transcript_file),
        clip_candidates=[
            sample_candidate.model_dump(mode="json"),
            candidate_2.model_dump(mode="json"),
        ],
    )
    await mock_repo.create(job)

    mock_queue.dequeue_stage_message.return_value = ("msg-prog-1", "job-rn-prog", 0)

    render_uc = AsyncMock()
    render_uc.execute.side_effect = [
        RenderResult(
            clip_id="clip-test-1",
            video_path=tmp_path / "clip-test-1.mp4",
            thumbnail_path=tmp_path / "thumb-1.webp",
            duration=1.0,
            width=1080,
            height=1920,
            render_time_seconds=0.5,
            encoder_used="h264_nvenc",
        ),
        RenderResult(
            clip_id="clip-test-2",
            video_path=tmp_path / "clip-test-2.mp4",
            thumbnail_path=tmp_path / "thumb-2.webp",
            duration=1.2,
            width=1080,
            height=1920,
            render_time_seconds=0.6,
            encoder_used="h264_nvenc",
        ),
    ]

    mock_event_service = AsyncMock()

    worker = JobWorker(
        worker_id="w-rn-prog",
        queue=mock_queue,
        repository=mock_repo,
        render_use_case=render_uc,
        event_service=mock_event_service,
        settings=Settings(temp_dir=tmp_path),
    )

    handled = await worker.process_stage_job("render")
    assert handled is True

    # Verify event service received progressive CLIP_RENDERED events
    clip_rendered_events = [
        call for call in mock_event_service.publish_event.call_args_list
        if call.kwargs.get("event_type") == "CLIP_RENDERED"
    ]
    assert len(clip_rendered_events) == 2
    assert clip_rendered_events[0].kwargs["data"]["completed_clips"] == 1
    assert clip_rendered_events[0].kwargs["data"]["total_clips"] == 2
    assert clip_rendered_events[0].kwargs["data"]["clip"]["clip_id"] == "clip-test-1"

    assert clip_rendered_events[1].kwargs["data"]["completed_clips"] == 2
    assert clip_rendered_events[1].kwargs["data"]["total_clips"] == 2
    assert clip_rendered_events[1].kwargs["data"]["clip"]["clip_id"] == "clip-test-2"

    updated = await mock_repo.get_by_id("job-rn-prog")
    assert updated.status == JobStatus.COMPLETED
    assert len(updated.rendered_clips) == 2
    assert updated.clips == ["clip-test-1", "clip-test-2"]
    mock_queue.ack_stage_job.assert_awaited_once_with("render", "msg-prog-1")


@pytest.mark.asyncio
async def test_stage_worker_cancellation(mock_queue, mock_repo, tmp_path):
    job = JobEntity(
        id="job-cancel-staged",
        status=JobStatus.DOWNLOADING,
        source_url="https://youtube.com/watch?v=123",
    )
    job.request_cancellation()
    await mock_repo.create(job)

    mock_queue.dequeue_stage_message.return_value = ("msg-c-1", "job-cancel-staged", 0)

    worker = JobWorker(
        worker_id="w-cancel",
        queue=mock_queue,
        repository=mock_repo,
        settings=Settings(temp_dir=tmp_path),
    )

    handled = await worker.process_stage_job("download")
    assert handled is True

    updated = await mock_repo.get_by_id("job-cancel-staged")
    assert updated.status == JobStatus.CANCELLED
    mock_queue.ack_stage_job.assert_awaited_once_with("download", "msg-c-1")


@pytest.mark.asyncio
async def test_stage_worker_failure(mock_queue, mock_repo, tmp_path):
    job = JobEntity(
        id="job-fail-staged",
        source_url="https://youtube.com/watch?v=123",
        max_retries=0,
    )
    await mock_repo.create(job)

    mock_queue.dequeue_stage_message.return_value = ("msg-f-1", "job-fail-staged", 0)

    ingest_uc = AsyncMock()
    ingest_uc.execute.side_effect = RuntimeError("Disk full error")

    worker = JobWorker(
        worker_id="w-fail",
        queue=mock_queue,
        repository=mock_repo,
        ingest_use_case=ingest_uc,
        settings=Settings(temp_dir=tmp_path),
    )

    handled = await worker.process_stage_job("download")
    assert handled is True

    updated = await mock_repo.get_by_id("job-fail-staged")
    assert updated.status == JobStatus.FAILED
    assert "Disk full error" in updated.error_message
    mock_queue.ack_stage_job.assert_awaited_once_with("download", "msg-f-1")


@pytest.mark.asyncio
async def test_stage_worker_retry_on_transient_failure(mock_queue, mock_repo, tmp_path, monkeypatch):
    # Patch asyncio.sleep so unit test runs instantly
    monkeypatch.setattr("asyncio.sleep", AsyncMock())

    job = JobEntity(
        id="job-retry-staged",
        source_url="https://youtube.com/watch?v=123",
        max_retries=3,
        retry_count=0,
    )
    await mock_repo.create(job)

    mock_queue.dequeue_stage_message.return_value = ("msg-r-1", "job-retry-staged", 0)

    ingest_uc = AsyncMock()
    ingest_uc.execute.side_effect = ConnectionResetError("Connection lost to host")

    worker = JobWorker(
        worker_id="w-retry",
        queue=mock_queue,
        repository=mock_repo,
        ingest_use_case=ingest_uc,
        settings=Settings(temp_dir=tmp_path),
    )

    handled = await worker.process_stage_job("download")
    assert handled is True

    updated = await mock_repo.get_by_id("job-retry-staged")
    assert updated.status != JobStatus.FAILED
    assert updated.retry_count == 1
    assert "Retrying download" in updated.current_stage

    mock_queue.enqueue_stage_job.assert_awaited_once_with(
        stage="download",
        job_id="job-retry-staged",
        priority=0,
        retry_count=1,
    )
    mock_queue.ack_stage_job.assert_awaited_once_with("download", "msg-r-1")


@pytest.mark.asyncio
async def test_worker_pool_staged_lifecycle(mock_queue, mock_repo, tmp_path):
    mock_queue.dequeue_stage_message.return_value = None

    pool = WorkerPool(
        queue=mock_queue,
        repository=mock_repo,
        download_concurrency=2,
        transcribe_concurrency=1,
        analyze_concurrency=3,
        render_concurrency=1,
        settings=Settings(temp_dir=tmp_path),
    )

    await pool.start()
    # 2 + 1 + 3 + 1 = 7 worker tasks
    assert len(pool._worker_tasks) == 7
    assert not pool.stop_event.is_set()

    await asyncio.sleep(0.05)
    await pool.stop(timeout_seconds=2.0)
    assert pool.stop_event.is_set()
    assert len(pool._worker_tasks) == 0
