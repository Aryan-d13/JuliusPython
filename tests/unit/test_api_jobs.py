"""Unit tests for Job Management REST endpoints."""

from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from julius.api.dependencies import get_credit_service, get_current_user, set_app_dependencies
from julius.api.main import create_app
from julius.config.settings import Settings
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.job import JobStatus
from julius.domain.models.user import UserEntity
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository

TEST_USER = UserEntity(
    id="test-user-123",
    email="test@julius.ai",
    full_name="Test Operator",
    is_active=True,
    is_verified=True,
)


def setup_test_app(tmp_path):
    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=False,
    )
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test.db")
    queue = RedisTaskQueue(stream_key=f"test:stream:jobs:{tmp_path.name}")
    set_app_dependencies(repo=repo, queue=queue)
    app.dependency_overrides[get_current_user] = lambda: TEST_USER
    mock_credit = AsyncMock()
    mock_credit.reserve_credits.return_value = None
    mock_credit.release_all_reserved.return_value = None
    mock_credit.capture_credits.return_value = None
    app.dependency_overrides[get_credit_service] = lambda: mock_credit
    return app, repo, queue


def test_submit_job_url_success(tmp_path):
    app, _, _ = setup_test_app(tmp_path)
    with TestClient(app) as client:
        payload = {
            "source_url": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
            "priority": 5,
        }
        res = client.post("/api/v1/jobs", json=payload)
        assert res.status_code == 201
        data = res.json()
        assert data["source_url"] == payload["source_url"]
        assert data["status"] in ("PENDING", "QUEUED")
        assert data["id"].startswith("job-")


def test_submit_job_invalid_json(tmp_path):
    app, _, _ = setup_test_app(tmp_path)
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/jobs",
            content="invalid json payload",
            headers={"Content-Type": "application/json"},
        )
        assert res.status_code == 400
        assert res.json()["error"]["code"] == "INVALID_JSON"


def test_submit_job_multipart_no_input(tmp_path):
    app, _, _ = setup_test_app(tmp_path)
    with TestClient(app) as client:
        res = client.post(
            "/api/v1/jobs",
            data={"priority": "0"},
        )
        assert res.status_code == 400
        assert res.json()["error"]["code"] == "INVALID_REQUEST"


def test_list_jobs_and_filtering(tmp_path):
    app, _, _ = setup_test_app(tmp_path)
    with TestClient(app) as client:
        # Submit 2 jobs
        client.post("/api/v1/jobs", json={"source_url": "https://youtube.com/watch?v=1"})
        client.post("/api/v1/jobs", json={"source_url": "https://youtube.com/watch?v=2"})

        res = client.get("/api/v1/jobs?limit=10&offset=0")
        assert res.status_code == 200
        data = res.json()
        assert data["total"] >= 2
        assert len(data["items"]) >= 2
        assert data["limit"] == 10
        assert data["offset"] == 0

        # Filter by QUEUED
        res_queued = client.get("/api/v1/jobs?status=QUEUED")
        assert res_queued.status_code == 200
        assert res_queued.json()["total"] >= 2

        # Filter by invalid status
        res_bad = client.get("/api/v1/jobs?status=NON_EXISTENT_STATUS")
        assert res_bad.status_code == 400
        assert res_bad.json()["error"]["code"] == "INVALID_STATUS"


def test_get_job_by_id(tmp_path):
    app, _, _ = setup_test_app(tmp_path)
    with TestClient(app) as client:
        res_create = client.post(
            "/api/v1/jobs", json={"source_url": "https://example.com/video.mp4"}
        )
        job_id = res_create.json()["id"]

        # Success 200
        res = client.get(f"/api/v1/jobs/{job_id}")
        assert res.status_code == 200
        assert res.json()["id"] == job_id
        assert res.json()["status"] in ("PENDING", "QUEUED")

        # Not found 404
        res_missing = client.get("/api/v1/jobs/missing-job-xyz")
        assert res_missing.status_code == 404
        assert res_missing.json()["error"]["code"] == "NOT_FOUND"


