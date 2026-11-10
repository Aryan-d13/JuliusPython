"""Unit tests for System Health, Task Queue telemetry, and Prometheus metrics."""

from fastapi.testclient import TestClient

from julius.api.dependencies import set_app_dependencies
from julius.api.main import create_app
from julius.config.settings import Settings
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository


def setup_telemetry_app(tmp_path):
    settings = Settings(temp_dir=tmp_path, api_key_enabled=False)
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_telemetry.db")
    queue = RedisTaskQueue(stream_key=f"test:stream:metrics:{tmp_path.name}")
    set_app_dependencies(repo=repo, queue=queue)
    return app, repo, queue


def test_api_health_endpoint(tmp_path):
    app, _, _ = setup_telemetry_app(tmp_path)
    with TestClient(app) as client:
        # Standard v1 route
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ok"
        assert data["database"] == "connected"
        assert "version" in data
        assert "environment" in data
        assert "timestamp" in data

        # Root alias
        res_root = client.get("/health")
        assert res_root.status_code == 200
        assert res_root.json()["status"] == "ok"


def test_queue_health_endpoint(tmp_path):
    app, _, _ = setup_telemetry_app(tmp_path)
    with TestClient(app) as client:
        res = client.get("/api/v1/health/queue")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "ok"
        assert "stream_key" in data
        assert "group_name" in data
        assert isinstance(data["queued_tasks"], int)
        assert isinstance(data["pending_tasks"], int)
        assert isinstance(data["dead_letter_count"], int)
        assert isinstance(data["active_workers"], int)


def test_prometheus_metrics_endpoint(tmp_path):
    app, _, _ = setup_telemetry_app(tmp_path)

    with TestClient(app) as client:
        # Submit sample jobs through API to verify metric counting
        client.post("/api/v1/jobs", json={"source_url": "https://example.com/video1.mp4"})
        client.post("/api/v1/jobs", json={"source_url": "https://example.com/video2.mp4"})

        res = client.get("/api/v1/metrics")
        assert res.status_code == 200
        assert "text/plain" in res.headers["content-type"]
        body = res.text

        # Validate Prometheus metric format and headers
        assert "# HELP julius_jobs_total" in body
        assert "# TYPE julius_jobs_total gauge" in body
        assert ('julius_jobs_total{status="PENDING"}' in body or 'julius_jobs_total{status="QUEUED"}' in body)
        assert 'julius_jobs_total{status="COMPLETED"}' in body

        assert "# HELP julius_queue_tasks_total" in body
        assert "julius_queue_tasks_total" in body
        assert "julius_queue_pending_tasks_total" in body
        assert "julius_queue_dead_letter_total" in body
        assert "julius_active_workers_total" in body

        # Root alias
        res_alias = client.get("/metrics")
        assert res_alias.status_code == 200
        assert "# HELP julius_jobs_total" in res_alias.text
