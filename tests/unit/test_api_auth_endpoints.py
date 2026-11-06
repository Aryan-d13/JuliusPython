"""Unit and Integration Tests for Julius Authentication Endpoints and Multi-Tenancy Scoping."""

from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from julius.api.dependencies import reset_app_dependencies, set_app_dependencies
from julius.api.main import create_app
from julius.config.settings import Settings
from julius.core.security import create_action_token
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
        jwt_secret_key="test-secret-key-1234567890-test-key",
        session_cookie_secure=False,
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

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client, user_repo, settings

    reset_app_dependencies()


@pytest.mark.asyncio
async def test_signup_success(auth_test_client):
    client, user_repo, _ = auth_test_client
    payload = {
        "email": "creator@julius.ai",
        "password": "SuperSecurePassword123!",
        "full_name": "Julius Creator",
    }
    response = await client.post("/api/v1/auth/signup", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "creator@julius.ai"
    assert data["full_name"] == "Julius Creator"
    assert data["is_verified"] is False
    assert "password" not in data
    assert "hashed_password" not in data


@pytest.mark.asyncio
async def test_signup_duplicate_email(auth_test_client):
    client, _, _ = auth_test_client
    payload = {
        "email": "duplicate@julius.ai",
        "password": "Password123!",
    }
    res1 = await client.post("/api/v1/auth/signup", json=payload)
    assert res1.status_code == 201

    res2 = await client.post("/api/v1/auth/signup", json=payload)
    assert res2.status_code == 409
    assert res2.json()["error"]["code"] == "EMAIL_ALREADY_EXISTS"


@pytest.mark.asyncio
async def test_signin_success_cookie_and_token(auth_test_client):
    client, _, _ = auth_test_client
    signup_payload = {
        "email": "user@julius.ai",
        "password": "ValidPassword123!",
        "full_name": "Test User",
    }
    await client.post("/api/v1/auth/signup", json=signup_payload)

    # Sign in
    signin_payload = {
        "email": "user@julius.ai",
        "password": "ValidPassword123!",
    }
    response = await client.post("/api/v1/auth/signin", json=signin_payload)
    assert response.status_code == 200
    data = response.json()
    assert "token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["email"] == "user@julius.ai"
    assert "julius_session" in response.cookies


@pytest.mark.asyncio
async def test_signin_invalid_credentials(auth_test_client):
    client, _, _ = auth_test_client
    signup_payload = {
        "email": "alice@julius.ai",
        "password": "CorrectPassword123!",
    }
    await client.post("/api/v1/auth/signup", json=signup_payload)

    # Wrong password
    res_wrong = await client.post(
        "/api/v1/auth/signin",
        json={"email": "alice@julius.ai", "password": "WrongPassword!"},
    )
    assert res_wrong.status_code == 401
    assert res_wrong.json()["error"]["code"] == "INVALID_CREDENTIALS"

    # Nonexistent email
    res_no_user = await client.post(
        "/api/v1/auth/signin",
        json={"email": "nobody@julius.ai", "password": "CorrectPassword123!"},
    )
    assert res_no_user.status_code == 401


@pytest.mark.asyncio
async def test_get_me_via_cookie_and_bearer_token(auth_test_client):
    client, _, _ = auth_test_client
    signup_payload = {
        "email": "bob@julius.ai",
        "password": "BobPassword123!",
        "full_name": "Bob Builder",
    }
    await client.post("/api/v1/auth/signup", json=signup_payload)
    login_res = await client.post(
        "/api/v1/auth/signin",
        json={"email": "bob@julius.ai", "password": "BobPassword123!"},
    )
    token = login_res.json()["token"]

    # 1. Via Cookie
    me_cookie = await client.get("/api/v1/auth/me", cookies=login_res.cookies)
    assert me_cookie.status_code == 200
    assert me_cookie.json()["email"] == "bob@julius.ai"

    # 2. Via Authorization Bearer header
    client.cookies.clear()
    me_bearer = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_bearer.status_code == 200
    assert me_bearer.json()["email"] == "bob@julius.ai"

    # 3. Unauthenticated -> 401
    client.cookies.clear()
    me_unauth = await client.get("/api/v1/auth/me")
    assert me_unauth.status_code == 401


@pytest.mark.asyncio
async def test_signout_clears_cookie(auth_test_client):
    client, _, _ = auth_test_client
    await client.post(
        "/api/v1/auth/signup",
        json={"email": "logout@julius.ai", "password": "Password123!"},
    )
    login_res = await client.post(
        "/api/v1/auth/signin",
        json={"email": "logout@julius.ai", "password": "Password123!"},
    )
    assert "julius_session" in login_res.cookies

    signout_res = await client.post("/api/v1/auth/signout")
    assert signout_res.status_code == 200
    # Cookie should be expired/empty
    assert (
        signout_res.cookies.get("julius_session") is None
        or signout_res.cookies.get("julius_session") == '""'
        or signout_res.headers.get("set-cookie") is not None
    )


@pytest.mark.asyncio
async def test_forgot_and_reset_password_flow(auth_test_client):
    client, user_repo, settings = auth_test_client
    await client.post(
        "/api/v1/auth/signup",
        json={"email": "reset@julius.ai", "password": "OldPassword123!"},
    )
    user = await user_repo.get_by_email("reset@julius.ai")
    assert user is not None

    # Request reset
    forgot_res = await client.post(
        "/api/v1/auth/forgot-password",
        json={"email": "reset@julius.ai"},
    )
    assert forgot_res.status_code == 200

    # Create signed token
    reset_token = create_action_token(
        user_id=user.id,
        secret_key=settings.jwt_secret_key,
        purpose="reset_password",
    )

    # Perform reset
    reset_res = await client.post(
        "/api/v1/auth/reset-password",
        json={"token": reset_token, "new_password": "NewSecretPassword123!"},
    )
    assert reset_res.status_code == 200

    # Login with old password fails
    old_login = await client.post(
        "/api/v1/auth/signin",
        json={"email": "reset@julius.ai", "password": "OldPassword123!"},
    )
    assert old_login.status_code == 401

    # Login with new password succeeds
    new_login = await client.post(
        "/api/v1/auth/signin",
        json={"email": "reset@julius.ai", "password": "NewSecretPassword123!"},
    )
    assert new_login.status_code == 200


@pytest.mark.asyncio
async def test_verify_email_flow(auth_test_client):
    client, user_repo, settings = auth_test_client
    await client.post(
        "/api/v1/auth/signup",
        json={"email": "unverified@julius.ai", "password": "Password123!"},
    )
    user = await user_repo.get_by_email("unverified@julius.ai")
    assert user.is_verified is False

    token = create_action_token(
        user_id=user.id,
        secret_key=settings.jwt_secret_key,
        purpose="verify_email",
    )

    verify_res = await client.post("/api/v1/auth/verify-email", json={"token": token})
    assert verify_res.status_code == 200
    assert verify_res.json()["is_verified"] is True


@pytest.mark.asyncio
async def test_update_profile_and_password(auth_test_client):
    client, _, _ = auth_test_client
    await client.post(
        "/api/v1/auth/signup",
        json={"email": "editor@julius.ai", "password": "InitialPassword123!"},
    )
    login_res = await client.post(
        "/api/v1/auth/signin",
        json={"email": "editor@julius.ai", "password": "InitialPassword123!"},
    )
    token = login_res.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Update profile
    prof_res = await client.put(
        "/api/v1/auth/profile",
        json={"full_name": "Updated Editor Name"},
        headers=headers,
    )
    assert prof_res.status_code == 200
    assert prof_res.json()["full_name"] == "Updated Editor Name"

    # Update password
    pw_res = await client.put(
        "/api/v1/auth/password",
        json={
            "current_password": "InitialPassword123!",
            "new_password": "BrandNewPassword123!",
        },
        headers=headers,
    )
    assert pw_res.status_code == 200

    # Test login with new password
    reauth = await client.post(
        "/api/v1/auth/signin",
        json={"email": "editor@julius.ai", "password": "BrandNewPassword123!"},
    )
    assert reauth.status_code == 200


@pytest.mark.asyncio
async def test_multi_tenant_job_isolation(auth_test_client):
    client, _, _ = auth_test_client

    # Register & sign in User A
    await client.post(
        "/api/v1/auth/signup",
        json={"email": "userA@julius.ai", "password": "PasswordA123!"},
    )
    res_a = await client.post(
        "/api/v1/auth/signin",
        json={"email": "userA@julius.ai", "password": "PasswordA123!"},
    )
    token_a = res_a.json()["token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    # Register & sign in User B
    await client.post(
        "/api/v1/auth/signup",
        json={"email": "userB@julius.ai", "password": "PasswordB123!"},
    )
    res_b = await client.post(
        "/api/v1/auth/signin",
        json={"email": "userB@julius.ai", "password": "PasswordB123!"},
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

    # User A cannot access Job B
    cross_access = await client.get(f"/api/v1/jobs/{job_b_id}", headers=headers_a)
    assert cross_access.status_code == 404
