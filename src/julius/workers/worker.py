"""Pipeline Job Worker.

Executes end-to-end video processing pipelines asynchronously:
Ingest -> Prepare Audio -> Transcribe -> Analyze -> Render -> Complete.
"""

import asyncio
import shutil
import time
from pathlib import Path
from typing import Any

from julius.api.services.event_service import EventService
from julius.application.use_cases.analyze_transcript import AnalyzeTranscriptUseCase
from julius.application.use_cases.ingest_and_prepare_audio import IngestAndPrepareAudioUseCase
from julius.application.use_cases.render_clip import RenderClipUseCase
from julius.application.use_cases.transcribe_audio import TranscribeAudioUseCase
from julius.config.settings import Settings, get_settings
from julius.core.logging import get_logger
from julius.domain.interfaces.repository import IJobRepository
from julius.domain.models.clip import ClipCandidate
from julius.domain.models.job import JobEntity, JobStatus
from julius.domain.models.transcript import TranscriptEntity
from julius.domain.services.credit_service import CreditService
from julius.infrastructure.queue.redis_queue import RedisTaskQueue

logger = get_logger(__name__)


class JobCancelledException(Exception):
    """Raised internally when job cancellation is detected."""


class JobWorker:
    """Worker instance processing individual jobs through the Julius pipeline."""

    def __init__(
        self,
        worker_id: str,
        queue: RedisTaskQueue,
        repository: IJobRepository,
        ingest_use_case: IngestAndPrepareAudioUseCase | None = None,
        transcribe_use_case: TranscribeAudioUseCase | None = None,
        analyze_use_case: AnalyzeTranscriptUseCase | None = None,
        render_use_case: RenderClipUseCase | None = None,
        gpu_semaphore: asyncio.Semaphore | None = None,
        settings: Settings | None = None,
        cleanup_scratch: bool = False,
        min_idle_recovery_seconds: int = 120,
        event_service: EventService | None = None,
        credit_service: CreditService | None = None,
    ) -> None:
        self.worker_id = worker_id
        self.queue = queue
        self.repository = repository
        self.ingest_use_case = ingest_use_case
        self.transcribe_use_case = transcribe_use_case
        self.analyze_use_case = analyze_use_case
        self.render_use_case = render_use_case
        self.gpu_semaphore = gpu_semaphore or asyncio.Semaphore(1)
        self.settings = settings or get_settings()
        self.cleanup_scratch = cleanup_scratch
        self.min_idle_recovery_seconds = min_idle_recovery_seconds
        self.event_service = event_service
        self.credit_service = credit_service
        if self.credit_service is None and hasattr(self.repository, "_engine") and hasattr(self.repository, "_session_factory"):
            from julius.infrastructure.storage.sqlite_repository import SqliteBillingRepository

            billing_repo = SqliteBillingRepository(
                engine=self.repository._engine,
                session_factory=self.repository._session_factory,
            )
            self.credit_service = CreditService(billing_repo=billing_repo)

    async def _emit_event(
        self,
        job: JobEntity,
        event_type: str = "STATUS_CHANGE",
        data: dict[str, Any] | None = None,
    ) -> None:
        """Publishes progress and lifecycle events to Redis for SSE streaming."""
        if self.event_service is not None:
            try:
                await self.event_service.publish_event(
                    job_id=job.id,
                    event_type=event_type,
                    status=job.status.value,
                    current_stage=job.current_stage,
                    stage_progress=job.stage_progress,
                    data=data,
                )
            except Exception as e:  # noqa: BLE001
                logger.debug("event_emit_error", error=str(e))

    async def _check_cancellation(self, job: JobEntity) -> None:
        """Polls repository to verify whether operator requested job cancellation."""
        current = await self.repository.get_by_id(job.id)
        if current is not None and current.cancellation_requested:
            job.cancellation_requested = True
            raise JobCancelledException(f"Job {job.id} was cancelled by operator")

    async def process_one_job(self, timeout_seconds: int = 5) -> bool:
        """Pulls a single job message from the task queue and processes it through the pipeline.

        Returns:
            True if a message was dequeued and handled (success, failure, or cancelled).
            False if queue was empty on timeout.
        """
        dequeued = await self.queue.dequeue_message(
            timeout_seconds=timeout_seconds,
            min_idle_recovery_seconds=self.min_idle_recovery_seconds,
        )
        if dequeued is None:
            return False

        msg_id, job_id, retry_count = dequeued
        log = logger.bind(worker_id=self.worker_id, job_id=job_id, retry_count=retry_count)
        log.info("worker_picked_up_job", message_id=msg_id)

        # Acquire distributed lease lock to ensure no duplicate concurrent processing
        lease_key = f"job:{job_id}"
        has_lease = await self.queue.acquire_lease(lease_key, ttl_seconds=600)
        if not has_lease:
            log.warning("could_not_acquire_job_lease_skipping")
            return False

        heartbeat_task: asyncio.Task[None] | None = None

        async def _lease_heartbeat_loop():
            while True:
                try:
                    await asyncio.sleep(60)
                    if hasattr(self.queue, "renew_lease"):
                        renewed = await self.queue.renew_lease(lease_key, ttl_seconds=600)
                        if not renewed:
                            log.warning("lease_renewal_lost", lease_key=lease_key)
                    try:
                        cur_job = await self.repository.get_by_id(job_id)
                        if cur_job and not cur_job.status.is_terminal:
                            await self.repository.update(cur_job)
                    except Exception:
                        pass
                except asyncio.CancelledError:
                    break
                except Exception as hb_err:  # noqa: BLE001
                    log.debug("lease_heartbeat_error", error=str(hb_err))

        heartbeat_task = asyncio.create_task(_lease_heartbeat_loop())

        scratch_dir = self.settings.temp_dir / f"job_{job_id}"
        scratch_dir.mkdir(parents=True, exist_ok=True)

        try:
            job = await self.repository.get_by_id(job_id)
            if job is None:
                log.warning("job_not_found_in_repository_dropping")
                await self.queue.ack_job(msg_id)
                return True

            if job.status.is_terminal:
                log.info("job_already_terminal_skipping", status=job.status.value)
                await self.queue.ack_job(msg_id)
                return True

            if job.cancellation_requested:
                job.transition_to(JobStatus.CANCELLED, stage="Cancelled by operator")
                await self.repository.update(job)
                await self.queue.ack_job(msg_id)
                return True

            # Execute pipeline
            await self._execute_pipeline(job=job, scratch_dir=scratch_dir, log=log)

            # Success: acknowledge message and release lease
            await self.queue.ack_job(msg_id)
            log.info("pipeline_completed_successfully")

        except JobCancelledException as e:
            log.info("pipeline_aborted_due_to_cancellation", reason=str(e))
            current = await self.repository.get_by_id(job_id)
            if current and not current.status.is_terminal:
                current.transition_to(JobStatus.CANCELLED, stage="Cancelled by operator")
                await self.repository.update(current)
                await self._emit_event(current, "CANCELLED")
            await self.queue.ack_job(msg_id)

        except Exception as exc:
            log.exception("pipeline_stage_failed", error=str(exc))
            current = await self.repository.get_by_id(job_id)
            max_retries = current.max_retries if current else 3
            if retry_count >= max_retries:
                if current and not current.status.is_terminal:
                    current.mark_failed(
                        error=str(exc),
                        error_details={
                            "error_type": type(exc).__name__,
                            "error_message": str(exc),
                            "worker_id": self.worker_id,
                            "retry_count": retry_count,
                        },
                    )
                    await self.repository.update(current)
                    await self._emit_event(current, "FAILED", {"error": str(exc)})
            else:
                if current and not current.status.is_terminal:
                    current.retry_count = retry_count + 1
                    current.current_stage = f"Retrying pipeline (attempt {retry_count + 1}/{max_retries})..."
                    await self.repository.update(current)

            # Route to retry or dead-letter queue via nack
            await self.queue.nack_job(
                message_id=msg_id,
                job_id=job_id,
                error=str(exc),
                retry_count=retry_count,
                max_retries=max_retries,
            )

        finally:
            if heartbeat_task and not heartbeat_task.done():
                heartbeat_task.cancel()
                try:
                    await heartbeat_task
                except asyncio.CancelledError:
                    pass
            await self.queue.release_lease(lease_key)
            if self.cleanup_scratch and scratch_dir.exists():
                try:
                    shutil.rmtree(scratch_dir, ignore_errors=True)
                except OSError as cleanup_err:
                    log.debug("scratch_cleanup_error", error=str(cleanup_err))

        return True

    async def process_stage_job(self, stage: str, timeout_seconds: int = 5) -> bool:
        """Pulls a job message from a dedicated stage queue and processes it through that stage.

        Returns:
            True if a message was dequeued and handled (success, failure, or cancelled).
            False if queue was empty on timeout.
        """
        dequeued = await self.queue.dequeue_stage_message(
            stage=stage,
            timeout_seconds=timeout_seconds,
            min_idle_recovery_seconds=self.min_idle_recovery_seconds,
        )
        if dequeued is None:
            return False

        msg_id, job_id, retry_count = dequeued
        log = logger.bind(worker_id=self.worker_id, stage=stage, job_id=job_id, retry_count=retry_count)
        log.info("worker_picked_up_stage_job", message_id=msg_id)

        # Acquire distributed lease lock per stage
        lease_key = f"job:{stage}:{job_id}"
        has_lease = await self.queue.acquire_lease(lease_key, ttl_seconds=600)
        if not has_lease:
            log.warning("could_not_acquire_stage_lease_skipping", lease_key=lease_key)
            return False

        heartbeat_task: asyncio.Task[None] | None = None

        async def _lease_heartbeat_loop():
            while True:
                try:
                    await asyncio.sleep(60)
                    if hasattr(self.queue, "renew_lease"):
                        renewed = await self.queue.renew_lease(lease_key, ttl_seconds=600)
                        if not renewed:
                            log.warning("lease_renewal_lost", lease_key=lease_key)
                    try:
                        cur_job = await self.repository.get_by_id(job_id)
                        if cur_job and not cur_job.status.is_terminal:
                            await self.repository.update(cur_job)
                    except Exception:
                        pass
                except asyncio.CancelledError:
                    break
                except Exception as hb_err:  # noqa: BLE001
                    log.debug("lease_heartbeat_error", error=str(hb_err))

        heartbeat_task = asyncio.create_task(_lease_heartbeat_loop())

        scratch_dir = self.settings.temp_dir / f"job_{job_id}"
        scratch_dir.mkdir(parents=True, exist_ok=True)

        try:
            job = await self.repository.get_by_id(job_id)
            if job is None:
                log.warning("job_not_found_in_repository_dropping")
                await self.queue.ack_stage_job(stage, msg_id)
                return True

            if job.status.is_terminal:
                log.info("job_already_terminal_skipping", status=job.status.value)
                await self.queue.ack_stage_job(stage, msg_id)
                return True

            if job.cancellation_requested:
                job.transition_to(JobStatus.CANCELLED, stage="Cancelled by operator")
                await self.repository.update(job)
                await self._emit_event(job, "CANCELLED")
                await self.queue.ack_stage_job(stage, msg_id)
                return True

            # Dispatch to stage handler
            if stage == "download":
                await self._execute_download_stage(job=job, scratch_dir=scratch_dir, log=log)
            elif stage == "transcribe":
                await self._execute_transcribe_stage(job=job, scratch_dir=scratch_dir, log=log)
            elif stage == "analyze":
                await self._execute_analyze_stage(job=job, scratch_dir=scratch_dir, log=log)
            elif stage == "render":
                await self._execute_render_stage(job=job, scratch_dir=scratch_dir, log=log)
            else:
                raise ValueError(f"Unknown pipeline stage: {stage}")

            # Success: acknowledge message from stage queue
            await self.queue.ack_stage_job(stage, msg_id)
            log.info("stage_job_completed_successfully", stage=stage)

        except JobCancelledException as e:
            log.info("stage_aborted_due_to_cancellation", stage=stage, reason=str(e))
            current = await self.repository.get_by_id(job_id)
            if current and not current.status.is_terminal:
                current.transition_to(JobStatus.CANCELLED, stage="Cancelled by operator")
                await self.repository.update(current)
                await self._emit_event(current, "CANCELLED")
            if self.credit_service is not None:
                try:
                    await self.credit_service.release_all_reserved(
                        job_id=job_id,
                        reason="Job cancelled during worker execution",
                    )
                except Exception as credit_err:
                    log.warning("failed_to_release_credits_on_cancel", error=str(credit_err), job_id=job_id)
            await self.queue.ack_stage_job(stage, msg_id)

        except Exception as exc:
            log.exception("stage_execution_failed", stage=stage, error=str(exc))
            current = await self.repository.get_by_id(job_id)
            max_retries = current.max_retries if current else 3

            if retry_count < max_retries:
                new_retry = retry_count + 1
                backoff_delay = min(2 ** new_retry, 30)
                log.warning(
                    "stage_job_transient_error_scheduling_retry",
                    stage=stage,
                    job_id=job_id,
                    retry_count=new_retry,
                    max_retries=max_retries,
                    backoff_delay=backoff_delay,
                    error=str(exc),
                )
                if current and not current.status.is_terminal:
                    current.retry_count = new_retry
                    current.current_stage = f"Retrying {stage} (attempt {new_retry}/{max_retries})..."
                    try:
                        await self.repository.update(current)
                        await self._emit_event(
                            current,
                            "STAGE_PROGRESS",
                            {
                                "stage": stage,
                                "retry_count": new_retry,
                                "max_retries": max_retries,
                                "error": str(exc),
                                "retry_in_seconds": backoff_delay,
                            },
                        )
                    except Exception as db_err:
                        log.warning("db_update_failed_during_retry", error=str(db_err))

                await asyncio.sleep(backoff_delay)
                priority_val = 0
                await self.queue.enqueue_stage_job(
                    stage=stage,
                    job_id=job_id,
                    priority=priority_val,
                    retry_count=new_retry,
                )
                await self.queue.ack_stage_job(stage, msg_id)
            else:
                log.error("stage_job_retries_exhausted_marking_failed", stage=stage, job_id=job_id, retry_count=retry_count)
                if current and not current.status.is_terminal:
                    current.mark_failed(
                        error=str(exc),
                        error_details={
                            "error_type": type(exc).__name__,
                            "error_message": str(exc),
                            "worker_id": self.worker_id,
                            "stage": stage,
                            "retry_count": retry_count,
                        },
                    )
                    try:
                        await self.repository.update(current)
                        await self._emit_event(current, "FAILED", {"error": str(exc)})
                    except Exception as db_err:
                        log.warning("db_update_failed_during_mark_failed", error=str(db_err))

                if self.credit_service is not None:
                    try:
                        await self.credit_service.release_all_reserved(
                            job_id=job_id,
                            reason=f"Job failed during stage {stage} after {max_retries} retries: {exc}",
                        )
                    except Exception as credit_err:
                        log.warning("failed_to_release_credits_on_failure", error=str(credit_err), job_id=job_id)

                await self.queue.ack_stage_job(stage, msg_id)

        finally:
            if heartbeat_task and not heartbeat_task.done():
                heartbeat_task.cancel()
                try:
                    await heartbeat_task
                except asyncio.CancelledError:
                    pass
            await self.queue.release_lease(lease_key)
            if self.cleanup_scratch and stage == "render" and scratch_dir.exists():
                try:
                    shutil.rmtree(scratch_dir, ignore_errors=True)
                except OSError as cleanup_err:
                    log.debug("scratch_cleanup_error", error=str(cleanup_err))

        return True

    async def _execute_download_stage(
        self,
        job: JobEntity,
        scratch_dir: Path,
        log: Any,
    ) -> None:
        """Executes media download, sets local_source_path, updates job, and enqueues to transcribe."""
        target_source = job.source_url or job.local_source_path
        if not target_source:
            raise ValueError("Job has neither source_url nor local_source_path specified")

        if job.status != JobStatus.DOWNLOADING:
            job.transition_to(
                JobStatus.DOWNLOADING,
                progress=0.05,
                stage="Downloading source media",
            )
            await self.repository.update(job)
            await self._emit_event(job, "STAGE_PROGRESS")
        await self._check_cancellation(job)

        if self.ingest_use_case is None:
            raise RuntimeError("IngestAndPrepareAudioUseCase not configured on worker")

        loop = asyncio.get_running_loop()
        last_progress_time = 0.0
        download_active = True

        def _on_ingest_progress(stage_name: str, fraction: float, meta: dict | None = None):
            nonlocal last_progress_time
            # Guard: Drop callbacks if download completed or job moved past DOWNLOADING
            if not download_active or job.status != JobStatus.DOWNLOADING:
                return

            # Only accept actual media download progress, ignore secondary steps (PROBING, READY)
            if stage_name != "INGESTING":
                return

            now = time.monotonic()
            if now - last_progress_time >= 0.5 or fraction >= 1.0:
                last_progress_time = now
                pct = int(fraction * 100)
                job.stage_progress = round(0.05 + fraction * 0.15, 2)
                job.current_stage = f"Downloading source media ({pct}%)"

                download_payload = None
                if meta:
                    downloaded_mb = (
                        round(meta.get("downloaded_bytes", 0) / (1024 * 1024), 1)
                        if meta.get("downloaded_bytes")
                        else 0.0
                    )
                    total_mb = (
                        round(meta.get("total_bytes", 0) / (1024 * 1024), 1)
                        if meta.get("total_bytes")
                        else 0.0
                    )
                    speed_str = meta.get("speed_str") or meta.get("speed") or ""
                    eta_str = meta.get("eta_str") or meta.get("eta") or ""
                    download_payload = {
                        "percent": pct,
                        "downloaded_mb": downloaded_mb,
                        "total_mb": total_mb,
                        "speed": str(speed_str),
                        "eta": str(eta_str),
                        "stream_type": meta.get("stream_type"),
                    }

                async def _emit():
                    try:
                        # Guard: If download already completed or job moved on, drop stale event
                        if not download_active or job.status != JobStatus.DOWNLOADING:
                            return
                        await self._emit_event(
                            job,
                            "STAGE_PROGRESS",
                            data={"download": download_payload} if download_payload else None,
                        )
                    except Exception as err:
                        logger.debug("progress_emit_err", error=str(err))

                try:
                    asyncio.run_coroutine_threadsafe(_emit(), loop)
                except Exception as loop_err:
                    logger.debug("threadsafe_dispatch_err", error=str(loop_err))

        ingest_result = await self.ingest_use_case.execute(
            source=target_source,
            job_id=job.id,
            progress_callback=_on_ingest_progress,
        )
        download_active = False
        # Allow any pending download emit tasks on the loop to finish/drop cleanly
        await asyncio.sleep(0.05)
        await self._check_cancellation(job)
        job.local_source_path = str(ingest_result.source_path)
        meta = ingest_result.probe.model_dump(mode="json")
        meta["sha256"] = ingest_result.sha256
        vmeta_path = Path(ingest_result.source_path).parent / "video_meta.json"
        if vmeta_path.exists():
            try:
                vmeta = json.loads(vmeta_path.read_text(encoding="utf-8"))
                if vmeta.get("title"):
                    meta["title"] = vmeta["title"]
                if vmeta.get("thumbnail"):
                    meta["thumbnail"] = vmeta["thumbnail"]
                if vmeta.get("uploader"):
                    meta["uploader"] = vmeta["uploader"]
            except Exception:
                pass
        job.media_metadata = meta

        job.transition_to(
            JobStatus.TRANSCRIBING,
            progress=0.25,
            stage="Queued for Whisper transcription",
        )
        await self.repository.update(job)
        await self._emit_event(job, "STAGE_PROGRESS")

        await self.queue.enqueue_stage_job("transcribe", job.id)
        log.info("stage_download_complete_enqueued_transcribe", job_id=job.id)

    async def _execute_transcribe_stage(
        self,
        job: JobEntity,
        scratch_dir: Path,
        log: Any,
    ) -> None:
        """Executes speech-to-text with faster-whisper directly on source media, then enqueues to analyze."""
        if not job.local_source_path:
            raise ValueError(f"Job {job.id} has no local_source_path for transcription")

        media_path = Path(job.local_source_path)
        if not media_path.exists():
            raise FileNotFoundError(f"Media file not found: {media_path}")

        if job.status != JobStatus.TRANSCRIBING:
            job.transition_to(
                JobStatus.TRANSCRIBING,
                progress=0.25,
                stage="Transcribing speech with Whisper",
            )
        else:
            job.stage_progress = 0.25
            job.current_stage = "Transcribing speech with Whisper"
        await self.repository.update(job)
        await self._emit_event(job, "STAGE_PROGRESS")
        await self._check_cancellation(job)

        if self.transcribe_use_case is None:
            raise RuntimeError("TranscribeAudioUseCase not configured on worker")

        target_lang = None
        if job.video_language and job.video_language.lower() != "auto":
            target_lang = job.video_language.strip().lower()
        elif self.settings.whisper_language and self.settings.whisper_language.lower() != "auto":
            target_lang = self.settings.whisper_language.strip().lower()

        audio_sha = None
        if job.media_metadata and isinstance(job.media_metadata, dict):
            audio_sha = job.media_metadata.get("sha256")

        async with self.gpu_semaphore:
            transcribe_result = await self.transcribe_use_case.execute(
                audio_path=media_path,
                job_id=job.id,
                language=target_lang,
                audio_sha256=audio_sha,
            )

        if transcribe_result.cached:
            log.info("stage_transcribe_served_from_cache", job_id=job.id)

        await self._check_cancellation(job)
        transcript_file = scratch_dir / "transcript.json"
        transcript_file.write_text(
            transcribe_result.transcript.model_dump_json(indent=2),
            encoding="utf-8",
        )
        job.transcript_path = str(transcript_file)

        job.transition_to(
            JobStatus.ANALYZING,
            progress=0.55,
            stage="Queued for LLM viral clip analysis",
        )
        await self.repository.update(job)
        await self._emit_event(job, "STAGE_PROGRESS")

        await self.queue.enqueue_stage_job("analyze", job.id)
        log.info("stage_transcribe_complete_enqueued_analyze", job_id=job.id)

    async def _execute_analyze_stage(
        self,
        job: JobEntity,
        scratch_dir: Path,
        log: Any,
    ) -> None:
        """Executes Gemini LLM viral clip extraction, then enqueues to render or marks completed."""
        transcript_path = (
            Path(job.transcript_path)
            if job.transcript_path
            else (scratch_dir / "transcript.json")
        )
        if not transcript_path.exists():
            raise FileNotFoundError(f"Transcript file not found: {transcript_path}")

        if job.status != JobStatus.ANALYZING:
            job.transition_to(
                JobStatus.ANALYZING,
                progress=0.55,
                stage="Selecting viral clips with LLM",
            )
        else:
            job.stage_progress = 0.55
            job.current_stage = "Selecting viral clips with LLM"
        await self.repository.update(job)
        await self._emit_event(job, "STAGE_PROGRESS")
        await self._check_cancellation(job)

        if self.analyze_use_case is None:
            raise RuntimeError("AnalyzeTranscriptUseCase not configured on worker")

        analysis_result = await self.analyze_use_case.execute(
            transcript_source=transcript_path,
            job_id=job.id,
            max_clips=job.target_clip_count or 5,
            min_duration_seconds=job.min_clip_duration or 30.0,
            max_duration_seconds=job.max_clip_duration or 60.0,
        )
        await self._check_cancellation(job)
        job.clip_candidates = [c.model_dump(mode="json") for c in analysis_result.candidates]

        if analysis_result.candidates:
            job.transition_to(
                JobStatus.RENDERING,
                progress=0.75,
                stage="Queued for video rendering",
            )
            await self.repository.update(job)
            await self._emit_event(job, "STAGE_PROGRESS")

            await self.queue.enqueue_stage_job("render", job.id)
            log.info(
                "stage_analyze_complete_enqueued_render",
                job_id=job.id,
                clips_count=len(analysis_result.candidates),
            )
        else:
            log.info("no_clips_found_completing_job", job_id=job.id)
            try:
                job.transition_to(
                    JobStatus.COMPLETED,
                    progress=1.0,
                    stage="Completed (no clips found)",
                )
            except ValueError:
                job.transition_to(JobStatus.RENDERING, progress=0.85, stage="No clips found")
                job.transition_to(
                    JobStatus.COMPLETED, progress=1.0, stage="Completed (no clips found)"
                )
            await self.repository.update(job)
            await self._emit_event(job, "COMPLETED", {"clips_count": 0})

    async def _execute_render_stage(
        self,
        job: JobEntity,
        scratch_dir: Path,
        log: Any,
    ) -> None:
        """Renders 9:16 vertical clips with ASS subtitles & copy overlay, transitions to COMPLETED."""
        if not job.local_source_path:
            raise ValueError(f"Job {job.id} has no local_source_path for rendering")

        source_video = Path(job.local_source_path)
        if not source_video.exists():
            raise FileNotFoundError(f"Media file not found: {source_video}")

        transcript_path = (
            Path(job.transcript_path)
            if job.transcript_path
            else (scratch_dir / "transcript.json")
        )
        if not transcript_path.exists():
            raise FileNotFoundError(f"Transcript file not found: {transcript_path}")

        transcript_entity = TranscriptEntity.model_validate_json(
            transcript_path.read_text(encoding="utf-8")
        )

        if job.status != JobStatus.RENDERING:
            job.transition_to(
                JobStatus.RENDERING,
                progress=0.75,
                stage="Rendering vertical video clips",
            )
        else:
            job.stage_progress = 0.75
            job.current_stage = "Rendering vertical video clips"
        await self.repository.update(job)
        await self._emit_event(job, "STAGE_PROGRESS")
        await self._check_cancellation(job)

        rendered_outputs: list[dict[str, Any]] = []
        clip_ids: list[str] = []

        candidates = [ClipCandidate.model_validate(c) for c in job.clip_candidates]
        if self.render_use_case is not None and candidates:
            render_dir = scratch_dir / "renders"
            render_dir.mkdir(parents=True, exist_ok=True)

            for idx, candidate in enumerate(candidates):
                await self._check_cancellation(job)

                copy_text = None
                if job.copy_language and job.copy_language.lower() not in (
                    "none",
                    "null",
                    "false",
                    "",
                ):
                    if job.copy_language.lower() == "hi":
                        copy_text = candidate.pov_hi or candidate.pov_en
                    else:
                        copy_text = candidate.pov_en or candidate.hook

                async with self.gpu_semaphore:
                    render_result = await self.render_use_case.execute(
                        source_video=source_video,
                        clip=candidate,
                        transcript=transcript_entity,
                        output_dir=render_dir,
                        copy_text=copy_text,
                    )
                rendered_clip_data = render_result.model_dump(mode="json")

                # If cloud object storage is enabled, upload rendered assets to S3 / Cloudflare R2
                is_cloud_storage = (
                    getattr(self.settings, "storage_backend", "local") == "s3"
                    or bool(getattr(self.settings, "s3_endpoint_url", None) and getattr(self.settings, "s3_access_key_id", None))
                )
                if is_cloud_storage:
                    try:
                        from julius.infrastructure.storage.s3_storage import S3StorageAdapter
                        s3 = S3StorageAdapter(self.settings)
                        video_key = f"jobs/{job.id}/clips/{render_result.clip_id}.mp4"
                        video_url = s3.upload_file(render_result.video_path, video_key, content_type="video/mp4")
                        rendered_clip_data["video_url"] = video_url
                        rendered_clip_data["s3_video_key"] = video_key

                        if render_result.thumbnail_path and Path(render_result.thumbnail_path).is_file():
                            thumb_key = f"jobs/{job.id}/clips/{render_result.clip_id}.webp"
                            thumb_url = s3.upload_file(render_result.thumbnail_path, thumb_key, content_type="image/webp")
                            rendered_clip_data["thumbnail_url"] = thumb_url
                            rendered_clip_data["s3_thumbnail_key"] = thumb_key
                    except Exception as s3_err:
                        log.warning("s3_upload_warning", error=str(s3_err), clip_id=render_result.clip_id)

                rendered_outputs.append(rendered_clip_data)
                clip_ids.append(render_result.clip_id)

                # Capture credits for the rendered clip
                if self.credit_service is not None:
                    try:
                        await self.credit_service.capture_credits(
                            job_id=job.id,
                            clip_id=render_result.clip_id,
                            amount=10,
                        )
                    except Exception as credit_err:
                        log.warning("credit_capture_warning", error=str(credit_err), clip_id=render_result.clip_id)

                progress_fraction = (idx + 1) / len(candidates)
                job.stage_progress = round(0.75 + progress_fraction * 0.24, 2)
                job.current_stage = f"Rendered clip {idx + 1}/{len(candidates)}"
                # Incrementally persist rendered clips to DB so frontend displays each one immediately
                job.rendered_clips = list(rendered_outputs)
                job.clips = list(clip_ids)
                await self.repository.update(job)
                await self._emit_event(
                    job,
                    "CLIP_RENDERED",
                    {
                        "clip": rendered_clip_data,
                        "completed_clips": idx + 1,
                        "total_clips": len(candidates),
                    },
                )
                await self._emit_event(job, "STAGE_PROGRESS")

        # Release any unconsumed reserved credits if fewer clips rendered than initially requested
        if self.credit_service is not None:
            try:
                await self.credit_service.release_all_reserved(
                    job_id=job.id,
                    reason=f"Render complete: {len(rendered_outputs)} of {job.target_clip_count} clips rendered",
                )
            except Exception as credit_err:
                log.warning("credit_release_warning", error=str(credit_err), job_id=job.id)

        job.rendered_clips = rendered_outputs
        job.clips = clip_ids
        job.transition_to(
            JobStatus.COMPLETED,
            progress=1.0,
            stage="All clips rendered successfully",
        )
        await self.repository.update(job)
        await self._emit_event(job, "COMPLETED", {"clips_count": len(job.clips)})

    async def _execute_pipeline(
        self,
        job: JobEntity,
        scratch_dir: Path,
        log: Any,
    ) -> None:
        """Executes each stage sequentially, persisting status and validating cancellation."""
        target_source = job.source_url or job.local_source_path
        if not target_source:
            raise ValueError("Job has neither source_url nor local_source_path specified")

        # -------------------------------------------------------------
        # STAGE 1: DOWNLOADING
        # -------------------------------------------------------------
        if job.status != JobStatus.DOWNLOADING:
            job.transition_to(
                JobStatus.DOWNLOADING,
                progress=0.05,
                stage="Downloading source media",
            )
            await self.repository.update(job)
            await self._emit_event(job, "STAGE_PROGRESS")
        await self._check_cancellation(job)

        if self.ingest_use_case is None:
            raise RuntimeError("IngestAndPrepareAudioUseCase not configured on worker")

        loop = asyncio.get_running_loop()
        last_progress_time = 0.0
        download_active = True

        def _on_ingest_progress(stage_name: str, fraction: float, meta: dict | None = None):
            nonlocal last_progress_time
            # Guard: Drop callbacks if download completed or job moved past DOWNLOADING
            if not download_active or job.status != JobStatus.DOWNLOADING:
                return

            # Only accept actual media download progress, ignore secondary steps (PROBING, READY)
            if stage_name != "INGESTING":
                return

            now = time.monotonic()
            if now - last_progress_time >= 0.5 or fraction >= 1.0:
                last_progress_time = now
                pct = int(fraction * 100)
                job.stage_progress = round(0.05 + fraction * 0.15, 2)
                job.current_stage = f"Downloading source media ({pct}%)"

                download_payload = None
                if meta:
                    downloaded_mb = round(meta.get("downloaded_bytes", 0) / (1024 * 1024), 1) if meta.get("downloaded_bytes") else 0.0
                    total_mb = round(meta.get("total_bytes", 0) / (1024 * 1024), 1) if meta.get("total_bytes") else 0.0
                    speed_str = meta.get("speed_str") or meta.get("speed") or ""
                    eta_str = meta.get("eta_str") or meta.get("eta") or ""
                    download_payload = {
                        "percent": pct,
                        "downloaded_mb": downloaded_mb,
                        "total_mb": total_mb,
                        "speed": str(speed_str),
                        "eta": str(eta_str),
                    }

                async def _emit():
                    try:
                        # Guard: If download already completed or job moved on, drop stale event
                        if not download_active or job.status != JobStatus.DOWNLOADING:
                            return
                        await self._emit_event(
                            job,
                            "STAGE_PROGRESS",
                            data={"download": download_payload} if download_payload else None,
                        )
                    except Exception as err:
                        logger.debug("progress_emit_err", error=str(err))

                try:
                    asyncio.run_coroutine_threadsafe(_emit(), loop)
                except Exception as loop_err:
                    logger.debug("threadsafe_dispatch_err", error=str(loop_err))

        ingest_result = await self.ingest_use_case.execute(
            source=target_source,
            job_id=job.id,
            progress_callback=_on_ingest_progress,
        )
        download_active = False
        # Allow any pending download emit tasks on the loop to finish/drop cleanly
        await asyncio.sleep(0.05)
        await self._check_cancellation(job)
        job.local_source_path = str(ingest_result.source_path)
        meta = ingest_result.probe.model_dump(mode="json")
        meta["sha256"] = ingest_result.sha256
        vmeta_path = Path(ingest_result.source_path).parent / "video_meta.json"
        if vmeta_path.exists():
            try:
                vmeta = json.loads(vmeta_path.read_text(encoding="utf-8"))
                if vmeta.get("title"):
                    meta["title"] = vmeta["title"]
                if vmeta.get("thumbnail"):
                    meta["thumbnail"] = vmeta["thumbnail"]
                if vmeta.get("uploader"):
                    meta["uploader"] = vmeta["uploader"]
            except Exception:
                pass
        job.media_metadata = meta
        await self.repository.update(job)

        # -------------------------------------------------------------
        # STAGE 2: PREPARING_AUDIO
        # -------------------------------------------------------------
        job.transition_to(
            JobStatus.PREPARING_AUDIO,
            progress=0.25,
            stage="Normalizing audio stream (EBU R128)",
        )
        await self.repository.update(job)
        await self._emit_event(job, "STAGE_PROGRESS")
        await self._check_cancellation(job)

        # -------------------------------------------------------------
        # STAGE 3: TRANSCRIBING (GPU-gated)
        # -------------------------------------------------------------
        job.transition_to(
            JobStatus.TRANSCRIBING,
            progress=0.45,
            stage="Transcribing speech with Whisper",
        )
        await self.repository.update(job)
        await self._emit_event(job, "STAGE_PROGRESS")
        await self._check_cancellation(job)

        if self.transcribe_use_case is None:
            raise RuntimeError("TranscribeAudioUseCase not configured on worker")

        target_lang = None
        if job.video_language and job.video_language.lower() != "auto":
            target_lang = job.video_language.strip().lower()
        elif self.settings.whisper_language and self.settings.whisper_language.lower() != "auto":
            target_lang = self.settings.whisper_language.strip().lower()

        async with self.gpu_semaphore:
            transcribe_result = await self.transcribe_use_case.execute(
                audio_path=ingest_result.audio_wav_path,
                job_id=job.id,
                language=target_lang,
                audio_sha256=ingest_result.sha256,
            )

        await self._check_cancellation(job)
        transcript_file = scratch_dir / "transcript.json"
        transcript_file.write_text(
            transcribe_result.transcript.model_dump_json(indent=2),
            encoding="utf-8",
        )
        job.transcript_path = str(transcript_file)
        await self.repository.update(job)
        await self._check_cancellation(job)

        # -------------------------------------------------------------
        # STAGE 4: ANALYZING (LLM)
        # -------------------------------------------------------------
        job.transition_to(
            JobStatus.ANALYZING,
            progress=0.65,
            stage="Selecting viral clips with LLM",
        )
        await self.repository.update(job)
        await self._emit_event(job, "STAGE_PROGRESS")
        await self._check_cancellation(job)

        if self.analyze_use_case is None:
            raise RuntimeError("AnalyzeTranscriptUseCase not configured on worker")

        analysis_result = await self.analyze_use_case.execute(
            transcript_source=transcribe_result.transcript,
            job_id=job.id,
            max_clips=job.target_clip_count or 5,
            min_duration_seconds=job.min_clip_duration or 30.0,
            max_duration_seconds=job.max_clip_duration or 60.0,
        )
        await self._check_cancellation(job)
        job.clip_candidates = [c.model_dump(mode="json") for c in analysis_result.candidates]
        await self.repository.update(job)
        await self._check_cancellation(job)

        # -------------------------------------------------------------
        # STAGE 5: RENDERING (GPU-gated)
        # -------------------------------------------------------------
        job.transition_to(
            JobStatus.RENDERING,
            progress=0.85,
            stage="Rendering vertical video clips",
        )
        await self.repository.update(job)
        await self._emit_event(job, "STAGE_PROGRESS")
        await self._check_cancellation(job)

        rendered_outputs: list[dict[str, Any]] = []
        clip_ids: list[str] = []

        if self.render_use_case is not None and analysis_result.candidates:
            render_dir = scratch_dir / "renders"
            render_dir.mkdir(parents=True, exist_ok=True)

            for idx, candidate in enumerate(analysis_result.candidates):
                await self._check_cancellation(job)

                # Select copy overlay text according to user's selected copy_language
                copy_text = None
                if job.copy_language and job.copy_language.lower() not in ("none", "null", "false", ""):
                    if job.copy_language.lower() == "hi":
                        copy_text = candidate.pov_hi or candidate.pov_en
                    else:
                        copy_text = candidate.pov_en or candidate.hook

                async with self.gpu_semaphore:
                    render_result = await self.render_use_case.execute(
                        source_video=ingest_result.source_path,
                        clip=candidate,
                        transcript=transcribe_result.transcript,
                        output_dir=render_dir,
                        copy_text=copy_text,
                    )
                rendered_clip_data = render_result.model_dump(mode="json")

                # If cloud object storage is enabled, upload rendered assets to S3 / Cloudflare R2
                is_cloud_storage = (
                    getattr(self.settings, "storage_backend", "local") == "s3"
                    or bool(getattr(self.settings, "s3_endpoint_url", None) and getattr(self.settings, "s3_access_key_id", None))
                )
                if is_cloud_storage:
                    try:
                        from julius.infrastructure.storage.s3_storage import S3StorageAdapter
                        s3 = S3StorageAdapter(self.settings)
                        video_key = f"jobs/{job.id}/clips/{render_result.clip_id}.mp4"
                        video_url = s3.upload_file(render_result.video_path, video_key, content_type="video/mp4")
                        rendered_clip_data["video_url"] = video_url
                        rendered_clip_data["s3_video_key"] = video_key

                        if render_result.thumbnail_path and Path(render_result.thumbnail_path).is_file():
                            thumb_key = f"jobs/{job.id}/clips/{render_result.clip_id}.webp"
                            thumb_url = s3.upload_file(render_result.thumbnail_path, thumb_key, content_type="image/webp")
                            rendered_clip_data["thumbnail_url"] = thumb_url
                            rendered_clip_data["s3_thumbnail_key"] = thumb_key
                    except Exception as s3_err:
                        log.warning("s3_upload_warning", error=str(s3_err), clip_id=render_result.clip_id)

                rendered_outputs.append(rendered_clip_data)
                clip_ids.append(render_result.clip_id)

                progress_fraction = (idx + 1) / len(analysis_result.candidates)
                job.stage_progress = round(0.75 + progress_fraction * 0.24, 2)
                job.current_stage = f"Rendered clip {idx + 1}/{len(analysis_result.candidates)}"
                # Incrementally persist rendered clips to DB so frontend displays each one immediately
                job.rendered_clips = list(rendered_outputs)
                job.clips = list(clip_ids)
                await self.repository.update(job)
                await self._emit_event(
                    job,
                    "CLIP_RENDERED",
                    {
                        "clip": rendered_clip_data,
                        "completed_clips": idx + 1,
                        "total_clips": len(analysis_result.candidates),
                    },
                )
                await self._emit_event(job, "STAGE_PROGRESS")

        job.rendered_clips = rendered_outputs
        job.clips = clip_ids
        await self.repository.update(job)

        # -------------------------------------------------------------
        # STAGE 6: COMPLETED
        # -------------------------------------------------------------
        job.transition_to(
            JobStatus.COMPLETED,
            progress=1.0,
            stage="All clips rendered successfully",
        )
        await self.repository.update(job)
        await self._emit_event(job, "COMPLETED", {"clips_count": len(job.clips)})
