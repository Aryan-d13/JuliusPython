"""FastAPI dependencies for security, repository, and task queue injection."""

import hashlib
import hmac
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status

from julius.config.settings import Settings, get_settings
from julius.core.logging import get_logger
from julius.core.security import decode_access_token
from julius.domain.interfaces.billing_repository import IBillingRepository
from julius.domain.interfaces.queue import ITaskQueue
from julius.domain.interfaces.repository import IJobRepository, IUserRepository
from julius.domain.models.user import UserEntity
from julius.domain.services.credit_service import CreditService
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import (
    SqliteBillingRepository,
    SqliteJobRepository,
    SqliteUserRepository,
)

logger = get_logger("julius.api.auth")

# Module-level singletons for application lifecycle
_repository: SqliteJobRepository | None = None
_queue: RedisTaskQueue | None = None
_user_repository: SqliteUserRepository | None = None
_billing_repository: IBillingRepository | None = None
_credit_service: CreditService | None = None


def set_app_dependencies(
    repo: SqliteJobRepository,
    queue: RedisTaskQueue,
    user_repo: SqliteUserRepository | None = None,
    billing_repo: IBillingRepository | None = None,
) -> None:
    """Configures global application dependency singletons."""
    global _repository, _queue, _user_repository, _billing_repository, _credit_service
    _repository = repo
    _queue = queue
    if user_repo is not None:
        _user_repository = user_repo
    elif repo is not None:
        _user_repository = SqliteUserRepository(
            engine=repo._engine,
            session_factory=repo._session_factory,
        )

    if billing_repo is not None:
        _billing_repository = billing_repo
    elif repo is not None:
        _billing_repository = SqliteBillingRepository(
            engine=repo._engine,
            session_factory=repo._session_factory,
        )
    _credit_service = CreditService(billing_repo=_billing_repository)


def reset_app_dependencies() -> None:
    """Resets global dependency singletons (useful for test isolation)."""
    global _repository, _queue, _user_repository, _billing_repository, _credit_service
    _repository = None
    _queue = None
    _user_repository = None
    _billing_repository = None
    _credit_service = None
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


def get_user_repository() -> IUserRepository:
    """Dependency provider for the durable User Repository."""
    global _user_repository, _repository
    if _user_repository is None:
        settings = get_settings()
        if _repository is not None:
            _user_repository = SqliteUserRepository(
                engine=_repository._engine,
                session_factory=_repository._session_factory,
            )
        else:
            _user_repository = SqliteUserRepository(db_url=settings.database_url)
    return _user_repository


def get_queue() -> ITaskQueue:
    """Dependency provider for the Redis Task Queue."""
    global _queue
    if _queue is None:
        settings = get_settings()
        _queue = RedisTaskQueue(redis_url=settings.redis_url)
    return _queue


def get_billing_repository() -> IBillingRepository:
    """Dependency provider for the durable Billing & Credit Repository."""
    global _billing_repository, _repository
    if _billing_repository is None:
        settings = get_settings()
        if _repository is not None:
            _billing_repository = SqliteBillingRepository(
                engine=_repository._engine,
                session_factory=_repository._session_factory,
            )
        else:
            _billing_repository = SqliteBillingRepository(db_url=settings.database_url)
    return _billing_repository


def get_credit_service(
    billing_repo: Annotated[IBillingRepository, Depends(get_billing_repository)],
) -> CreditService:
    """Dependency provider for the Credit Accounting Domain Service."""
    global _credit_service
    if _credit_service is None or _credit_service.repo != billing_repo:
        _credit_service = CreditService(billing_repo=billing_repo)
    return _credit_service


async def get_current_user_optional(
    request: Request,
    authorization: Annotated[str | None, Header(alias="Authorization")] = None,
    user_repo: Annotated[IUserRepository, Depends(get_user_repository)] = None,
    settings: Annotated[Settings, Depends(get_active_settings)] = None,
) -> UserEntity | None:
    """Extracts authenticated user from session cookie or Authorization Bearer header.
    
    Returns None if no token or invalid/expired token.
    """
    token: str | None = None

    # 1. Explicit Authorization Bearer header takes precedence
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    # 2. Fallback to HttpOnly session cookie
    elif settings.session_cookie_name in request.cookies:
        token = request.cookies[settings.session_cookie_name]
    # 3. Fallback to query parameter (for media tags, direct downloads, and SSE events)
    elif "token" in request.query_params:
        token = request.query_params["token"]

    if not token:
        return None

    payload = decode_access_token(
        token=token,
        secret_key=settings.jwt_secret_key,
        algorithms=[settings.jwt_algorithm],
    )
    if not payload or "sub" not in payload:
        return None

    user_id = str(payload["sub"])
    user = await user_repo.get_by_id(user_id)
    if user and user.is_active:
        return user
    return None


async def get_current_user(
    current_user: Annotated[UserEntity | None, Depends(get_current_user_optional)],
) -> UserEntity:
    """Ensures that an authenticated user is present; raises 401 otherwise."""
    if current_user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "UNAUTHORIZED",
                    "message": "Authentication required. Please sign in to access this resource.",
                }
            },
            headers={"WWW-Authenticate": "Bearer"},
        )
    return current_user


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
