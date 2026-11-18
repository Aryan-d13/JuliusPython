"""Job management REST routes."""

from pathlib import Path
from typing import Annotated
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import FileResponse

from julius.api.dependencies import (
    get_credit_service,
    get_current_user,
    get_queue,
    get_repository,
    verify_api_key,
)
from julius.api.routes.events import get_event_service
from julius.api.schemas.jobs import (
    JobListResponse,
    JobResponse,
    JobResultsResponse,
    JobSubmitUrlRequest,
    LibraryClipResponse,
)
from julius.api.services.event_service import EventService
from julius.api.services.upload_service import VideoUploadService
from julius.core.security import SSRFProtectionError, validate_remote_url
from julius.domain.interfaces.queue import ITaskQueue
from julius.domain.interfaces.repository import IJobRepository
from julius.domain.models.job import JobEntity, JobStatus
from julius.domain.models.user import UserEntity
from julius.domain.services.credit_service import CreditService, InsufficientCreditsError

router = APIRouter(prefix="/jobs", tags=["Jobs"])


def _check_job_access(job: JobEntity, current_user: UserEntity) -> None:
    """Verifies that the requesting user owns the job; raises 404 otherwise."""
    if job.user_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": f"Job {job.id} not found."}},
        )


def get_upload_service(request: Request) -> VideoUploadService:
    settings = getattr(request.app.state, "settings", None)
    return VideoUploadService(settings=settings)


@router.post(
    "",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a video job via URL or multipart upload",
)
async def submit_job(
    request: Request,
    repo: Annotated[IJobRepository, Depends(get_repository)],
    queue: Annotated[ITaskQueue, Depends(get_queue)],
    upload_service: Annotated[VideoUploadService, Depends(get_upload_service)],
    _auth: Annotated[bool, Depends(verify_api_key)],
    event_service: Annotated[EventService, Depends(get_event_service)],
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    credit_service: Annotated[CreditService, Depends(get_credit_service)],
) -> JobResponse:
    """Submits a new video processing job from a remote URL or direct file upload."""
    content_type = request.headers.get("content-type", "").lower()
    owner_id = current_user.id

    if "multipart/form-data" in content_type or "application/x-www-form-urlencoded" in content_type:
        form = await request.form()
        uploaded_file = form.get("file")
        source_url = form.get("source_url")
        custom_id = form.get("custom_job_id") or form.get("job_id")
        priority = int(form.get("priority", 0))

        if hasattr(uploaded_file, "filename") and uploaded_file.filename:
            job_id, local_path = await upload_service.save_upload_stream(
                upload_file=uploaded_file,
                custom_job_id=str(custom_id) if custom_id else None,
            )
            job = JobEntity(
                id=job_id,
                user_id=owner_id,
                local_source_path=str(local_path),
                status=JobStatus.PENDING,
                current_stage="Waiting for available worker...",
            )
        elif source_url:
            settings = getattr(request.app.state, "settings", None)
            allow_private = settings.allow_private_urls if settings else False
            try:
                valid_url = validate_remote_url(str(source_url), allow_private=allow_private)
            except SSRFProtectionError as err:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={"error": {"code": "SSRF_VIOLATION", "message": str(err)}},
                ) from err
            job_id = str(custom_id) if custom_id else f"job-{uuid4().hex[:12]}"
            job = JobEntity(
                id=job_id,
                user_id=owner_id,
                source_url=valid_url,
                status=JobStatus.PENDING,
                current_stage="Waiting for available worker...",
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={
                    "error": {
                        "code": "INVALID_REQUEST",
                        "message": "Provide either 'file' upload or 'source_url' parameter.",
                    }
                },
            )
    else:
        # JSON Payload
        try:
            body = await request.json()
            payload = JobSubmitUrlRequest.model_validate(body)
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "INVALID_JSON", "message": str(exc)}},
            ) from exc

        settings = getattr(request.app.state, "settings", None)
        allow_private = settings.allow_private_urls if settings else False
        try:
            valid_url = validate_remote_url(payload.source_url, allow_private=allow_private)
        except SSRFProtectionError as err:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail={"error": {"code": "SSRF_VIOLATION", "message": str(err)}},
            ) from err

        job_id = payload.custom_job_id or f"job-{uuid4().hex[:12]}"
        priority = payload.priority
        job = JobEntity(
            id=job_id,
            user_id=owner_id,
            source_url=valid_url,
            video_language=payload.video_language,
            target_clip_count=payload.target_clip_count,
            min_clip_duration=payload.min_clip_duration,
            max_clip_duration=payload.max_clip_duration,
            copy_language=payload.copy_language,
            status=JobStatus.PENDING,
            current_stage="Waiting for available worker...",
        )

    # Phase 1: Two-Phase Credit Reservation (10 credits per target clip)
    try:
        await credit_service.reserve_credits(
            user_id=owner_id,
            job_id=job.id,
            target_clip_count=job.target_clip_count,
        )
    except InsufficientCreditsError as exc:
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={
                "error": {
                    "code": "INSUFFICIENT_CREDITS",
                    "message": str(exc),
                    "required": exc.required,
                    "available": exc.available,
                }
            },
        ) from exc

    # Persist and enqueue (safely rolling back credit hold if dispatch fails)
    try:
        created_job = await repo.create(job)
        if hasattr(queue, "enqueue_stage_job"):
            target_stage = "transcribe" if job.local_source_path else "download"
            await queue.enqueue_stage_job(target_stage, job_id=created_job.id, priority=priority)
        else:
            await queue.enqueue_job(job_id=created_job.id, priority=priority)
    except Exception:
        await credit_service.release_all_reserved(job.id, reason="Job persistence or enqueue failure")
        raise

    await event_service.publish_event(
        job_id=created_job.id,
        event_type="ENQUEUED",
        status=created_job.status.value,
        current_stage="Waiting for available worker...",
        stage_progress=0.0,
    )

    return JobResponse.from_entity(created_job)


