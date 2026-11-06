"""Integration tests for WorkerPool, Redis Streams, Concurrency, and Stalled Job Recovery."""

import asyncio
import uuid
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
import redis.asyncio as aioredis

from julius.application.use_cases.analyze_transcript import AnalysisResult
from julius.application.use_cases.ingest_and_prepare_audio import IngestionResult
from julius.application.use_cases.render_clip import RenderResult
from julius.application.use_cases.transcribe_audio import TranscriptionResult
from julius.config.settings import Settings
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.job import JobEntity, JobStatus
from julius.domain.models.media import MediaProbeResult
from julius.domain.models.transcript import TranscriptEntity, TranscriptSegment, WordTiming
from julius.infrastructure.audio.extractor import LoudnessMetrics
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository
from julius.workers.worker_pool import WorkerPool


@pytest.fixture
def mock_pipeline_use_cases(tmp_path: Path):
    ingest = AsyncMock()
    transcribe = AsyncMock()
    analyze = AsyncMock()
    render = AsyncMock()

    dummy_source = tmp_path / "source.mp4"
    dummy_source.write_bytes(b"mock video bytes")
    dummy_audio = tmp_path / "audio.wav"
    dummy_audio.write_bytes(b"mock audio bytes")

    probe = MediaProbeResult(
        duration=20.0,
        width=1920,
        height=1080,
        fps=30.0,
        video_codec="h264",
        audio_codec="aac",
        audio_sample_rate=16000,
        audio_channels=1,
    )
    loudness = LoudnessMetrics(
        integrated_loudness=-16.0,
        true_peak=-1.5,
        loudness_range=4.0,
    )
    ingest.execute.return_value = IngestionResult(
        job_id="job-integration",
        source_path=dummy_source,
        sha256="fake-sha256",
        probe=probe,
        audio_wav_path=dummy_audio,
        loudness=loudness,
    )

    words = [WordTiming(word="Automation", start=0.0, end=0.8, probability=0.98)]
    segments = [TranscriptSegment(id=0, start=0.0, end=0.8, text="Automation", words=words)]
    transcript = TranscriptEntity(
        text="Automation", segments=segments, language="en", duration=20.0
    )
    transcribe.execute.return_value = TranscriptionResult(
        job_id="job-integration",
        transcript=transcript,
        cached=False,
        execution_time_seconds=0.5,
        device_used="cuda",
        detected_language="en",
    )

    candidate = ClipCandidate(
        id="clip-int-01",
        job_id="job-integration",
        start_time=0.0,
        end_time=10.0,
        title="Integration Clip",
        hook="Amazing video",
        summary="A clip summary",
        rationale="High virality",
        virality_score=92,
        language="en",
    )
    analyze.execute.return_value = AnalysisResult(
        job_id="job-integration",
        candidates=[candidate],
        total_candidates=1,
        provider_used="gemini",
        model_used="gemini-2.0-flash",
        execution_time_seconds=0.4,
    )

    render.execute.return_value = RenderResult(
        clip_id="clip-int-01",
        video_path=tmp_path / "output_clip.mp4",
        thumbnail_path=tmp_path / "output_thumb.webp",
        duration=10.0,
        width=1080,
        height=1920,
        render_time_seconds=1.1,
        encoder_used="h264_nvenc",
    )

    return ingest, transcribe, analyze, render


@pytest.mark.asyncio
async def test_concurrent_job_processing(mock_pipeline_use_cases, tmp_path: Path):
    """Submits 3 concurrent jobs and verifies WorkerPool processes them concurrently and finishes all."""
    ingest, transcribe, analyze, render = mock_pipeline_use_cases

    test_id = uuid.uuid4().hex[:6]
    stream_key = f"test:stream:conc:{test_id}"
    group_name = f"test:group:conc:{test_id}"
    dlq_key = f"test:stream:dlq:{test_id}"

    db_path = tmp_path / "integration_conc.db"
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{db_path.as_posix()}")
    await repo.init_db()

    redis_client = aioredis.from_url("redis://localhost:6379/0", decode_responses=True, protocol=2)
    queue = RedisTaskQueue(
        stream_key=stream_key,
        group_name=group_name,
        dlq_key=dlq_key,
        client=redis_client,
    )
    await queue.ensure_group_exists()

    # Enqueue 3 jobs
    job_ids = [f"job-conc-{i}-{test_id}" for i in range(1, 4)]
    for jid in job_ids:
        job = JobEntity(id=jid, source_url="https://youtube.com/watch?v=sample")
        await repo.create(job)
        await queue.enqueue_job(job_id=jid)

    settings = Settings(temp_dir=tmp_path)
    pool = WorkerPool(
        queue=queue,
        repository=repo,
        concurrency=3,
        gpu_concurrency=1,
        ingest_use_case=ingest,
        transcribe_use_case=transcribe,
        analyze_use_case=analyze,
        render_use_case=render,
        settings=settings,
    )

    try:
        await pool.start()

        # Poll until all 3 jobs reach COMPLETED or timeout
        for _ in range(30):
            await asyncio.sleep(0.5)
            completed_count = await repo.count_jobs(status=JobStatus.COMPLETED)
            if completed_count == 3:
                break

        assert await repo.count_jobs(status=JobStatus.COMPLETED) == 3

        # Verify all 3 jobs have rendered clips recorded
        for jid in job_ids:
            j = await repo.get_by_id(jid)
            assert j is not None
            assert j.status == JobStatus.COMPLETED
            assert j.stage_progress == 1.0
            assert len(j.rendered_clips) == 1
            assert j.clips == ["clip-int-01"]

    finally:
        await pool.stop(timeout_seconds=2.0)
        await redis_client.delete(stream_key, dlq_key)
        await queue.close()
        await repo.close()


