"""Worker Pool Orchestrator.

Manages concurrency, separate GPU throttling, worker heartbeats,
pending message recovery, and graceful shutdown.
"""

import asyncio
import signal
from typing import Any

from redis.exceptions import RedisError

from julius.api.services.event_service import EventService
from julius.application.use_cases.analyze_transcript import AnalyzeTranscriptUseCase
from julius.application.use_cases.ingest_and_prepare_audio import IngestAndPrepareAudioUseCase
from julius.application.use_cases.render_clip import RenderClipUseCase
from julius.application.use_cases.transcribe_audio import TranscribeAudioUseCase
from julius.config.settings import Settings, get_settings
from julius.core.logging import get_logger
from julius.domain.interfaces.repository import IJobRepository
from julius.domain.services.credit_service import CreditService
from julius.infrastructure.queue.redis_queue import RedisTaskQueue
from julius.infrastructure.storage.sqlite_repository import SqliteBillingRepository
from julius.workers.worker import JobWorker

logger = get_logger(__name__)


class WorkerPool:
    """Manages concurrent worker loops with graceful shutdown and health reporting."""

    def __init__(
        self,
        queue: RedisTaskQueue,
        repository: IJobRepository,
        concurrency: int | None = None,
        gpu_concurrency: int = 1,
        download_concurrency: int = 2,
        transcribe_concurrency: int = 1,
        analyze_concurrency: int = 4,
        render_concurrency: int = 1,
        min_idle_recovery_seconds: int = 120,
        ingest_use_case: IngestAndPrepareAudioUseCase | None = None,
        transcribe_use_case: TranscribeAudioUseCase | None = None,
        analyze_use_case: AnalyzeTranscriptUseCase | None = None,
        render_use_case: RenderClipUseCase | None = None,
        settings: Settings | None = None,
        event_service: EventService | None = None,
        staged: bool | None = None,
        credit_service: CreditService | None = None,
    ) -> None:
        self.queue = queue
        self.repository = repository
        self.concurrency = max(1, concurrency) if concurrency is not None else 2
        self.gpu_concurrency = max(1, gpu_concurrency)
        self.download_concurrency = max(1, download_concurrency)
        self.transcribe_concurrency = max(1, transcribe_concurrency)
        self.analyze_concurrency = max(1, analyze_concurrency)
        self.render_concurrency = max(1, render_concurrency)
        self.min_idle_recovery_seconds = min_idle_recovery_seconds
        self.gpu_semaphore = asyncio.Semaphore(self.gpu_concurrency)
        self.settings = settings or get_settings()
        self.event_service = event_service

        if credit_service is not None:
            self.credit_service = credit_service
        elif hasattr(self.repository, "_engine") and hasattr(self.repository, "_session_factory"):
            billing_repo = SqliteBillingRepository(
                engine=self.repository._engine,
                session_factory=self.repository._session_factory,
            )
            self.credit_service = CreditService(billing_repo=billing_repo)
        else:
            self.credit_service = None

        self.ingest_use_case = ingest_use_case
        self.transcribe_use_case = transcribe_use_case
        self.analyze_use_case = analyze_use_case
        self.render_use_case = render_use_case

        if staged is not None:
            self.staged = staged
        elif (
            concurrency is not None
            and download_concurrency == 2
            and transcribe_concurrency == 1
            and analyze_concurrency == 4
            and render_concurrency == 1
        ):
            self.staged = False
        else:
            self.staged = True

        self.stop_event = asyncio.Event()
        self._worker_tasks: list[asyncio.Task[Any]] = []
        self._heartbeat_task: asyncio.Task[Any] | None = None
        self._janitor_task: asyncio.Task[Any] | None = None

    def create_worker(self, worker_id: str) -> JobWorker:
        """Instantiates a JobWorker configured with this pool's shared resources."""
        return JobWorker(
            worker_id=worker_id,
            queue=self.queue,
            repository=self.repository,
            ingest_use_case=self.ingest_use_case,
            transcribe_use_case=self.transcribe_use_case,
            analyze_use_case=self.analyze_use_case,
            render_use_case=self.render_use_case,
            gpu_semaphore=self.gpu_semaphore,
            settings=self.settings,
            min_idle_recovery_seconds=self.min_idle_recovery_seconds,
            event_service=self.event_service,
            credit_service=self.credit_service,
        )

    async def _worker_loop(self, worker_index: int, stage: str | None = None) -> None:
        """Continuous execution loop for an individual worker."""
        if stage is not None:
            worker_id = f"{self.queue.consumer_name}-{stage}-{worker_index}"
            worker = self.create_worker(worker_id=worker_id)
            logger.info("stage_worker_started", worker_id=worker_id, stage=stage)

            while not self.stop_event.is_set():
                try:
                    handled = await worker.process_stage_job(stage, timeout_seconds=2)
                    if not handled and not self.stop_event.is_set():
                        await asyncio.sleep(0.1)
                except asyncio.CancelledError:
                    break
                except (RedisError, OSError, RuntimeError, ValueError) as e:
                    logger.error(
                        "stage_worker_unexpected_error",
                        worker_id=worker_id,
                        stage=stage,
                        error=str(e),
                    )
                    await asyncio.sleep(1.0)

            logger.info("stage_worker_stopped", worker_id=worker_id, stage=stage)
        else:
            worker_id = f"{self.queue.consumer_name}-{worker_index}"
            worker = self.create_worker(worker_id=worker_id)
            logger.info("worker_started", worker_id=worker_id)

            while not self.stop_event.is_set():
                try:
                    handled = await worker.process_one_job(timeout_seconds=2)
                    if not handled and not self.stop_event.is_set():
                        await asyncio.sleep(0.1)
                except asyncio.CancelledError:
                    break
                except (RedisError, OSError, RuntimeError, ValueError) as e:
                    logger.error("worker_unexpected_error", worker_id=worker_id, error=str(e))
                    await asyncio.sleep(1.0)

            logger.info("worker_stopped", worker_id=worker_id)

    async def _heartbeat_loop(self) -> None:
        """Emits periodic worker heartbeats to Redis."""
        while not self.stop_event.is_set():
            try:
                await self.queue.record_heartbeat(ttl_seconds=30)
                await asyncio.sleep(10.0)
            except asyncio.CancelledError:
                break
            except (RedisError, OSError, RuntimeError, ValueError) as e:
                logger.debug("heartbeat_exception", error=str(e))
                await asyncio.sleep(5.0)

    async def _janitor_loop(self, min_idle_recovery_seconds: int = 180) -> None:
        """Periodically recovers orphaned pending tasks and reports queue health."""
        while not self.stop_event.is_set():
            try:
                await asyncio.sleep(30.0)
                if self.stop_event.is_set():
                    break
                if self.staged:
                    for stage in ("download", "transcribe", "analyze", "render"):
                        if hasattr(self.queue, "get_stage_stream_key") and hasattr(
                            self.queue, "get_stage_group_name"
                        ):
                            recovered = await self.queue.recover_pending_messages(
                                min_idle_seconds=min_idle_recovery_seconds,
                                count=5,
                                stream_key=self.queue.get_stage_stream_key(stage),
                                group_name=self.queue.get_stage_group_name(stage),
                            )
                            if recovered:
                                logger.info(
                                    "janitor_recovered_stalled_stage_jobs",
                                    stage=stage,
                                    count=len(recovered),
                                )
                else:
                    recovered = await self.queue.recover_pending_messages(
                        min_idle_seconds=min_idle_recovery_seconds,
                        count=5,
                    )
                    if recovered:
                        logger.info("janitor_recovered_stalled_jobs", count=len(recovered))
            except asyncio.CancelledError:
                break
            except (RedisError, OSError, RuntimeError, ValueError) as e:
                logger.debug("janitor_loop_error", error=str(e))

    async def start(self) -> None:
        """Starts all concurrent worker loops, heartbeats, and janitor monitoring."""
        self.stop_event.clear()

        if self.staged:
            stages = [
                ("download", self.download_concurrency),
                ("transcribe", self.transcribe_concurrency),
                ("analyze", self.analyze_concurrency),
                ("render", self.render_concurrency),
            ]
            for stage_name, count in stages:
                if hasattr(self.queue, "ensure_stage_group_exists"):
                    try:
                        await self.queue.ensure_stage_group_exists(stage_name)
                    except Exception as exc:  # noqa: BLE001
                        logger.debug("ensure_stage_group_error", stage=stage_name, error=str(exc))
                for i in range(count):
                    task = asyncio.create_task(
                        self._worker_loop(worker_index=i + 1, stage=stage_name),
                        name=f"worker-{stage_name}-{i + 1}",
                    )
                    self._worker_tasks.append(task)
        else:
            await self.queue.ensure_group_exists()
            for i in range(self.concurrency):
                task = asyncio.create_task(
                    self._worker_loop(worker_index=i + 1),
                    name=f"worker-{i + 1}",
                )
                self._worker_tasks.append(task)

        # Launch heartbeat & janitor tasks
        self._heartbeat_task = asyncio.create_task(self._heartbeat_loop(), name="worker-heartbeat")
        self._janitor_task = asyncio.create_task(self._janitor_loop(), name="worker-janitor")

        logger.info(
            "worker_pool_started",
            staged=self.staged,
            concurrency=self.concurrency,
            download_concurrency=self.download_concurrency,
            transcribe_concurrency=self.transcribe_concurrency,
            analyze_concurrency=self.analyze_concurrency,
            render_concurrency=self.render_concurrency,
            gpu_concurrency=self.gpu_concurrency,
            consumer_name=self.queue.consumer_name,
        )

    async def stop(self, timeout_seconds: float = 10.0) -> None:
        """Signals stop and waits gracefully for in-flight tasks to conclude."""
        logger.info("worker_pool_shutting_down", active_workers=len(self._worker_tasks))
        self.stop_event.set()

        if self._heartbeat_task is not None:
            self._heartbeat_task.cancel()
        if self._janitor_task is not None:
            self._janitor_task.cancel()

        # Wait for worker loops to exit cleanly
        if self._worker_tasks:
            _done, pending = await asyncio.wait(self._worker_tasks, timeout=timeout_seconds)
            for task in pending:
                logger.warning("cancelling_stalled_worker_task", task_name=task.get_name())
                task.cancel()

        self._worker_tasks.clear()
        logger.info("worker_pool_shutdown_complete")

    def register_signal_handlers(self) -> None:
        """Attaches SIGINT and SIGTERM handlers to trigger graceful stop."""
        loop = asyncio.get_running_loop()
        for sig in (signal.SIGINT, signal.SIGTERM):
            try:
                loop.add_signal_handler(sig, lambda: asyncio.create_task(self.stop()))
            except (NotImplementedError, RuntimeError):
                # Windows event loop doesn't support add_signal_handler in all configurations
                pass
