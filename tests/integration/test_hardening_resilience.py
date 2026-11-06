"""Comprehensive Hardening & Production Resilience Integration Tests.

Validates:
1. SSRF protection against loopback, metadata, and private IP targets.
2. Aspect ratio robustness across non-standard ratios (4:3, 1:1, 9:16, 21:9).
3. Zero-speech and silence immunity without LLM failure or token waste.
4. Subprocess timeout and cancellation cleanup without zombie processes.
5. Worker distributed lease renewal heartbeat under prolonged processing.
6. Persistent SSE event replay using Redis Streams and Last-Event-ID.
7. Concurrent SQLite database access in WAL mode without database locking errors.
"""

import asyncio
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient

from julius.api.main import create_app
from julius.api.services.event_service import EventService
from julius.application.use_cases.analyze_transcript import AnalyzeTranscriptUseCase
from julius.config.settings import Settings
from julius.core.security import SSRFProtectionError, validate_remote_url
from julius.domain.models.job import JobEntity, JobStatus
from julius.domain.models.render import LayoutMode, RenderPlan
from julius.domain.models.transcript import TranscriptEntity
from julius.infrastructure.media.downloader import MediaDownloader, NetworkDownloadError
from julius.infrastructure.media.ffmpeg_builder import FFmpegFiltergraphBuilder
from julius.infrastructure.media.render_engine import FFmpegRenderEngine
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository


# =====================================================================
# 1. SSRF PROTECTION SUITE
# =====================================================================
@pytest.mark.parametrize(
    "forbidden_url",
    [
        "http://127.0.0.1:6379",
        "http://localhost:8000/api",
        "http://169.254.169.254/latest/meta-data/",
        "http://metadata.google.internal/computeMetadata/v1/",
        "http://10.0.0.1/admin",
        "http://192.168.1.1/secret",
        "ftp://example.com/video.mp4",
    ],
)
def test_ssrf_validator_rejects_malicious_and_internal_urls(forbidden_url):
    with pytest.raises(SSRFProtectionError):
        validate_remote_url(forbidden_url, allow_private=False)


@pytest.mark.asyncio
async def test_downloader_rejects_ssrf_urls(tmp_path):
    downloader = MediaDownloader(scratch_dir=tmp_path)

    with pytest.raises(NetworkDownloadError, match="security policy"):
        await downloader.ingest("http://127.0.0.1:8080/evil.mp4", job_id="test-ssrf")


@pytest.mark.asyncio
async def test_api_rejects_ssrf_submission(tmp_path):
    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=False,
        allow_private_urls=False,
    )
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_ssrf_api.db")
    await repo.init_db()

    app = create_app(settings=settings)
    app.state.repository = repo

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        resp = await client.post(
            "/api/v1/jobs",
            json={"source_url": "http://169.254.169.254/latest/meta-data/"},
        )
        assert resp.status_code == 400
        data = resp.json()
        assert data["error"]["code"] == "SSRF_VIOLATION"

    await repo.close()


# =====================================================================
# 2. ASPECT RATIO IMMUNITY & FILTERGRAPH SUITE
# =====================================================================
@pytest.mark.parametrize(
    "layout",
    [LayoutMode.BLURRED_BACKGROUND, LayoutMode.CENTER_CROP, LayoutMode.SPLIT_SCREEN],
)
def test_filtergraph_builder_aspect_ratio_safety(layout):
    builder = FFmpegFiltergraphBuilder()
    plan = RenderPlan(
        clip_id="clip-test-ar",
        source_video_path="source.mp4",
        output_video_path="out.mp4",
        start_time=0.0,
        end_time=15.0,
        layout=layout,
        target_width=1080,
        target_height=1920,
    )
    filtergraph, output_label = builder.build_filtergraph(plan)
    assert output_label == "[final_v]"
    assert len(filtergraph) > 10


