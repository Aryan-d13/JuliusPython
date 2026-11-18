"""Unit tests for streaming multipart video uploads, validation, and security."""

import io
from pathlib import Path
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from julius.api.dependencies import (
    get_credit_service,
    get_current_user,
    set_app_dependencies,
)
from julius.api.main import create_app
from julius.config.settings import Settings
from julius.domain.models.user import UserEntity
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository

TEST_USER = UserEntity(
    id="test-upload-user-1",
    email="uploader@julius.ai",
    full_name="Upload Tester",
    is_active=True,
    is_verified=True,
)


def setup_upload_test_app(tmp_path, max_size_bytes: int = 50 * 1024 * 1024):
    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=False,
        max_upload_size_bytes=max_size_bytes,
        allowed_upload_extensions=[".mp4", ".mov", ".mkv", ".webm"],
    )
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_upload.db")
    queue = RedisTaskQueue(stream_key=f"test:stream:upload:{tmp_path.name}")
    set_app_dependencies(repo=repo, queue=queue)
    app.dependency_overrides[get_current_user] = lambda: TEST_USER
    mock_credit = AsyncMock()
    mock_credit.reserve_credits.return_value = None
    mock_credit.release_all_reserved.return_value = None
    mock_credit.capture_credits.return_value = None
    app.dependency_overrides[get_credit_service] = lambda: mock_credit
    return app, settings


def test_upload_job_success_multipart(tmp_path):
    app, _ = setup_upload_test_app(tmp_path)
    file_content = b"valid-mp4-video-stream-content" * 100

    with TestClient(app) as client:
        files = {"file": ("sample_presentation.mp4", io.BytesIO(file_content), "video/mp4")}
        data = {"custom_job_id": "job-upload-test-001", "priority": "10"}

        res = client.post("/api/v1/jobs/upload", files=files, data=data)
        assert res.status_code == 201
        body = res.json()
        assert body["id"] == "job-upload-test-001"
        assert body["status"] in ("PENDING", "QUEUED")
        assert body["local_source_path"] is not None

        # Verify file is saved in temp/uploads directory
        uploaded_path = Path(body["local_source_path"])
        assert uploaded_path.exists()
        assert uploaded_path.read_bytes() == file_content
        assert uploaded_path.name.endswith(".mp4")


def test_submit_job_with_file_upload(tmp_path):
    app, _ = setup_upload_test_app(tmp_path)
    file_content = b"webm-binary-content-12345"

    with TestClient(app) as client:
        files = {"file": ("interview_recording.webm", io.BytesIO(file_content), "video/webm")}
        res = client.post("/api/v1/jobs", files=files)
        assert res.status_code == 201
        body = res.json()
        assert body["status"] in ("PENDING", "QUEUED")
        assert body["local_source_path"] is not None
        assert Path(body["local_source_path"]).exists()


def test_upload_rejects_unsupported_extension(tmp_path):
    app, _ = setup_upload_test_app(tmp_path)
    bad_content = b"echo 'malicious script'"

    with TestClient(app) as client:
        files = {"file": ("payload.exe", io.BytesIO(bad_content), "application/octet-stream")}
        res = client.post("/api/v1/jobs/upload", files=files)
        assert res.status_code == 415
        assert res.json()["error"]["code"] == "UNSUPPORTED_MEDIA_TYPE"


def test_upload_enforces_size_limit_and_cleans_tmp(tmp_path):
    # Set 1MB limit (minimum valid setting)
    limit_bytes = 1024 * 1024
    app, settings = setup_upload_test_app(tmp_path, max_size_bytes=limit_bytes)
    oversized_content = b"x" * (2 * 1024 * 1024)

    with TestClient(app) as client:
        files = {"file": ("large_video.mp4", io.BytesIO(oversized_content), "video/mp4")}
        res = client.post("/api/v1/jobs/upload", files=files)
        assert res.status_code == 413
        assert res.json()["error"]["code"] == "PAYLOAD_TOO_LARGE"

        # Verify no orphaned .tmp files remain in upload directory
        upload_dir = settings.temp_dir / "uploads"
        tmp_files = list(upload_dir.glob("*.tmp"))
        assert len(tmp_files) == 0


def test_upload_path_traversal_sanitization(tmp_path):
    app, settings = setup_upload_test_app(tmp_path)
    file_content = b"safe-content"

    with TestClient(app) as client:
        files = {"file": ("../../../../etc/passwd.mp4", io.BytesIO(file_content), "video/mp4")}
        res = client.post("/api/v1/jobs/upload", files=files)
        assert res.status_code == 201

        saved_path = Path(res.json()["local_source_path"])
        # Target must be securely contained within uploads directory
        uploads_dir = (settings.temp_dir / "uploads").resolve()
        assert uploads_dir in saved_path.parents or saved_path.parent == uploads_dir
        assert saved_path.exists()
