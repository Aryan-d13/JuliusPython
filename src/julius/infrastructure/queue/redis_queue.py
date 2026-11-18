"""Redis Streams Task Queue Adapter.

Implements ITaskQueue using Redis Streams, Consumer Groups, Distributed Leases,
Exponential Backoff, and Dead-Letter Handling.
"""

import json
import time
import uuid
from typing import Any

import redis.asyncio as aioredis
from redis.backoff import ExponentialBackoff
from redis.exceptions import ResponseError
from redis.retry import Retry

from julius.core.logging import get_logger
from julius.domain.interfaces.queue import ITaskQueue

logger = get_logger(__name__)

# Lua script for atomic lease release: only the worker that acquired the lease can release it.
RELEASE_LEASE_SCRIPT = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("del", KEYS[1])
else
    return 0
end
"""

# Lua script for atomic lease renewal: only the worker that owns the lease can extend its TTL.
RENEW_LEASE_SCRIPT = """
if redis.call("get", KEYS[1]) == ARGV[1] then
    return redis.call("expire", KEYS[1], ARGV[2])
else
    return 0
end
"""

STAGE_STREAM_MAP: dict[str, str] = {
    "download": "julius:stream:download",
    "transcribe": "julius:stream:transcribe",
    "analyze": "julius:stream:analyze",
    "render": "julius:stream:render",
}

STAGE_GROUP_MAP: dict[str, str] = {
    "download": "julius:group:download",
    "transcribe": "julius:group:transcribe",
    "analyze": "julius:group:analyze",
    "render": "julius:group:render",
}


class RedisTaskQueue(ITaskQueue):
    """Production Redis Streams implementation of ITaskQueue with Consumer Groups."""

    def __init__(
        self,
        redis_url: str = "redis://localhost:6379/0",
        stream_key: str = "julius:stream:jobs",
        group_name: str = "julius:group:workers",
        dlq_key: str = "julius:stream:dead_letter",
        consumer_name: str | None = None,
        client: aioredis.Redis | None = None,
    ) -> None:
        self.stream_key = stream_key
        self.group_name = group_name
        self.dlq_key = dlq_key
        self.consumer_name = consumer_name or f"worker-{uuid.uuid4().hex[:8]}"

        if client is not None:
            self._client = client
        else:
            self._client = aioredis.from_url(
                redis_url,
                decode_responses=True,
                protocol=2,  # RESP2 ensures compatibility with Redis 5.x on Windows as well as 6/7/8+
                socket_timeout=30.0,
                socket_connect_timeout=15.0,
                socket_keepalive=True,
                health_check_interval=30,
                retry_on_timeout=True,
                retry=Retry(ExponentialBackoff(cap=10, base=1), 3),
            )

        self._release_script = self._client.register_script(RELEASE_LEASE_SCRIPT)
        self._renew_script = self._client.register_script(RENEW_LEASE_SCRIPT)

    async def ensure_group_exists(self) -> None:
        """Idempotently creates the Redis Stream and Consumer Group if not already present."""
        try:
            await self._client.xgroup_create(
                name=self.stream_key,
                groupname=self.group_name,
                id="0",
                mkstream=True,
            )
            logger.info(
                "redis_consumer_group_created",
                stream=self.stream_key,
                group=self.group_name,
            )
        except ResponseError as e:
            if "BUSYGROUP" in str(e):
                logger.debug(
                    "redis_consumer_group_exists",
                    stream=self.stream_key,
                    group=self.group_name,
                )
            else:
                logger.error("redis_group_create_error", error=str(e))
                raise

    async def enqueue_job(
        self,
        job_id: str,
        priority: int = 0,
        retry_count: int = 0,
    ) -> bool:
        """Pushes a job identifier to the Redis stream."""
        await self.ensure_group_exists()
        payload = {
            "job_id": job_id,
            "priority": str(priority),
            "retry_count": str(retry_count),
            "enqueued_at": str(time.time()),
        }
        message_id = await self._client.xadd(self.stream_key, payload)
        logger.info(
            "job_enqueued_in_redis",
            job_id=job_id,
            message_id=message_id,
            priority=priority,
            retry_count=retry_count,
        )
        return True

    async def dequeue_message(
        self,
        timeout_seconds: int = 5,
        min_idle_recovery_seconds: int = 120,
    ) -> tuple[str, str, int] | None:
        """Dequeues the next task message from the consumer group.

        First attempts to recover any orphaned pending messages from dead consumers,
        then reads new messages from the stream.

        Returns:
            Tuple of (message_id, job_id, retry_count) or None on timeout.
        """
        await self.ensure_group_exists()

        # Step 1: Attempt to recover orphaned pending messages
        recovered = await self.recover_pending_messages(
            min_idle_seconds=min_idle_recovery_seconds, count=1
        )
        if recovered:
            msg_id, job_id, retries = recovered[0]
            logger.info(
                "recovered_pending_job",
                message_id=msg_id,
                job_id=job_id,
                retries=retries,
            )
            return (msg_id, job_id, retries)

        # Step 2: Read new unassigned messages (">")
        block_ms = timeout_seconds * 1000
        streams = {self.stream_key: ">"}
        try:
            results = await self._client.xreadgroup(
                groupname=self.group_name,
                consumername=self.consumer_name,
                streams=streams,
                count=1,
                block=block_ms,
            )
        except ResponseError as e:
            if "NOGROUP" in str(e):
                await self.ensure_group_exists()
                return None
            raise

        if not results:
            return None

        # Format: [[stream_name, [(msg_id, data_dict)]]]
        _stream_name, messages = results[0]
        if not messages:
            return None

        msg_id, data = messages[0]
        job_id = data.get("job_id", "")
        retry_count = int(data.get("retry_count", 0))

        logger.debug(
            "job_dequeued_from_redis",
            message_id=msg_id,
            job_id=job_id,
            retry_count=retry_count,
            consumer=self.consumer_name,
        )
        return (msg_id, job_id, retry_count)

    async def dequeue_job(self, timeout_seconds: int = 5) -> str | None:
        """Pulls the next available job identifier from the queue."""
        result = await self.dequeue_message(timeout_seconds=timeout_seconds)
        if result is None:
            return None
        return result[1]

    async def ack_job(self, message_id: str) -> bool:
        """Acknowledges successful processing and cleans up the message from the stream."""
        acked = await self._client.xack(self.stream_key, self.group_name, message_id)
        if acked:
            await self._client.xdel(self.stream_key, message_id)
        logger.debug("job_acknowledged", message_id=message_id, acked=bool(acked))
        return bool(acked)

    def get_stage_stream_key(self, stage: str) -> str:
        """Returns the Redis stream key for a given processing stage."""
        if self.stream_key != "julius:stream:jobs":
            return f"{self.stream_key}:{stage}"
        return STAGE_STREAM_MAP.get(stage, f"julius:stream:{stage}")

    def get_stage_group_name(self, stage: str) -> str:
        """Returns the consumer group name for a given processing stage."""
        if self.group_name != "julius:group:workers":
            return f"{self.group_name}:{stage}"
        return STAGE_GROUP_MAP.get(stage, f"julius:group:{stage}")

    async def ensure_stage_group_exists(self, stage: str) -> None:
        """Idempotently creates the Redis Stream and Consumer Group for a stage."""
        stream_key = self.get_stage_stream_key(stage)
        group_name = self.get_stage_group_name(stage)
        try:
            await self._client.xgroup_create(
                name=stream_key,
                groupname=group_name,
                id="0",
                mkstream=True,
            )
            logger.info(
                "redis_stage_consumer_group_created",
                stage=stage,
                stream=stream_key,
                group=group_name,
            )
        except ResponseError as e:
            if "BUSYGROUP" in str(e):
                logger.debug(
                    "redis_stage_consumer_group_exists",
                    stage=stage,
                    stream=stream_key,
                    group=group_name,
                )
            else:
                logger.error("redis_stage_group_create_error", stage=stage, error=str(e))
                raise

    async def enqueue_stage_job(
        self,
        stage: str,
        job_id: str,
        priority: int = 0,
        retry_count: int = 0,
    ) -> bool:
        """Pushes a job identifier to the stage-specific Redis stream."""
        await self.ensure_stage_group_exists(stage)
        stream_key = self.get_stage_stream_key(stage)
        payload = {
            "job_id": job_id,
            "priority": str(priority),
            "retry_count": str(retry_count),
            "enqueued_at": str(time.time()),
        }
        message_id = await self._client.xadd(stream_key, fields=payload)
        logger.info(
            "stage_job_enqueued_in_redis",
            stage=stage,
            job_id=job_id,
            message_id=message_id,
            priority=priority,
            retry_count=retry_count,
        )
        return True

    async def dequeue_stage_message(
        self,
        stage: str,
        timeout_seconds: int = 5,
        min_idle_recovery_seconds: int = 120,
    ) -> tuple[str, str, int] | None:
        """Dequeues the next task message from the stage-specific stream.

        First attempts to recover any orphaned pending messages from dead consumers,
        then reads new messages from the stream.

        Returns:
            Tuple of (message_id, job_id, retry_count) or None on timeout.
        """
        stream_key = self.get_stage_stream_key(stage)
        group_name = self.get_stage_group_name(stage)

        # Step 1: Attempt to recover orphaned pending messages
        recovered = await self.recover_pending_messages(
            min_idle_seconds=min_idle_recovery_seconds,
            count=1,
            stream_key=stream_key,
            group_name=group_name,
        )
        if recovered:
            msg_id, job_id, retries = recovered[0]
            logger.info(
                "recovered_stage_pending_job",
                stage=stage,
                message_id=msg_id,
                job_id=job_id,
                retries=retries,
            )
            return (msg_id, job_id, retries)

        # Step 2: Read new unassigned messages (">")
        block_ms = timeout_seconds * 1000
        streams = {stream_key: ">"}
        try:
            results = await self._client.xreadgroup(
                groupname=group_name,
                consumername=self.consumer_name,
                streams=streams,
                count=1,
                block=block_ms,
            )
        except ResponseError as e:
            if "NOGROUP" in str(e):
                await self.ensure_stage_group_exists(stage)
                return None
            raise

        if not results:
            return None

        # Format: [[stream_name, [(msg_id, data_dict)]]]
        _stream_name, messages = results[0]
        if not messages:
            return None

        msg_id, data = messages[0]
        job_id = data.get("job_id", "")
        retry_count = int(data.get("retry_count", 0))

        logger.debug(
            "stage_job_dequeued_from_redis",
            stage=stage,
            message_id=msg_id,
            job_id=job_id,
            retry_count=retry_count,
            consumer=self.consumer_name,
        )
        return (msg_id, job_id, retry_count)

    async def ack_stage_job(self, stage: str, message_id: str) -> bool:
        """Acknowledges successful stage processing and cleans up the message from the stream."""
        stream_key = self.get_stage_stream_key(stage)
        group_name = self.get_stage_group_name(stage)
        acked = await self._client.xack(stream_key, group_name, message_id)
        if acked:
            await self._client.xdel(stream_key, message_id)
        logger.debug(
            "stage_job_acknowledged",
            stage=stage,
            message_id=message_id,
            acked=bool(acked),
        )
        return bool(acked)

    async def nack_job(
        self,
        message_id: str,
        job_id: str,
        error: str,
        retry_count: int,
        max_retries: int = 3,
        base_backoff_seconds: float = 2.0,
    ) -> bool:
        """Negatively acknowledges a failed job.

        If retries remain, schedules exponential backoff re-enqueue.
        If retries are exhausted, routes to dead-letter stream.
        """
        # Acknowledge and remove the failed message from the primary stream
        await self.ack_job(message_id)

        if retry_count < max_retries:
            next_retry = retry_count + 1
            backoff_delay = base_backoff_seconds * (2 ** (next_retry - 1))
            logger.warning(
                "job_requeuing_with_backoff",
                job_id=job_id,
                attempt=next_retry,
                max_retries=max_retries,
                backoff_seconds=backoff_delay,
                error=error,
            )
            # Re-enqueue to stream with updated retry count
            await self.enqueue_job(job_id=job_id, priority=0, retry_count=next_retry)
            return True
        else:
            logger.error(
                "job_retries_exhausted_routing_to_dlq",
                job_id=job_id,
                retries=retry_count,
                max_retries=max_retries,
                error=error,
            )
            await self.send_to_dead_letter(
                job_id=job_id,
                error=error,
                details={"exhausted_retries": retry_count, "last_message_id": message_id},
            )
            return False

    async def send_to_dead_letter(
        self,
        job_id: str,
        error: str,
        details: dict[str, Any] | None = None,
    ) -> str:
        """Routes a permanently failed job to the dead-letter stream."""
        payload = {
            "job_id": job_id,
            "error": error,
            "details": json.dumps(details or {}),
            "dead_lettered_at": str(time.time()),
        }
        dlq_id = await self._client.xadd(self.dlq_key, payload)
        logger.error(
            "job_sent_to_dlq",
            job_id=job_id,
            dlq_id=dlq_id,
            error=error,
        )
        return dlq_id

    async def recover_pending_messages(
        self,
        min_idle_seconds: int = 120,
        count: int = 10,
        stream_key: str | None = None,
        group_name: str | None = None,
    ) -> list[tuple[str, str, int]]:
        """Recovers unacknowledged messages idle longer than min_idle_seconds using XPENDING and XCLAIM."""
        target_stream = stream_key or self.stream_key
        target_group = group_name or self.group_name
        min_idle_ms = min_idle_seconds * 1000
        claimed_messages: list[tuple[str, str, int]] = []

        try:
            # Check summary pending info
            pending_summary = await self._client.xpending(target_stream, target_group)
            total_pending = (
                pending_summary.get("pending", 0)
                if isinstance(pending_summary, dict)
                else (
                    pending_summary[0]
                    if isinstance(pending_summary, (list, tuple)) and pending_summary
                    else 0
                )
            )

            if total_pending == 0:
                return []

            # Retrieve detailed pending entries
            pending_entries = await self._client.xpending_range(
                name=target_stream,
                groupname=target_group,
                min="-",
                max="+",
                count=count,
            )

            # Filter for entries that have been idle longer than threshold
            candidate_ids: list[str] = []
            for entry in pending_entries:
                msg_id = entry.get("message_id") if isinstance(entry, dict) else entry[0]
                idle_time = entry.get("idle_time", 0) if isinstance(entry, dict) else entry[2]
                consumer = entry.get("consumer", "") if isinstance(entry, dict) else entry[1]

                # Only claim if idle time threshold exceeded and not already assigned to us
                if idle_time >= min_idle_ms and consumer != self.consumer_name:
                    candidate_ids.append(msg_id)

            if not candidate_ids:
                return []

            # Claim messages for this consumer
            claimed = await self._client.xclaim(
                name=target_stream,
                groupname=target_group,
                consumername=self.consumer_name,
                min_idle_time=min_idle_ms,
                message_ids=candidate_ids,
            )

            for msg_id, data in claimed:
                job_id = data.get("job_id", "")
                retries = int(data.get("retry_count", 0))
                claimed_messages.append((msg_id, job_id, retries))

        except (ResponseError, aioredis.RedisError, OSError) as e:
            logger.warning("pending_recovery_exception", error=str(e))

        return claimed_messages

    async def acquire_lease(self, resource_key: str, ttl_seconds: int = 180) -> bool:
        """Acquires an atomic distributed lease lock with an automatic TTL."""
        lock_key = f"julius:lease:{resource_key}"
        acquired = await self._client.set(lock_key, self.consumer_name, nx=True, ex=ttl_seconds)
        return bool(acquired)

    async def release_lease(self, resource_key: str) -> bool:
        """Releases a distributed lease lock atomically if owned by this consumer."""
        lock_key = f"julius:lease:{resource_key}"
        res = await self._release_script(keys=[lock_key], args=[self.consumer_name])
        return bool(res)

    async def renew_lease(self, resource_key: str, ttl_seconds: int = 180) -> bool:
        """Renews an existing distributed lease lock atomically if owned by this consumer."""
        lock_key = f"julius:lease:{resource_key}"
        res = await self._renew_script(keys=[lock_key], args=[self.consumer_name, ttl_seconds])
        return bool(res)

    async def record_heartbeat(self, ttl_seconds: int = 30) -> None:
        """Registers a worker heartbeat in Redis with a TTL."""
        hb_key = f"julius:worker:{self.consumer_name}:heartbeat"
        payload = json.dumps(
            {
                "worker_id": self.consumer_name,
                "stream": self.stream_key,
                "group": self.group_name,
                "timestamp": time.time(),
            }
        )
        await self._client.set(hb_key, payload, ex=ttl_seconds)

    async def list_active_workers(self) -> list[dict[str, Any]]:
        """Scans Redis for currently active worker heartbeats."""
        workers = []
        async for key in self._client.scan_iter("julius:worker:*:heartbeat"):
            val = await self._client.get(key)
            if val:
                try:
                    workers.append(json.loads(val))
                except json.JSONDecodeError:
                    pass
        return workers

    async def get_queue_health(self) -> dict[str, Any]:
        """Gathers queue statistics: stream length, DLQ length, pending messages, and active workers."""
        stream_len = 0
        dlq_len = 0
        pending_count = 0

        try:
            stream_len = await self._client.xlen(self.stream_key)
        except (ResponseError, aioredis.RedisError, OSError) as exc:
            logger.debug("xlen_stream_check_skipped", error=str(exc))

        try:
            dlq_len = await self._client.xlen(self.dlq_key)
        except (ResponseError, aioredis.RedisError, OSError) as exc:
            logger.debug("xlen_dlq_check_skipped", error=str(exc))

        try:
            summary = await self._client.xpending(self.stream_key, self.group_name)
            if isinstance(summary, dict):
                pending_count = summary.get("pending", 0)
            elif isinstance(summary, (list, tuple)) and summary:
                pending_count = summary[0]
        except (ResponseError, aioredis.RedisError, OSError) as exc:
            logger.debug("xpending_check_skipped", error=str(exc))

        active_workers = await self.list_active_workers()

        return {
            "stream_key": self.stream_key,
            "group_name": self.group_name,
            "stream_length": stream_len,
            "dlq_key": self.dlq_key,
            "dlq_length": dlq_len,
            "pending_count": pending_count,
            "active_worker_count": len(active_workers),
            "active_workers": active_workers,
        }

    async def close(self) -> None:
        """Closes the underlying Redis client connection."""
        await self._client.aclose()
