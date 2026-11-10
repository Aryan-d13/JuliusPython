"""Integration tests for staged job submission, initial PENDING state, and stage routing."""

from pathlib import Path
from unittest.mock import AsyncMock, MagicMock
import io
import pytest
from httpx import ASGITransport, AsyncClient

from julius.api.dependencies import set_app_dependencies
from julius.api.main import create_app
from julius.api.routes.events import get_event_service
from julius.api.schemas.jobs import JobSubmitUrlRequest
from julius.config.settings import Settings
from julius.domain.models.job import JobEntity, JobStatus
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository


def test_job_submit_request_priority_default():
    req = JobSubmitUrlRequest(source_url="https://youtu.be/dummy")
    assert req.priority == 0


def test_job_entity_initial_stage_is_pending():
    job = JobEntity(id="job-api-1", source_url="https://youtu.be/dummy")
    assert job.status == JobStatus.PENDING
    assert job.current_stage == "Waiting for available worker..."


@pytest.mark.asyncio
async def test_submit_job_url_enqueues_to_download_stage(tmp_path: Path):
    settings = Settings(temp_dir=tmp_path, api_key_enabled=False)
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_url.db")
    await repo.init_db()

    mock_queue = MagicMock()
    mock_queue.enqueue_stage_job = AsyncMock(return_value="msg-101")
    mock_queue.enqueue_job = AsyncMock(return_value="msg-legacy")

    mock_event_service = MagicMock()
    mock_event_service.publish_event = AsyncMock()

    set_app_dependencies(repo=repo, queue=mock_queue)
    app.dependency_overrides[get_event_service] = lambda: mock_event_service

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/jobs",
            json={"source_url": "https://www.youtube.com/watch?v=sample123"},
        )
        assert res.status_code == 201
        data = res.json()
        assert data["status"] == "PENDING"
        assert data["current_stage"] == "Waiting for available worker..."
        assert data["stage_progress"] == 0.0

        # Verify staged queue was called with "download"
        mock_queue.enqueue_stage_job.assert_awaited_once_with(
            "download", job_id=data["id"], priority=0
        )
        mock_queue.enqueue_job.assert_not_called()

        # Verify event was published with PENDING status
        mock_event_service.publish_event.assert_awaited_once_with(
            job_id=data["id"],
            event_type="ENQUEUED",
            status="PENDING",
            current_stage="Waiting for available worker...",
            stage_progress=0.0,
        )


@pytest.mark.asyncio
async def test_submit_job_fallback_to_enqueue_job(tmp_path: Path):
    settings = Settings(temp_dir=tmp_path, api_key_enabled=False)
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_fallback.db")
    await repo.init_db()

    # Mock queue without enqueue_stage_job
    mock_queue = MagicMock(spec=["enqueue_job"])
    mock_queue.enqueue_job = AsyncMock(return_value="msg-fallback")

    mock_event_service = MagicMock()
    mock_event_service.publish_event = AsyncMock()

    set_app_dependencies(repo=repo, queue=mock_queue)
    app.dependency_overrides[get_event_service] = lambda: mock_event_service

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post(
            "/api/v1/jobs",
            json={"source_url": "https://www.youtube.com/watch?v=sample-fallback", "priority": 2},
        )
        assert res.status_code == 201
        data = res.json()
        assert data["status"] == "PENDING"
        mock_queue.enqueue_job.assert_awaited_once_with(job_id=data["id"], priority=2)


@pytest.mark.asyncio
async def test_submit_job_file_upload_enqueues_to_transcribe_stage(tmp_path: Path):
    settings = Settings(temp_dir=tmp_path, api_key_enabled=False)
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_upload.db")
    await repo.init_db()

    mock_queue = MagicMock()
    mock_queue.enqueue_stage_job = AsyncMock(return_value="msg-102")
    mock_queue.enqueue_job = AsyncMock()

    mock_event_service = MagicMock()
    mock_event_service.publish_event = AsyncMock()

    set_app_dependencies(repo=repo, queue=mock_queue)
    app.dependency_overrides[get_event_service] = lambda: mock_event_service

    file_content = b"fake-video-content-direct-stream"
    files = {"file": ("interview.mp4", io.BytesIO(file_content), "video/mp4")}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post("/api/v1/jobs", files=files)
        assert res.status_code == 201
        data = res.json()
        assert data["status"] == "PENDING"
        assert data["current_stage"] == "Waiting for available worker..."

        # Verify staged queue was called with "transcribe"
        mock_queue.enqueue_stage_job.assert_awaited_once_with(
            "transcribe", job_id=data["id"], priority=0
        )


@pytest.mark.asyncio
async def test_upload_endpoint_enqueues_to_transcribe_stage(tmp_path: Path):
    settings = Settings(temp_dir=tmp_path, api_key_enabled=False)
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_direct.db")
    await repo.init_db()

    mock_queue = MagicMock()
    mock_queue.enqueue_stage_job = AsyncMock(return_value="msg-103")
    mock_queue.enqueue_job = AsyncMock()

    mock_event_service = MagicMock()
    mock_event_service.publish_event = AsyncMock()

    set_app_dependencies(repo=repo, queue=mock_queue)
    app.dependency_overrides[get_event_service] = lambda: mock_event_service

    file_content = b"fake-video-content-for-upload-endpoint"
    files = {"file": ("recording.mp4", io.BytesIO(file_content), "video/mp4")}

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        res = await client.post("/api/v1/jobs/upload", files=files)
        assert res.status_code == 201
        data = res.json()
        assert data["status"] == "PENDING"
        assert data["current_stage"] == "Waiting for available worker..."

        # Verify staged queue was called with "transcribe"
        mock_queue.enqueue_stage_job.assert_awaited_once_with(
            "transcribe", job_id=data["id"], priority=0
        )


@pytest.mark.asyncio
async def test_list_jobs_filter_by_pending_and_queued(tmp_path: Path):
    settings = Settings(temp_dir=tmp_path, api_key_enabled=False)
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_filter.db")
    await repo.init_db()

    mock_queue = MagicMock()
    mock_queue.enqueue_stage_job = AsyncMock(return_value="msg-104")
    set_app_dependencies(repo=repo, queue=mock_queue)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        # Submit a job
        await client.post(
            "/api/v1/jobs",
            json={"source_url": "https://www.youtube.com/watch?v=sample-filter"},
        )

        # Filter by PENDING
        res_pending = await client.get("/api/v1/jobs?status=PENDING")
        assert res_pending.status_code == 200
        assert res_pending.json()["total"] >= 1
        assert res_pending.json()["items"][0]["status"] == "PENDING"

        # Filter by QUEUED (backward compatibility alias)
        res_queued = await client.get("/api/v1/jobs?status=QUEUED")
        assert res_queued.status_code == 200
        assert res_queued.json()["total"] >= 1