@router.post(
    "/upload",
    response_model=JobResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Direct multipart video upload",
)
async def upload_job(
    file: Annotated[UploadFile, File(description="Source video file (.mp4, .mov, .mkv, .webm)")],
    repo: Annotated[IJobRepository, Depends(get_repository)],
    queue: Annotated[ITaskQueue, Depends(get_queue)],
    upload_service: Annotated[VideoUploadService, Depends(get_upload_service)],
    _auth: Annotated[bool, Depends(verify_api_key)],
    event_service: Annotated[EventService, Depends(get_event_service)],
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    credit_service: Annotated[CreditService, Depends(get_credit_service)],
    custom_job_id: Annotated[str | None, Form()] = None,
    priority: Annotated[int, Form()] = 0,
    video_language: Annotated[str, Form()] = "auto",
    target_clip_count: Annotated[int, Form()] = 3,
    min_clip_duration: Annotated[float, Form()] = 30.0,
    max_clip_duration: Annotated[float, Form()] = 60.0,
    copy_language: Annotated[str, Form()] = "en",
) -> JobResponse:
    """Streams a video file upload to disk, records a new job entity, and dispatches to queue."""
    job_id, local_path = await upload_service.save_upload_stream(
        upload_file=file,
        custom_job_id=custom_job_id,
    )
    job = JobEntity(
        id=job_id,
        user_id=current_user.id,
        local_source_path=str(local_path),
        video_language=video_language,
        target_clip_count=target_clip_count,
        min_clip_duration=min_clip_duration,
        max_clip_duration=max_clip_duration,
        copy_language=copy_language,
        status=JobStatus.PENDING,
        current_stage="Waiting for available worker...",
    )

    try:
        await credit_service.reserve_credits(
            user_id=current_user.id,
            job_id=job.id,
            target_clip_count=job.target_clip_count,
        )
    except InsufficientCreditsError as exc:
        local_path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_402_PAYMENT_REQUIRED,
            detail={
                "error": {
                    "code": "INSUFFICIENT_CREDITS",
                    "message": str(exc),
                    "required": exc.required,
                    "available": exc.available,
                }
            },
        ) from exc

    try:
        created_job = await repo.create(job)
        if hasattr(queue, "enqueue_stage_job"):
            await queue.enqueue_stage_job("transcribe", job_id=created_job.id, priority=priority)
        else:
            await queue.enqueue_job(job_id=created_job.id, priority=priority)
    except Exception:
        await credit_service.release_all_reserved(job.id, reason="Job persistence or enqueue failure")
        raise

    await event_service.publish_event(
        job_id=created_job.id,
        event_type="ENQUEUED",
        status=created_job.status.value,
        current_stage="Waiting for available worker...",
        stage_progress=0.0,
    )
    return JobResponse.from_entity(created_job)


