"""System and Task Queue Health Endpoints."""

from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from julius import __version__
from julius.api.dependencies import get_queue, get_repository
from julius.api.schemas.common import HealthResponse, QueueHealthResponse
from julius.config.settings import Settings, get_settings
from julius.domain.interfaces.queue import ITaskQueue
from julius.domain.interfaces.repository import IJobRepository
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository

router = APIRouter(prefix="/health", tags=["Health"])


@router.get(
    "",
    response_model=HealthResponse,
    summary="Application operational health check",
)
async def get_health(
    settings: Annotated[Settings, Depends(get_settings)],
    repo: Annotated[IJobRepository, Depends(get_repository)],
) -> HealthResponse:
    """Verifies service uptime, configuration, and database connectivity."""
    db_status = "connected"
    try:
        if isinstance(repo, SqliteJobRepository):
            await repo.count_jobs()
    except Exception:  # noqa: BLE001
        db_status = "unhealthy"

    overall_status = "ok" if db_status == "connected" else "degraded"

    return HealthResponse(
        status=overall_status,
        app_name=settings.app_name,
        version=__version__,
        environment=settings.environment,
        timestamp=datetime.now(UTC),
        database=db_status,
    )


@router.get(
    "/queue",
    response_model=QueueHealthResponse,
    summary="Redis task queue and worker heartbeat telemetry",
)
async def get_queue_health(
    queue: Annotated[ITaskQueue, Depends(get_queue)],
) -> QueueHealthResponse:
    """Retrieves Redis stream length, unacknowledged pending tasks, DLQ count, and worker nodes."""
    if not isinstance(queue, RedisTaskQueue):
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail={
                "error": {
                    "code": "UNSUPPORTED_QUEUE",
                    "message": "Queue does not support telemetry inspection.",
                }
            },
        )

    health_info = await queue.get_queue_health()

    return QueueHealthResponse(
        status="ok",
        stream_key=health_info["stream_key"],
        group_name=health_info["group_name"],
        queued_tasks=health_info["stream_length"],
        pending_tasks=health_info["pending_count"],
        dead_letter_count=health_info["dlq_length"],
        active_workers=health_info["active_worker_count"],
    )
