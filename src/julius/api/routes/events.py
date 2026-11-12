"""Server-Sent Events (SSE) telemetry route."""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Path, Query, status
from fastapi.responses import StreamingResponse

from julius.api.dependencies import get_current_user, get_repository
from julius.api.services.event_service import EventService
from julius.config.settings import Settings, get_settings
from julius.domain.interfaces.repository import IJobRepository
from julius.domain.models.user import UserEntity

router = APIRouter(tags=["Events"])

_event_service: EventService | None = None


def reset_event_service() -> None:
    """Resets global event service singleton."""
    global _event_service
    _event_service = None


def get_event_service(settings: Annotated[Settings, Depends(get_settings)]) -> EventService:
    global _event_service
    if _event_service is None:
        _event_service = EventService(settings=settings)
    return _event_service


@router.get(
    "/jobs/{job_id}/events",
    summary="Subscribe to real-time job execution telemetry stream",
    response_description="Server-Sent Events text/event-stream",
)
async def stream_job_events(
    job_id: Annotated[str, Path(description="Target job identifier")],
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
    last_event_id_query: Annotated[str | None, Query(alias="last_event_id")] = None,
    repository: Annotated[IJobRepository, Depends(get_repository)] = None,
    event_service: Annotated[EventService, Depends(get_event_service)] = None,
) -> StreamingResponse:
    """Streams live job status changes, stage progress, and terminal events via Server-Sent Events."""
    # Verify job existence and tenant ownership before opening stream
    existing = await repository.get_by_id(job_id)
    if existing is None or existing.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": f"Job {job_id} not found."}},
        )

    effective_last_event_id = last_event_id or last_event_id_query

    generator = event_service.subscribe_sse_stream(
        job_id=job_id,
        repository=repository,
        last_event_id=effective_last_event_id,
    )

    return StreamingResponse(
        generator,
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