@router.get(
    "",
    response_model=JobListResponse,
    summary="List and filter jobs with pagination",
)
async def list_jobs(
    repo: Annotated[IJobRepository, Depends(get_repository)],
    _auth: Annotated[bool, Depends(verify_api_key)],
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    status_filter: Annotated[
        str | None, Query(alias="status", description="Filter by status")
    ] = None,
    limit: Annotated[int, Query(ge=1, le=200, description="Page limit")] = 50,
    offset: Annotated[int, Query(ge=0, description="Page offset")] = 0,
) -> JobListResponse:
    """Retrieves paginated video processing jobs strictly scoped to the requesting user."""
    parsed_status: JobStatus | None = None
    if status_filter:
        status_key = status_filter.upper()
        if status_key in JobStatus.__members__:
            parsed_status = JobStatus[status_key]
        else:
            try:
                parsed_status = JobStatus(status_key)
            except ValueError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail={
                        "error": {
                            "code": "INVALID_STATUS",
                            "message": f"Invalid status: '{status_filter}'. Allowed: {[s.value for s in JobStatus]}",
                        }
                    },
                )

    # Auto-reconcile abandoned jobs inactive for >2 hours (prevents premature cancellation of long-form audio transcription)
    if hasattr(repo, "reconcile_stale_jobs"):
        try:
            await repo.reconcile_stale_jobs(max_age_hours=2.0)
        except Exception:
            pass

    # Auto-purge clips older than 24 hours from Cloudflare R2 and DB
    if hasattr(repo, "purge_expired_clips"):
        try:
            purged = await repo.purge_expired_clips(max_age_hours=24.0)
            if purged:
                s3_settings = get_settings()
                is_cloud_storage = (
                    getattr(s3_settings, "storage_backend", "local") == "s3"
                    or bool(getattr(s3_settings, "s3_endpoint_url", None) and getattr(s3_settings, "s3_access_key_id", None))
                )
                if is_cloud_storage:
                    from julius.infrastructure.storage.s3_storage import S3StorageAdapter
                    s3 = S3StorageAdapter(s3_settings)
                    for jid in purged:
                        s3.delete_job_assets(jid)
        except Exception:
            pass

    jobs = await repo.list_jobs(
        status=parsed_status, user_id=current_user.id, limit=limit, offset=offset
    )
    total_count = await repo.count_jobs(status=parsed_status, user_id=current_user.id)

    return JobListResponse(
        items=[JobResponse.from_entity(j) for j in jobs],
        total=total_count,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/clips",
    response_model=list[LibraryClipResponse],
    summary="List all rendered clips across completed jobs for library",
)
async def list_library_clips(
    repo: Annotated[IJobRepository, Depends(get_repository)],
    _auth: Annotated[bool, Depends(verify_api_key)],
    current_user: Annotated[UserEntity, Depends(get_current_user)],
) -> list[LibraryClipResponse]:
    """Retrieves all rendered clips from completed jobs strictly owned by the requesting user."""
    jobs = await repo.list_jobs(
        status=JobStatus.COMPLETED, user_id=current_user.id, limit=200, offset=0
    )

    clips_list: list[LibraryClipResponse] = []
    for job in jobs:
        if not job.rendered_clips:
            continue

        cand_map: dict[str, dict[str, Any]] = {}
        for cand in job.clip_candidates:
            cid = cand.get("clip_id") or cand.get("id")
            if cid:
                cand_map[str(cid)] = cand

        meta = job.media_metadata or {}
        job_title = meta.get("title") or job.source_url or job.id
        created_str = (
            job.created_at.isoformat()
            if hasattr(job.created_at, "isoformat")
            else str(job.created_at)
        )

        for rc in job.rendered_clips:
            clip_id = rc.get("clip_id")
            if not clip_id:
                continue
            cand_info = cand_map.get(str(clip_id), {})

            clips_list.append(
                LibraryClipResponse(
                    clip_id=str(clip_id),
                    job_id=job.id,
                    job_title=job_title,
                    job_created_at=created_str,
                    job_url=job.source_url,
                    video_language=job.video_language,
                    copy_language=job.copy_language,
                    duration=float(rc.get("duration", cand_info.get("duration", 30.0))),
                    aspect_ratio=str(rc.get("aspect_ratio", "9:16")),
                    thumbnail_url=f"/api/jobs/{job.id}/clips/{clip_id}/thumbnail",
                    video_url=f"/api/jobs/{job.id}/clips/{clip_id}/video",
                    hook=cand_info.get("hook") or cand_info.get("title") or rc.get("hook"),
                    pov_en=cand_info.get("pov_en") or rc.get("pov_en"),
                    pov_hi=cand_info.get("pov_hi") or rc.get("pov_hi"),
                    virality_score=cand_info.get("virality_score") or rc.get("virality_score"),
                    summary=cand_info.get("summary") or rc.get("summary"),
                )
            )

    return clips_list


