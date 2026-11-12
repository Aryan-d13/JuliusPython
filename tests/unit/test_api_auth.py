"""Unit tests for API key authentication, rate limiting, and request tracing middleware."""

import hashlib

from fastapi.testclient import TestClient

from julius.api.dependencies import get_current_user, set_app_dependencies
from julius.api.main import create_app
from julius.config.settings import Settings
from julius.domain.models.user import UserEntity
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository

TEST_USER = UserEntity(
    id="test-auth-user",
    email="authtest@julius.ai",
    full_name="Auth Tester",
    is_active=True,
    is_verified=True,
)


def test_api_auth_disabled_allows_access(tmp_path):
    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=False,
    )
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url="sqlite+aiosqlite:///:memory:")
    queue = RedisTaskQueue(stream_key="test:stream:auth")
    set_app_dependencies(repo=repo, queue=queue)
    app.dependency_overrides[get_current_user] = lambda: TEST_USER

    with TestClient(app) as client:
        # Protected endpoint accessed without API key
        res = client.get("/api/v1/jobs")
        assert res.status_code == 200


def test_api_auth_enabled_rejects_missing_key(tmp_path):
    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=True,
        api_key="secret-api-key-123",
    )
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url="sqlite+aiosqlite:///:memory:")
    queue = RedisTaskQueue(stream_key="test:stream:auth")
    set_app_dependencies(repo=repo, queue=queue)

    with TestClient(app) as client:
        res = client.get("/api/v1/jobs")
        assert res.status_code == 401
        assert res.json()["error"]["code"] == "UNAUTHORIZED"


def test_api_auth_enabled_rejects_invalid_key(tmp_path):
    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=True,
        api_key="secret-api-key-123",
    )
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url="sqlite+aiosqlite:///:memory:")
    queue = RedisTaskQueue(stream_key="test:stream:auth")
    set_app_dependencies(repo=repo, queue=queue)

    with TestClient(app) as client:
        res = client.get("/api/v1/jobs", headers={"X-API-Key": "wrong-key"})
        assert res.status_code == 401
        assert res.json()["error"]["code"] == "UNAUTHORIZED"


def test_api_auth_accepts_valid_header_and_bearer(tmp_path):
    valid_key = "julius-super-secret-key-999"
    hashed_key = hashlib.sha256(valid_key.encode()).hexdigest()

    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=True,
        api_keys_hashed=[hashed_key],
    )
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url="sqlite+aiosqlite:///:memory:")
    queue = RedisTaskQueue(stream_key="test:stream:auth")
    set_app_dependencies(repo=repo, queue=queue)
    app.dependency_overrides[get_current_user] = lambda: TEST_USER

    with TestClient(app) as client:
        # Via X-API-Key header
        res1 = client.get("/api/v1/jobs", headers={"X-API-Key": valid_key})
        assert res1.status_code == 200

        # Via Authorization Bearer header
        res2 = client.get("/api/v1/jobs", headers={"Authorization": f"Bearer {valid_key}"})
        assert res2.status_code == 200


def test_request_id_middleware(tmp_path):
    settings = Settings(temp_dir=tmp_path, api_key_enabled=False)
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url="sqlite+aiosqlite:///:memory:")
    queue = RedisTaskQueue(stream_key="test:stream:auth")
    set_app_dependencies(repo=repo, queue=queue)

    with TestClient(app) as client:
        # Generated X-Request-ID
        res = client.get("/api/v1/health")
        assert res.status_code == 200
        assert "X-Request-ID" in res.headers
        assert len(res.headers["X-Request-ID"]) > 0

        # Echoes client X-Request-ID
        custom_id = "custom-trace-req-456"
        res2 = client.get("/api/v1/health", headers={"X-Request-ID": custom_id})
        assert res2.headers["X-Request-ID"] == custom_id


def test_rate_limiter_middleware_throttles(tmp_path):
    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=False,
        rate_limit_requests_per_minute=3,  # Strict limit for testing
    )
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url="sqlite+aiosqlite:///:memory:")
    queue = RedisTaskQueue(stream_key="test:stream:auth")
    set_app_dependencies(repo=repo, queue=queue)
    app.dependency_overrides[get_current_user] = lambda: TEST_USER

    with TestClient(app) as client:
        # First 3 requests succeed
        for _ in range(3):
            r = client.get("/api/v1/jobs")
            assert r.status_code == 200

        # 4th request in same window is rejected with 429
        r4 = client.get("/api/v1/jobs")
        assert r4.status_code == 429
        assert r4.json()["error"]["code"] == "RATE_LIMIT_EXCEEDED"

        # Health endpoints bypass rate limiter
        r_health = client.get("/api/v1/health")
        assert r_health.status_code == 200
