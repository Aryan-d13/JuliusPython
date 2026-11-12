"""Unit tests for Server-Sent Events (SSE) telemetry streaming and event broadcasting."""

import asyncio

import pytest

from julius.api.services.event_service import EventService, sanitize_diagnostics
from julius.config.settings import Settings
from julius.domain.models.job import JobEntity, JobStatus
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository


def test_sanitize_diagnostics_masks_paths_and_secrets():
    raw_payload = {
        "local_file": "C:\\Users\\admin\\AppData\\video.mp4",
        "linux_path": "/var/data/private/clips/output.mp4",
        "api_key": "sk-secret-token-12345",
        "nested": {
            "password": "super-secret-pass",
            "safe_text": "Normal transcript content",
        },
        "path_list": ["D:\\Julius\\temp\\sample.wav"],
    }

    sanitized = sanitize_diagnostics(raw_payload)
    assert "[sanitized_path]" in sanitized["local_file"]
    assert "[sanitized_path]" in sanitized["linux_path"]
    assert sanitized["api_key"] == "******"
    assert sanitized["nested"]["password"] == "******"
    assert sanitized["nested"]["safe_text"] == "Normal transcript content"
    assert "[sanitized_path]" in sanitized["path_list"][0]


@pytest.mark.asyncio
async def test_sse_stream_initial_snapshot(tmp_path):
    settings = Settings(temp_dir=tmp_path, api_key_enabled=False)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_sse.db")
    await repo.init_db()

    job = JobEntity(
        id="job-sse-001",
        user_id="user-123",
        source_url="https://example.com/test.mp4",
        status=JobStatus.QUEUED,
        current_stage="QUEUED",
        stage_progress=0.0,
    )
    await repo.create(job)

    event_service = EventService(settings=settings)
    gen = event_service.subscribe_sse_stream(
        job_id="job-sse-001",
        repository=repo,
        last_event_id=None,
    )

    # First message must be SNAPSHOT
    msg = await anext(gen)
    assert "event: SNAPSHOT" in msg
    assert "id: 1" in msg
    assert ('"status": "PENDING"' in msg or '"status": "QUEUED"' in msg)

    await gen.aclose()
    await event_service.close()
    await repo.close()


@pytest.mark.asyncio
async def test_sse_stream_terminal_job_ends_immediately(tmp_path):
    settings = Settings(temp_dir=tmp_path, api_key_enabled=False)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_sse_term.db")
    await repo.init_db()

    job = JobEntity(
        id="job-sse-term",
        user_id="user-123",
        source_url="https://example.com/test.mp4",
        status=JobStatus.COMPLETED,
        current_stage="COMPLETED",
        stage_progress=1.0,
    )
    await repo.create(job)

    event_service = EventService(settings=settings)
    gen = event_service.subscribe_sse_stream(
        job_id="job-sse-term",
        repository=repo,
    )

    # First message: SNAPSHOT
    msg1 = await anext(gen)
    assert "event: SNAPSHOT" in msg1

    # Second message: END (job is terminal)
    msg2 = await anext(gen)
    assert "event: END" in msg2
    assert '"status": "COMPLETED"' in msg2

    # Generator should be exhausted
    with pytest.raises(StopAsyncIteration):
        await anext(gen)

    await event_service.close()
    await repo.close()


@pytest.mark.asyncio
async def test_sse_stream_last_event_id_offset(tmp_path):
    settings = Settings(temp_dir=tmp_path, api_key_enabled=False)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_sse_id.db")
    await repo.init_db()

    job = JobEntity(
        id="job-sse-reconnect",
        user_id="user-123",
        source_url="https://example.com/test.mp4",
        status=JobStatus.COMPLETED,
        current_stage="COMPLETED",
    )
    await repo.create(job)

    event_service = EventService(settings=settings)
    gen = event_service.subscribe_sse_stream(
        job_id="job-sse-reconnect",
        repository=repo,
        last_event_id="42",
    )

    # Next event starts at 43
    msg1 = await anext(gen)
    assert "id: 43" in msg1

    msg2 = await anext(gen)
    assert "id: 44" in msg2

    await event_service.close()
    await repo.close()


@pytest.mark.asyncio
async def test_sse_pubsub_broadcast_and_heartbeat(tmp_path):
    settings = Settings(temp_dir=tmp_path, api_key_enabled=False)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_sse_broadcast.db")
    await repo.init_db()

    job = JobEntity(
        id="job-sse-live",
        user_id="user-123",
        source_url="https://example.com/test.mp4",
        status=JobStatus.DOWNLOADING,
        current_stage="DOWNLOADING",
        stage_progress=0.15,
    )
    await repo.create(job)

    event_service = EventService(settings=settings)
    gen = event_service.subscribe_sse_stream(
        job_id="job-sse-live",
        repository=repo,
        heartbeat_interval_seconds=0.2,  # Ultra fast heartbeat for test
    )

    # Initial snapshot
    snapshot = await anext(gen)
    assert "event: SNAPSHOT" in snapshot

    # Give redis subscriber a moment to register channel
    await asyncio.sleep(0.1)

    # Broadcast event via event_service
    await event_service.publish_event(
        job_id="job-sse-live",
        event_type="STAGE_PROGRESS",
        status="TRANSCRIBING",
        current_stage="Transcribing audio with Whisper Turbo",
        stage_progress=0.45,
    )

    # Next message from stream should be the published stage progress event or heartbeat
    received_event = None
    for _ in range(5):
        msg = await anext(gen)
        if "event: STAGE_PROGRESS" in msg:
            received_event = msg
            break
        elif ": ping" in msg:
            continue

    assert received_event is not None
    assert "event: STAGE_PROGRESS" in received_event
    assert '"status": "TRANSCRIBING"' in received_event

    await gen.aclose()
    await event_service.close()
    await repo.close()