@router.get(
    "/{job_id}",
    response_model=JobResponse,
    summary="Get job status and progress telemetry",
)
async def get_job(
    job_id: str,
    repo: Annotated[IJobRepository, Depends(get_repository)],
    _auth: Annotated[bool, Depends(verify_api_key)],
    current_user: Annotated[UserEntity, Depends(get_current_user)],
) -> JobResponse:
    """Retrieves metadata, stage progress, and error details for a specific job."""
    job = await repo.get_by_id(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": f"Job {job_id} not found."}},
        )
    _check_job_access(job, current_user)
    return JobResponse.from_entity(job)


@router.post(
    "/{job_id}/cancel",
    response_model=JobResponse,
    summary="Request job cancellation",
)
async def cancel_job(
    job_id: str,
    repo: Annotated[IJobRepository, Depends(get_repository)],
    _auth: Annotated[bool, Depends(verify_api_key)],
    event_service: Annotated[EventService, Depends(get_event_service)],
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    credit_service: Annotated[CreditService, Depends(get_credit_service)],
) -> JobResponse:
    """Signals cancellation to active or queued pipeline job and releases held credits."""
    job = await repo.get_by_id(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": f"Job {job_id} not found."}},
        )
    _check_job_access(job, current_user)

    if job.status.is_terminal:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "TERMINAL_STATE",
                    "message": f"Cannot cancel job in terminal status {job.status.value}.",
                }
            },
        )

    job.request_cancellation()
    if not job.status.is_terminal:
        job.transition_to(JobStatus.CANCELLED, stage="Cancelled by operator")
    updated = await repo.update(job)

    # Release any reserved credits held for this job back to the user's available balance
    await credit_service.release_all_reserved(
        job_id=job.id,
        reason="Job cancelled by operator",
    )

    await event_service.publish_event(
        job_id=updated.id,
        event_type="CANCELLED",
        status=updated.status.value,
        current_stage="Cancelled by operator",
    )
    return JobResponse.from_entity(updated)


@router.post(
    "/{job_id}/retry",
    response_model=JobResponse,
    summary="Retry a failed job",
)
async def retry_job(
    job_id: str,
    repo: Annotated[IJobRepository, Depends(get_repository)],
    queue: Annotated[ITaskQueue, Depends(get_queue)],
    _auth: Annotated[bool, Depends(verify_api_key)],
    event_service: Annotated[EventService, Depends(get_event_service)],
    current_user: Annotated[UserEntity, Depends(get_current_user)],
) -> JobResponse:
    """Resets a failed job to QUEUED state and re-enqueues into the background processing stream."""
    job = await repo.get_by_id(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": f"Job {job_id} not found."}},
        )
    _check_job_access(job, current_user)

    try:
        job.reset_for_retry()
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"error": {"code": "INVALID_RETRY", "message": str(exc)}},
        ) from exc

    updated = await repo.update(job)
    if hasattr(queue, "enqueue_stage_job"):
        target_stage = "transcribe" if updated.local_source_path else "download"
        await queue.enqueue_stage_job(
            target_stage, job_id=updated.id, priority=0, retry_count=updated.retry_count
        )
    else:
        await queue.enqueue_job(job_id=updated.id, priority=0, retry_count=updated.retry_count)
    await event_service.publish_event(
        job_id=updated.id,
        event_type="REQUEUED",
        status=updated.status.value,
        current_stage="QUEUED_FOR_RETRY",
    )
    return JobResponse.from_entity(updated)


@router.get(
    "/{job_id}/results",
    response_model=JobResultsResponse,
    summary="Retrieve extracted clip proposals and rendered artifacts",
)
async def get_job_results(
    job_id: str,
    repo: Annotated[IJobRepository, Depends(get_repository)],
    _auth: Annotated[bool, Depends(verify_api_key)],
    current_user: Annotated[UserEntity, Depends(get_current_user)],
) -> JobResultsResponse:
    """Retrieves candidates, virality rankings, and output MP4 files for a completed job."""
    job = await repo.get_by_id(job_id)
    if job is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "NOT_FOUND", "message": f"Job {job_id} not found."}},
        )
    _check_job_access(job, current_user)

    cand_map = {str(c.get("clip_id") or c.get("id")): c for c in job.clip_candidates}
    enriched_rendered: list[dict[str, Any]] = []
    for rc in job.rendered_clips:
        item = dict(rc)
        cid = str(rc.get("clip_id"))
        if cid in cand_map:
            c = cand_map[cid]
            item.setdefault("hook", c.get("hook") or c.get("title"))
            item.setdefault("pov_en", c.get("pov_en"))
            item.setdefault("pov_hi", c.get("pov_hi"))
            item.setdefault("virality_score", c.get("virality_score"))
            item.setdefault("summary", c.get("summary"))
        enriched_rendered.append(item)

    return JobResultsResponse(
        job_id=job.id,
        status=job.status.value,
        candidates=job.clip_candidates,
        rendered_clips=enriched_rendered,
        clips=job.clips,
    )


