"""FastAPI dependencies for security, repository, and task queue injection."""

import hashlib
import hmac
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status

from julius.config.settings import Settings, get_settings
from julius.core.logging import get_logger
from julius.domain.interfaces.queue import ITaskQueue
from julius.domain.interfaces.repository import IJobRepository
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository

logger = get_logger("julius.api.auth")

# Module-level singletons for application lifecycle
_repository: SqliteJobRepository | None = None
_queue: RedisTaskQueue | None = None


def set_app_dependencies(repo: SqliteJobRepository, queue: RedisTaskQueue) -> None:
    """Configures global application dependency singletons."""
    global _repository, _queue
    _repository = repo
    _queue = queue


def reset_app_dependencies() -> None:
    """Resets global dependency singletons (useful for test isolation)."""
    global _repository, _queue
    _repository = None
    _queue = None
    try:
        from julius.api.routes.events import reset_event_service

        reset_event_service()
    except Exception as exc:  # noqa: BLE001
        logger.debug("reset_dependencies_warning", error=str(exc))


def get_active_settings(request: Request) -> Settings:
    """Retrieves current application settings, preferring app state if configured."""
    if hasattr(request.app.state, "settings") and request.app.state.settings is not None:
        return request.app.state.settings
    return get_settings()


def get_repository() -> IJobRepository:
    """Dependency provider for the durable Job Repository."""
    global _repository
    if _repository is None:
        settings = get_settings()
        _repository = SqliteJobRepository(db_url=settings.database_url)
    return _repository


def get_queue() -> ITaskQueue:
    """Dependency provider for the Redis Task Queue."""
    global _queue
    if _queue is None:
        settings = get_settings()
        _queue = RedisTaskQueue(redis_url=settings.redis_url)
    return _queue


async def verify_api_key(
    x_api_key: Annotated[str | None, Header(alias="X-API-Key")] = None,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    settings: Annotated[Settings, Depends(get_active_settings)] = None,
) -> bool:
    """Validates API Key using constant-time hash comparison.

    Accepts key via X-API-Key header or Bearer token Authorization header.
    When api_key_enabled=False (default in dev), allows requests without authentication.
    """
    if not settings.api_key_enabled:
        return True

    provided_key: str | None = None
    if x_api_key:
        provided_key = x_api_key.strip()
    elif authorization and authorization.lower().startswith("bearer "):
        provided_key = authorization[7:].strip()

    if not provided_key:
        logger.warning("api_key_missing_on_protected_endpoint")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "UNAUTHORIZED",
                    "message": "API key required. Provide via X-API-Key header.",
                }
            },
            headers={"WWW-Authenticate": "ApiKey"},
        )

    # Compute SHA-256 hash of provided key
    provided_hash = hashlib.sha256(provided_key.encode("utf-8")).hexdigest()

    # Collect valid hashes
    valid_hashes: list[str] = list(settings.api_keys_hashed)
    if settings.api_key:
        valid_hashes.append(hashlib.sha256(settings.api_key.encode("utf-8")).hexdigest())

    # Constant-time comparison against all configured authorized hashes
    matched = any(
        hmac.compare_digest(provided_hash, expected_hash) for expected_hash in valid_hashes
    )

    if not matched:
        logger.warning("invalid_api_key_attempt")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "UNAUTHORIZED", "message": "Invalid or expired API key."}},
            headers={"WWW-Authenticate": "ApiKey"},
        )

    return True
