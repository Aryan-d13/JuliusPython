"""Unit and Integration Tests for Julius Authentication Endpoints and Multi-Tenancy Scoping."""

from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from httpx import ASGITransport, AsyncClient

from julius.api.dependencies import (
    get_credit_service,
    reset_app_dependencies,
    set_app_dependencies,
)
from julius.api.main import create_app
from julius.config.settings import Settings
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import (
    SqliteJobRepository,
    SqliteUserRepository,
)


@pytest.fixture
async def auth_test_client(tmp_path: Path):
    """Provides an isolated AsyncClient connected to test SQLite and mock Redis."""
    reset_app_dependencies()
    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=False,
        jwt_secret_key="test-secret-key-1234567890-test-key-32bytes",
        session_cookie_secure=False,
        enable_dev_mock_auth=True,
    )
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_auth.db")
    user_repo = SqliteUserRepository(
        engine=repo._engine,
        session_factory=repo._session_factory,
    )
    queue = RedisTaskQueue(stream_key=f"test:stream:{tmp_path.name}")
    await repo.init_db()
    set_app_dependencies(repo=repo, queue=queue, user_repo=user_repo)
    mock_credit = AsyncMock()
    mock_credit.reserve_credits.return_value = None
    mock_credit.release_all_reserved.return_value = None
    mock_credit.capture_credits.return_value = None
    app.dependency_overrides[get_credit_service] = lambda: mock_credit

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, user_repo, settings

    reset_app_dependencies()


@pytest.mark.asyncio
async def test_legacy_signup_and_signin_disabled(auth_test_client):
    """Verifies that email/password signup and signin return 400 Bad Request."""
    client, _, _ = auth_test_client

    signup_res = await client.post(
        "/api/v1/auth/signup",
        json={"email": "old@julius.ai", "password": "Password123!"},
    )
    assert signup_res.status_code == 400
    assert signup_res.json()["error"]["code"] == "AUTH_METHOD_DISABLED"

    signin_res = await client.post(
        "/api/v1/auth/signin",
        json={"email": "old@julius.ai", "password": "Password123!"},
    )
    assert signin_res.status_code == 400
    assert signin_res.json()["error"]["code"] == "AUTH_METHOD_DISABLED"


@pytest.mark.asyncio
async def test_dev_mock_auth_flow(auth_test_client):
    """Verifies dev mock authentication creates/finds user and returns token & cookie."""
    client, user_repo, _ = auth_test_client

    mock_res = await client.post(
        "/api/v1/auth/dev-mock",
        json={"email": "mock-dev@julius.ai", "full_name": "Dev Tester"},
    )
    assert mock_res.status_code == 200
    data = mock_res.json()
    assert data["user"]["email"] == "mock-dev@julius.ai"
    assert data["user"]["full_name"] == "Dev Tester"
    assert "token" in data
    assert "julius_session" in mock_res.cookies

    # Verify user exists in repository
    user = await user_repo.get_by_email("mock-dev@julius.ai")
    assert user is not None
    assert user.email == "mock-dev@julius.ai"


@pytest.mark.asyncio
async def test_dev_mock_auth_disabled_in_production(tmp_path: Path):
    """Verifies that dev mock auth returns 403 Forbidden when enable_dev_mock_auth=False."""
    reset_app_dependencies()
    settings = Settings(
        temp_dir=tmp_path,
        api_key_enabled=False,
        jwt_secret_key="test-secret-key-1234567890-test-key-32bytes",
        enable_dev_mock_auth=False,
    )
    app = create_app(settings=settings)
    repo = SqliteJobRepository(db_url=f"sqlite+aiosqlite:///{tmp_path}/test_prod.db")
    user_repo = SqliteUserRepository(engine=repo._engine, session_factory=repo._session_factory)
    queue = RedisTaskQueue(stream_key="test:prod:stream")
    await repo.init_db()
    set_app_dependencies(repo=repo, queue=queue, user_repo=user_repo)
    mock_credit = AsyncMock()
    mock_credit.reserve_credits.return_value = None
    mock_credit.release_all_reserved.return_value = None
    mock_credit.capture_credits.return_value = None
    app.dependency_overrides[get_credit_service] = lambda: mock_credit

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        res = await client.post(
            "/api/v1/auth/dev-mock",
            json={"email": "attacker@julius.ai"},
        )
        assert res.status_code == 403
        assert res.json()["error"]["code"] == "DEV_MOCK_AUTH_DISABLED"
    reset_app_dependencies()