@router.api_route(
    "/{job_id}/clips/{clip_id}/video",
    methods=["GET", "HEAD"],
    summary="Stream rendered 9:16 vertical MP4 video",
)
async def stream_clip_video(
    job_id: str,
    clip_id: str,
    repo: Annotated[IJobRepository, Depends(get_repository)],
    _auth: Annotated[bool, Depends(verify_api_key)],
    current_user: Annotated[UserEntity, Depends(get_current_user)],
    download: bool = False,
) -> FileResponse:
    """Streams the rendered MP4 video file for browser playback or download."""
    job = await repo.get_by_id(job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    _check_job_access(job, current_user)

    target_video: str | None = None
    target_url: str | None = None
    target_clip: dict[str, Any] | None = None
    for clip in job.rendered_clips:
        if clip.get("clip_id") == clip_id:
            target_clip = clip
            target_video = clip.get("video_path")
            target_url = clip.get("video_url")
            break

    if target_clip and target_clip.get("expired"):
        raise HTTPException(
            status_code=status.HTTP_410_GONE,
            detail={
                "error": {
                    "code": "CLIP_EXPIRED",
                    "message": "This clip has expired after 24 hours and was automatically purged.",
                }
            },
        )

    # If Cloudflare R2 / S3 URL is present, redirect directly to CDN stream
    if target_url:
        from fastapi.responses import RedirectResponse
        return RedirectResponse(
            url=target_url,
            status_code=status.HTTP_307_TEMPORARY_REDIRECT,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
                "Access-Control-Allow-Headers": "*",
            },
        )

    if not target_video or not Path(target_video).exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "CLIP_NOT_FOUND",
                    "message": f"Video for clip {clip_id} not found.",
                }
            },
        )

    disposition = "attachment" if download else "inline"
    return FileResponse(
        path=target_video,
        media_type="video/mp4",
        filename=f"{clip_id}.mp4",
        content_disposition_type=disposition,
        headers={
            "Accept-Ranges": "bytes",
            "Cache-Control": "public, max-age=604800, immutable",
            "Content-Disposition": f'{disposition}; filename="{clip_id}.mp4"',
        },
    )


@router.api_route(
    "/{job_id}/clips/{clip_id}/thumbnail",
    methods=["GET", "HEAD"],
    summary="Retrieve WebP thumbnail image",
)
async def stream_clip_thumbnail(
    job_id: str,
    clip_id: str,
    repo: Annotated[IJobRepository, Depends(get_repository)],
    _auth: Annotated[bool, Depends(verify_api_key)],
    current_user: Annotated[UserEntity, Depends(get_current_user)],
) -> FileResponse:
    """Retrieves the WebP thumbnail cover image for a rendered clip."""
    job = await repo.get_by_id(job_id)
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Job not found")
    _check_job_access(job, current_user)

    target_thumb: str | None = None
    target_url: str | None = None
    for clip in job.rendered_clips:
        if clip.get("clip_id") == clip_id:
            target_thumb = clip.get("thumbnail_path")
            target_url = clip.get("thumbnail_url")
            break

    # If Cloudflare R2 / S3 URL is present, redirect directly to CDN thumbnail
    if target_url:
        from fastapi.responses import RedirectResponse
        return RedirectResponse(
            url=target_url,
            status_code=status.HTTP_307_TEMPORARY_REDIRECT,
            headers={
                "Access-Control-Allow-Origin": "*",
                "Access-Control-Allow-Methods": "GET, HEAD, OPTIONS",
                "Access-Control-Allow-Headers": "*",
            },
        )

    if not target_thumb or not Path(target_thumb).exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={
                "error": {
                    "code": "THUMBNAIL_NOT_FOUND",
                    "message": f"Thumbnail for clip {clip_id} not found.",
                }
            },
        )

    return FileResponse(
        path=target_thumb,
        media_type="image/webp",
        filename=f"{clip_id}.webp",
        content_disposition_type="inline",
        headers={
            "Cache-Control": "public, max-age=604800, immutable",
        },
    )