@pytest.mark.asyncio
async def test_duplicate_delivery_idempotency(mock_pipeline_use_cases, tmp_path: Path):
    """Verifies that delivering the same job ID twice is handled idempotently without duplicate rendering."""
    ingest, transcribe, analyze, render = mock_pipeline_use_cases

    test_id = uuid.uuid4().hex[:6]
    stream_key = f"test:stream:idem:{test_id}"
    group_name = f"test:group:idem:{test_id}"
    dlq_key = f"test:stream:dlq:{test_id}"

    db_path = tmp_path / "integration_idem.db"
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{db_path.as_posix()}")
    await repo.init_db()

    redis_client = aioredis.from_url("redis://localhost:6379/0", decode_responses=True, protocol=2)
    queue = RedisTaskQueue(
        stream_key=stream_key,
        group_name=group_name,
        dlq_key=dlq_key,
        client=redis_client,
    )
    await queue.ensure_group_exists()

    job_id = f"job-idem-{test_id}"
    job = JobEntity(id=job_id, source_url="https://youtube.com/watch?v=sample")
    await repo.create(job)

    # Enqueue same job TWICE into stream
    await queue.enqueue_job(job_id=job_id)
    await queue.enqueue_job(job_id=job_id)

    settings = Settings(temp_dir=tmp_path)
    pool = WorkerPool(
        queue=queue,
        repository=repo,
        concurrency=1,
        gpu_concurrency=1,
        ingest_use_case=ingest,
        transcribe_use_case=transcribe,
        analyze_use_case=analyze,
        render_use_case=render,
        settings=settings,
    )

    try:
        await pool.start()

        # Wait until job completes
        for _ in range(20):
            await asyncio.sleep(0.5)
            j = await repo.get_by_id(job_id)
            if j and j.status == JobStatus.COMPLETED:
                break

        reloaded = await repo.get_by_id(job_id)
        assert reloaded is not None
        assert reloaded.status == JobStatus.COMPLETED

        # Pipeline was executed only once for the job, second delivery was safely dropped
        assert ingest.execute.call_count == 1

    finally:
        await pool.stop(timeout_seconds=2.0)
        await redis_client.delete(stream_key, dlq_key)
        await queue.close()
        await repo.close()


@pytest.mark.asyncio
async def test_crashed_worker_pending_recovery(mock_pipeline_use_cases, tmp_path: Path):
    """Simulates a worker crashing mid-flight without ACKing, then verified recovered by another worker."""
    ingest, transcribe, analyze, render = mock_pipeline_use_cases

    test_id = uuid.uuid4().hex[:6]
    stream_key = f"test:stream:crash:{test_id}"
    group_name = f"test:group:crash:{test_id}"
    dlq_key = f"test:stream:dlq:{test_id}"

    db_path = tmp_path / "integration_crash.db"
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{db_path.as_posix()}")
    await repo.init_db()

    redis_client = aioredis.from_url("redis://localhost:6379/0", decode_responses=True, protocol=2)
    queue_a = RedisTaskQueue(
        stream_key=stream_key,
        group_name=group_name,
        dlq_key=dlq_key,
        consumer_name="worker-doomed-a",
        client=redis_client,
    )
    await queue_a.ensure_group_exists()

    job_id = f"job-crash-{test_id}"
    job = JobEntity(id=job_id, source_url="https://youtube.com/watch?v=sample")
    await repo.create(job)
    await queue_a.enqueue_job(job_id=job_id)

    # Worker A dequeues the message...
    msg = await queue_a.dequeue_message(timeout_seconds=2)
    assert msg is not None
    _msg_id, rec_jid, _ = msg
    assert rec_jid == job_id

    # ... but Worker A CRASHES! (no ack, lease expires)
    await queue_a.release_lease(f"job:{job_id}")

    # Worker B starts with a janitor checking idle >= 0 ms
    queue_b = RedisTaskQueue(
        stream_key=stream_key,
        group_name=group_name,
        dlq_key=dlq_key,
        consumer_name="worker-rescuer-b",
        client=redis_client,
    )

    settings = Settings(temp_dir=tmp_path)
    pool_b = WorkerPool(
        queue=queue_b,
        repository=repo,
        concurrency=1,
        gpu_concurrency=1,
        min_idle_recovery_seconds=0,
        ingest_use_case=ingest,
        transcribe_use_case=transcribe,
        analyze_use_case=analyze,
        render_use_case=render,
        settings=settings,
    )

    try:
        # Worker B dequeues with min_idle_recovery_seconds=0
        worker_b = pool_b.create_worker("worker-rescuer-b-1")
        handled = await worker_b.process_one_job(timeout_seconds=2)
        assert handled is True

        # Verify job completed by Worker B
        final_job = await repo.get_by_id(job_id)
        assert final_job is not None
        assert final_job.status == JobStatus.COMPLETED

    finally:
        await redis_client.delete(stream_key, dlq_key)
        await queue_a.close()
        await queue_b.close()
        await repo.close()