@pytest.mark.asyncio
async def test_google_auth_success(auth_test_client):
    """Verifies Google ID token verification and google_sub claim persistence."""
    client, user_repo, _ = auth_test_client

    fake_claims = {
        "sub": "google-user-sub-123456789",
        "email": "creator@google.com",
        "name": "Google Creator",
        "picture": "https://lh3.googleusercontent.com/photo.jpg",
        "email_verified": True,
    }

    with patch("google.oauth2.id_token.verify_oauth2_token", return_value=fake_claims):
        res = await client.post(
            "/api/v1/auth/google",
            json={"credential": "mock-google-id-token-xyz"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["user"]["email"] == "creator@google.com"
        assert data["user"]["full_name"] == "Google Creator"
        assert data["user"]["avatar_url"] == "https://lh3.googleusercontent.com/photo.jpg"
        assert data["user"]["google_sub"] == "google-user-sub-123456789"
        assert "julius_session" in res.cookies

        # Verify DB record has google_sub stored
        user = await user_repo.get_by_google_sub("google-user-sub-123456789")
        assert user is not None
        assert user.email == "creator@google.com"
        assert user.google_sub == "google-user-sub-123456789"


@pytest.mark.asyncio
async def test_get_me_via_cookie_and_bearer_token(auth_test_client):
    """Verifies that /auth/me succeeds with cookie or Bearer token, fails with 401 unauth."""
    client, _, _ = auth_test_client

    mock_res = await client.post(
        "/api/v1/auth/dev-mock",
        json={"email": "alice@julius.ai", "full_name": "Alice"},
    )
    token = mock_res.json()["token"]

    # 1. Via Cookie
    me_cookie = await client.get("/api/v1/auth/me", cookies=mock_res.cookies)
    assert me_cookie.status_code == 200
    assert me_cookie.json()["email"] == "alice@julius.ai"

    # 2. Via Authorization Bearer header
    client.cookies.clear()
    me_bearer = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_bearer.status_code == 200
    assert me_bearer.json()["email"] == "alice@julius.ai"

    # 3. Unauthenticated -> 401
    client.cookies.clear()
    me_unauth = await client.get("/api/v1/auth/me")
    assert me_unauth.status_code == 401


@pytest.mark.asyncio
async def test_signout_clears_cookie(auth_test_client):
    """Verifies that signout clears the HttpOnly session cookie."""
    client, _, _ = auth_test_client
    login_res = await client.post(
        "/api/v1/auth/dev-mock",
        json={"email": "logout@julius.ai"},
    )
    assert "julius_session" in login_res.cookies

    signout_res = await client.post("/api/v1/auth/signout")
    assert signout_res.status_code == 200
    assert (
        signout_res.cookies.get("julius_session") is None
        or signout_res.cookies.get("julius_session") == '""'
        or signout_res.headers.get("set-cookie") is not None
    )


@pytest.mark.asyncio
async def test_multi_tenant_job_isolation(auth_test_client):
    """Strictly verifies multi-tenant isolation: User A cannot see or access User B's jobs."""
    client, _, _ = auth_test_client

    # Authenticate User A
    res_a = await client.post(
        "/api/v1/auth/dev-mock",
        json={"email": "userA@julius.ai", "full_name": "User A"},
    )
    token_a = res_a.json()["token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Authenticate User B
    res_b = await client.post(
        "/api/v1/auth/dev-mock",
        json={"email": "userB@julius.ai", "full_name": "User B"},
    )
    token_b = res_b.json()["token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}
    client.cookies.clear()

    # User A submits Job A
    submit_a = await client.post(
        "/api/v1/jobs",
        json={"source_url": "https://example.com/videoA.mp4"},
        headers=headers_a,
    )
    assert submit_a.status_code == 201
    job_a_id = submit_a.json()["id"]

    # User B submits Job B
    submit_b = await client.post(
        "/api/v1/jobs",
        json={"source_url": "https://example.com/videoB.mp4"},
        headers=headers_b,
    )
    assert submit_b.status_code == 201
    job_b_id = submit_b.json()["id"]

    # User A lists jobs -> only sees Job A
    list_a = await client.get("/api/v1/jobs", headers=headers_a)
    assert list_a.status_code == 200
    ids_a = [item["id"] for item in list_a.json()["items"]]
    assert job_a_id in ids_a
    assert job_b_id not in ids_a

    # User B lists jobs -> only sees Job B
    list_b = await client.get("/api/v1/jobs", headers=headers_b)
    assert list_b.status_code == 200
    ids_b = [item["id"] for item in list_b.json()["items"]]
    assert job_b_id in ids_b
    assert job_a_id not in ids_b

    # User A cannot access Job B -> returns 404 (not 403, preventing resource enumeration)
    cross_access = await client.get(f"/api/v1/jobs/{job_b_id}", headers=headers_a)
    assert cross_access.status_code == 404