def test_cancel_job(tmp_path):
    app, _, _ = setup_test_app(tmp_path)
    with TestClient(app) as client:
        res_create = client.post(
            "/api/v1/jobs", json={"source_url": "https://example.com/video.mp4"}
        )
        job_id = res_create.json()["id"]

        # Cancel active job
        res_cancel = client.post(f"/api/v1/jobs/{job_id}/cancel")
        assert res_cancel.status_code == 200
        assert res_cancel.json()["cancellation_requested"] is True

        # Not found 404
        res_404 = client.post("/api/v1/jobs/missing-job-xyz/cancel")
        assert res_404.status_code == 404


def test_retry_job(tmp_path):
    app, _, _ = setup_test_app(tmp_path)
    with TestClient(app) as client:
        res_create = client.post(
            "/api/v1/jobs", json={"source_url": "https://example.com/video.mp4"}
        )
        job_id = res_create.json()["id"]

        # Cannot retry job in QUEUED status
        res_retry_bad = client.post(f"/api/v1/jobs/{job_id}/retry")
        assert res_retry_bad.status_code == 400
        assert res_retry_bad.json()["error"]["code"] == "INVALID_RETRY"


def test_get_job_results_and_clip_streams(tmp_path):
    app, repo, _ = setup_test_app(tmp_path)

    # Prepare dummy video and thumbnail files
    fake_video = tmp_path / "clip_0.mp4"
    fake_video.write_bytes(b"fake-mp4-stream-data")
    fake_thumb = tmp_path / "clip_0.webp"
    fake_thumb.write_bytes(b"fake-webp-image-data")

    with TestClient(app) as client:
        res_create = client.post(
            "/api/v1/jobs", json={"source_url": "https://example.com/video.mp4"}
        )
        job_id = res_create.json()["id"]

        # Check results when empty
        res_results = client.get(f"/api/v1/jobs/{job_id}/results")
        assert res_results.status_code == 200
        assert res_results.json()["job_id"] == job_id
        assert len(res_results.json()["candidates"]) == 0

        # Simulate completed job with rendered clips in repo
        import asyncio

        async def inject_results():
            job = await repo.get_by_id(job_id)
            job.status = JobStatus.COMPLETED
            candidate = ClipCandidate(
                id="cand-001",
                job_id=job_id,
                start_time=10.0,
                end_time=35.0,
                title="Shocking Revelation",
                hook="Did you know this happened?",
                virality_score=88,
                rationale="Great opening hook and retention curve.",
            )
            job.clip_candidates = [candidate.model_dump(mode="json")]
            job.rendered_clips = [
                {
                    "clip_id": "clip-001",
                    "video_path": str(fake_video),
                    "thumbnail_path": str(fake_thumb),
                    "duration_seconds": 25.0,
                    "resolution": "1080x1920",
                }
            ]
            job.clips = [str(fake_video)]
            await repo.update(job)

        asyncio.run(inject_results())

        # Check results with clips
        res_results2 = client.get(f"/api/v1/jobs/{job_id}/results")
        assert res_results2.status_code == 200
        data = res_results2.json()
        assert len(data["candidates"]) == 1
        assert len(data["rendered_clips"]) == 1
        assert data["rendered_clips"][0]["clip_id"] == "clip-001"

        # Stream clip video
        res_vid = client.get(f"/api/v1/jobs/{job_id}/clips/clip-001/video")
        assert res_vid.status_code == 200
        assert res_vid.content == b"fake-mp4-stream-data"
        assert res_vid.headers["content-type"] == "video/mp4"

        # Stream clip thumbnail
        res_thumb = client.get(f"/api/v1/jobs/{job_id}/clips/clip-001/thumbnail")
        assert res_thumb.status_code == 200
        assert res_thumb.content == b"fake-webp-image-data"
        assert res_thumb.headers["content-type"] == "image/webp"

        # Missing clip 404
        res_vid_404 = client.get(f"/api/v1/jobs/{job_id}/clips/non-existent/video")
        assert res_vid_404.status_code == 404
        assert res_vid_404.json()["error"]["code"] == "CLIP_NOT_FOUND"

        res_thumb_404 = client.get(f"/api/v1/jobs/{job_id}/clips/non-existent/thumbnail")
        assert res_thumb_404.status_code == 404
        assert res_thumb_404.json()["error"]["code"] == "THUMBNAIL_NOT_FOUND"