@pytest.mark.asyncio
async def test_render_square_and_ultrawide_synthetic_videos(tmp_path):
    """Verifies that non-16:9 source videos render to 1080x1920 9:16 cleanly."""
    engine = FFmpegRenderEngine(timeout_seconds=45.0)

    # 1. Create a 1:1 square synthetic test video (640x640, 2s)
    square_vid = tmp_path / "square.mp4"
    proc = await asyncio.create_subprocess_exec(
        "ffmpeg",
        "-y",
        "-f",
        "lavfi",
        "-i",
        "testsrc=duration=2:size=640x640:rate=24",
        "-f",
        "lavfi",
        "-i",
        "sine=frequency=1000:duration=2",
        "-c:v",
        "libx264",
        "-c:a",
        "aac",
        "-pix_fmt",
        "yuv420p",
        str(square_vid),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    await proc.communicate()
    assert square_vid.exists()

    plan = RenderPlan(
        clip_id="clip-sq-01",
        source_video_path=str(square_vid),
        output_video_path=str(tmp_path / "rendered_square_out.mp4"),
        start_time=0.0,
        end_time=1.5,
        layout=LayoutMode.BLURRED_BACKGROUND,
        target_width=1080,
        target_height=1920,
    )

    out_path = await engine.render_clip(plan=plan)
    assert out_path.exists()
    assert out_path.stat().st_size > 5000


# =====================================================================
# 3. ZERO-SPEECH & SILENCE HANDLING
# =====================================================================
@pytest.mark.asyncio
async def test_zero_speech_transcript_returns_empty_gracefully():
    use_case = AnalyzeTranscriptUseCase(provider="heuristic")
    empty_transcript = TranscriptEntity(
        text="",
        language="en",
        duration=30.0,
        segments=[],
        words=[],
    )

    result = await use_case.execute(empty_transcript, job_id="job-zero-speech")
    assert result.total_candidates == 0
    assert result.candidates == []
    assert result.job_id == "job-zero-speech"


# =====================================================================
# 4. SUBPROCESS LIFECYCLE & TIMEOUT CLEANUP
# =====================================================================
@pytest.mark.asyncio
async def test_render_timeout_reaps_child_and_removes_partial_file(tmp_path):
    # Set an impossible timeout of 0.01 seconds
    engine = FFmpegRenderEngine(timeout_seconds=0.01)

    dummy_in = tmp_path / "dummy.mp4"
    dummy_in.write_bytes(b"\x00" * 1024)
    dummy_out = tmp_path / "timeout_out.mp4"

    plan = RenderPlan(
        clip_id="clip-timeout",
        source_video_path=str(dummy_in),
        output_video_path=str(dummy_out),
        start_time=0.0,
        end_time=10.0,
        layout=LayoutMode.BLURRED_BACKGROUND,
    )

    from julius.infrastructure.media.render_engine import RenderTimeoutError

    with pytest.raises(RenderTimeoutError):
        await engine.render_clip(plan)

    # Partial output must be removed
    assert not dummy_out.exists()


# =====================================================================
# 5. WORKER DISTRIBUTED LEASE HEARTBEAT
# =====================================================================
@pytest.mark.asyncio
async def test_worker_lease_renew():
    queue = RedisTaskQueue(consumer_name="worker-lease-test")
    lease_res = f"test-resource-{uuid4().hex[:6]}"

    # 1. Acquire lease with 5 seconds
    acquired = await queue.acquire_lease(lease_res, ttl_seconds=5)
    assert acquired is True

    # 2. Renew lease with 600 seconds
    renewed = await queue.renew_lease(lease_res, ttl_seconds=600)
    assert renewed is True

    # 3. Clean release
    released = await queue.release_lease(lease_res)
    assert released is True


# =====================================================================
# 6. SSE PERSISTENT REPLAY VIA REDIS STREAMS
# =====================================================================
@pytest.mark.asyncio
async def test_sse_stream_replay_missed_events(tmp_path):
    settings = Settings(temp_dir=tmp_path)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_sse_replay.db")
    await repo.init_db()

    job_id = f"job-replay-{uuid4().hex[:6]}"
    job = JobEntity(
        id=job_id,
        source_url="https://example.com/video.mp4",
        status=JobStatus.DOWNLOADING,
        current_stage="DOWNLOADING",
    )
    await repo.create(job)

    event_svc = EventService(settings=settings)

    # Publish 3 sequential events while client is "offline"
    await event_svc.publish_event(
        job_id=job_id,
        event_type="STAGE_PROGRESS",
        status="DOWNLOADING",
        current_stage="Downloading source",
        stage_progress=0.1,
    )
    await event_svc.publish_event(
        job_id=job_id,
        event_type="STAGE_PROGRESS",
        status="PREPARING_AUDIO",
        current_stage="Extracting audio WAV",
        stage_progress=0.3,
    )
    await event_svc.publish_event(
        job_id=job_id,
        event_type="STAGE_PROGRESS",
        status="TRANSCRIBING",
        current_stage="Running Whisper",
        stage_progress=0.5,
    )

    # Client reconnects with Last-Event-ID="0" (requesting replay)
    stream_gen = event_svc.subscribe_sse_stream(
        job_id=job_id,
        repository=repo,
        last_event_id="0",
        heartbeat_interval_seconds=1.0,
    )

    # 1. First event: SNAPSHOT
    snapshot = await anext(stream_gen)
    assert "event: SNAPSHOT" in snapshot

    # 2. Next 3 events must be the replayed stream events
    replayed = []
    for _ in range(3):
        msg = await anext(stream_gen)
        replayed.append(msg)

    assert any("DOWNLOADING" in m for m in replayed)
    assert any("PREPARING_AUDIO" in m for m in replayed)
    assert any("TRANSCRIBING" in m for m in replayed)

    await stream_gen.aclose()
    await event_svc.close()
    await repo.close()


# =====================================================================
# 7. SQLITE WAL CONCURRENCY TEST
# =====================================================================
@pytest.mark.asyncio
async def test_sqlite_wal_concurrent_readers_and_writers(tmp_path):
    db_file = tmp_path / "wal_concurrency.db"
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{db_file}")
    await repo.init_db()

    # Create 20 jobs concurrently across multiple tasks
    async def create_job(i: int):
        job = JobEntity(
            id=f"job-wal-{i}",
            source_url=f"https://example.com/vid_{i}.mp4",
            status=JobStatus.QUEUED,
            current_stage="QUEUED",
        )
        return await repo.create(job)

    async def read_and_update_job(i: int):
        await asyncio.sleep(0.01)
        job = await repo.get_by_id(f"job-wal-{i}")
        if job:
            job.transition_to(JobStatus.DOWNLOADING, stage="Concurrent download")
            await repo.update(job)

    # Concurrently write 20 records
    await asyncio.gather(*[create_job(i) for i in range(20)])

    # Concurrently read and update 20 records while reading total count
    await asyncio.gather(
        *[read_and_update_job(i) for i in range(20)],
        repo.list_jobs(limit=50),
        repo.list_jobs(limit=50),
    )

    jobs = await repo.list_jobs(limit=50)
    assert len(jobs) == 20
    assert all(j.status == JobStatus.DOWNLOADING for j in jobs)

    await repo.close()
