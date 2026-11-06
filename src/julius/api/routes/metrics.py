"""Lightweight Prometheus-compatible metrics endpoint."""

from typing import Annotated

from fastapi import APIRouter, Depends
from fastapi.responses import PlainTextResponse

from julius.api.dependencies import get_queue, get_repository
from julius.domain.interfaces.queue import ITaskQueue
from julius.domain.interfaces.repository import IJobRepository
from julius.domain.models.job import JobStatus
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteJobRepository

router = APIRouter(tags=["Metrics"])


@router.get(
    "/metrics",
    response_class=PlainTextResponse,
    summary="Prometheus-formatted telemetry metrics",
)
async def get_prometheus_metrics(
    repo: Annotated[IJobRepository, Depends(get_repository)],
    queue: Annotated[ITaskQueue, Depends(get_queue)],
) -> PlainTextResponse:
    """Emits Prometheus gauge metrics covering job statuses, queue depths, and worker counts."""
    lines: list[str] = [
        "# HELP julius_jobs_total Total video jobs by lifecycle status",
        "# TYPE julius_jobs_total gauge",
    ]

    # Query counts for all standard statuses
    if isinstance(repo, SqliteJobRepository):
        for status_enum in (
            JobStatus.QUEUED,
            JobStatus.DOWNLOADING,
            JobStatus.PREPARING_AUDIO,
            JobStatus.TRANSCRIBING,
            JobStatus.ANALYZING,
            JobStatus.RENDERING,
            JobStatus.COMPLETED,
            JobStatus.FAILED,
            JobStatus.CANCELLED,
        ):
            count = await repo.count_jobs(status=status_enum)
            lines.append(f'julius_jobs_total{{status="{status_enum.value}"}} {count}')

    lines.append("")
    lines.append("# HELP julius_queue_tasks_total Number of unconsumed tasks in Redis stream")
    lines.append("# TYPE julius_queue_tasks_total gauge")

    lines.append("# HELP julius_queue_pending_tasks_total Number of in-flight unacknowledged tasks")
    lines.append("# TYPE julius_queue_pending_tasks_total gauge")

    lines.append("# HELP julius_queue_dead_letter_total Total tasks routed to dead-letter queue")
    lines.append("# TYPE julius_queue_dead_letter_total gauge")

    lines.append("# HELP julius_active_workers_total Number of active workers reporting heartbeats")
    lines.append("# TYPE julius_active_workers_total gauge")

    if isinstance(queue, RedisTaskQueue):
        try:
            health = await queue.get_queue_health()
            lines.append(f"julius_queue_tasks_total {health['stream_length']}")
            lines.append(f"julius_queue_pending_tasks_total {health['pending_count']}")
            lines.append(f"julius_queue_dead_letter_total {health['dlq_length']}")
            lines.append(f"julius_active_workers_total {health['active_worker_count']}")
        except Exception:  # noqa: BLE001
            lines.append("julius_queue_tasks_total 0")
            lines.append("julius_queue_pending_tasks_total 0")
            lines.append("julius_queue_dead_letter_total 0")
            lines.append("julius_active_workers_total 0")

    output_text = "\n".join(lines) + "\n"
    return PlainTextResponse(output_text, media_type="text/plain; version=0.0.4; charset=utf-8")
