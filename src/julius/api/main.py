"""FastAPI ASGI Application for Julius.

Provides versioned REST API endpoints, real-time Server-Sent Events telemetry,
multipart streaming video uploads, authentication, and Prometheus metrics.
"""

import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from julius import __version__
from julius.api.middleware import RateLimiterMiddleware, RequestLoggingMiddleware
from julius.api.routes import (
    admin_credits_router,
    auth_router,
    credits_router,
    events_router,
    health_router,
    jobs_router,
    metrics_router,
    payments_router,
)
from julius.config.settings import Settings, get_settings
from julius.core.logging import get_logger
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository

logger = get_logger("julius.api")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Manages application startup initialization and graceful resource shutdown."""
    import julius.api.dependencies as deps

    settings = getattr(app.state, "settings", None) or get_settings()
    logger.info(
        "api_service_starting",
        version=__version__,
        env=settings.environment,
        db_url=settings.database_url,
    )

    created_repo = False
    created_queue = False

    # Initialize persistence repository & ensure tables exist
    if deps._repository is None:
        repo = SqliteJobRepository(db_url=settings.database_url)
        deps._repository = repo
        created_repo = True
    await deps._repository.init_db()

    # Reconcile any stale/orphaned jobs left from previous interrupted server runs
    if hasattr(deps._repository, "reconcile_stale_jobs"):
        try:
            reconciled = await deps._repository.reconcile_stale_jobs(max_age_hours=2.0)
            if reconciled > 0:
                logger.info("reconciled_stale_jobs_on_startup", count=reconciled)
        except Exception as exc:  # noqa: BLE001
            logger.warning("stale_job_reconciliation_warning", error=str(exc))

    # Initialize queue connection & ensure consumer group exists if not already injected
    if deps._queue is None:
        queue = RedisTaskQueue(redis_url=settings.redis_url)
        try:
            await queue.ensure_group_exists()
        except Exception as exc:  # noqa: BLE001
            logger.warning("redis_init_warning", error=str(exc))
        deps._queue = queue
        created_queue = True

    # Background hourly task to auto-purge clips older than 24h and reconcile stale jobs
    async def _hourly_cleanup_loop():
        while True:
            try:
                await asyncio.sleep(3600)
                if deps._repository and hasattr(deps._repository, "reconcile_stale_jobs"):
                    await deps._repository.reconcile_stale_jobs(max_age_hours=2.0)
                if deps._repository and hasattr(deps._repository, "purge_expired_clips"):
                    purged_ids = await deps._repository.purge_expired_clips(max_age_hours=24.0)
                    if purged_ids:
                        is_cloud_storage = (
                            getattr(settings, "storage_backend", "local") == "s3"
                            or bool(getattr(settings, "s3_endpoint_url", None) and getattr(settings, "s3_access_key_id", None))
                        )
                        if is_cloud_storage:
                            from julius.infrastructure.storage.s3_storage import S3StorageAdapter
                            s3 = S3StorageAdapter(settings)
                            for jid in purged_ids:
                                s3.delete_job_assets(jid)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.warning("hourly_cleanup_error", error=str(e))

    cleanup_task = asyncio.create_task(_hourly_cleanup_loop())

    yield

    if cleanup_task and not cleanup_task.done():
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass

    # Clean shutdown
    logger.info("api_service_shutting_down")
    if created_queue and deps._queue is not None:
        await deps._queue.close()
        deps._queue = None
    if created_repo and deps._repository is not None:
        await deps._repository.close()
        deps._repository = None
        deps._billing_repository = None
        deps._credit_service = None


def create_app(settings: Settings | None = None) -> FastAPI:
    """Factory creating and configuring the Julius FastAPI ASGI application."""
    active_settings = settings or get_settings()

    app = FastAPI(
        title="Julius AI Video Automation API",
        description="Autonomous AI-Powered Video Ingestion, Multilingual Transcription, Viral Clip Extraction, and Vertical Video Rendering Platform.",
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = active_settings

    # 1. CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o for o in active_settings.cors_origins if o != "*"],
        allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|.*\.vercel\.app|.*\.trycloudflare\.com|.*\.ngrok-free\.app|.*\.ngrok-free\.dev|.*\.ngrok\.app|.*\.ngrok\.io)(:\d+)?$",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["Content-Length", "Accept-Ranges", "Content-Disposition", "Content-Range"],
    )

    # 2. Rate Limiter Middleware
    app.add_middleware(
        RateLimiterMiddleware,
        requests_per_minute=active_settings.rate_limit_requests_per_minute,
    )

    # 3. Request Tracing & Structured Logging Middleware
    app.add_middleware(RequestLoggingMiddleware)

    # 4. Global Exception Handlers for Uniform Error Envelope
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        detail = exc.detail
        if isinstance(detail, dict) and "error" in detail:
            payload = detail
        else:
            payload = {
                "error": {
                    "code": f"HTTP_{exc.status_code}",
                    "message": str(detail),
                }
            }
        return JSONResponse(
            status_code=exc.status_code,
            content=payload,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "Request validation failed.",
                    "details": exc.errors(),
                }
            },
        )

    # 5. Include Versioned v1 Routers
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(jobs_router, prefix="/api/v1")
    app.include_router(credits_router, prefix="/api/v1")
    app.include_router(payments_router, prefix="/api/v1")
    app.include_router(admin_credits_router, prefix="/api/v1")
    app.include_router(events_router, prefix="/api/v1")
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(metrics_router, prefix="/api/v1")

    # Root-level observability aliases for convenience
    app.include_router(health_router, prefix="")
    app.include_router(metrics_router, prefix="")

    return app


# Module-level default application instance
app = create_app()
