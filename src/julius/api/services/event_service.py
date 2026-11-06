"""Real-time Event Broadcasting and Server-Sent Events (SSE) Service.

Publishes pipeline lifecycle events via Redis Pub/Sub and streams SSE payloads
with event IDs, keep-alive heartbeats, reconnection support, and sanitized payloads.
"""

import asyncio
import json
import re
import time
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
from typing import Any

import redis.asyncio as aioredis

from julius.config.settings import Settings, get_settings
from julius.core.logging import get_logger
from julius.domain.interfaces.repository import IJobRepository
from julius.domain.models.job import JobEntity

logger = get_logger("julius.api.events")

PATH_REGEX = re.compile(r"([A-Za-z]:\\[\w\.\-\\\/]+|/[a-zA-Z0-9_\.\-]+/[a-zA-Z0-9_\.\-\/]+)")


def sanitize_diagnostics(val: Any) -> Any:
    """Recursively masks internal absolute filesystem paths and sensitive tokens."""
    if isinstance(val, str):
        # Mask absolute drive and directory paths
        return PATH_REGEX.sub("[sanitized_path]", val)
    if isinstance(val, dict):
        cleaned = {}
        for k, v in val.items():
            if any(secret in k.lower() for secret in ("key", "token", "secret", "password")):
                cleaned[k] = "******"
            else:
                cleaned[k] = sanitize_diagnostics(v)
        return cleaned
    if isinstance(val, list):
        return [sanitize_diagnostics(item) for item in val]
    return val


class EventService:
    """Manages Redis Pub/Sub event broadcasting and Server-Sent Events streams."""

    def __init__(
        self,
        redis_client: aioredis.Redis | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._redis = redis_client
        self._loop: asyncio.AbstractEventLoop | None = None

    def _get_redis(self) -> aioredis.Redis:
        """Returns active redis client, reconnecting if current loop changed or closed."""
        try:
            current_loop = asyncio.get_running_loop()
        except RuntimeError:
            current_loop = None

        if self._redis is not None and (
            self._loop is None
            or self._loop.is_closed()
            or (current_loop and self._loop is not current_loop)
        ):
            self._redis = None

        if self._redis is None:
            self._redis = aioredis.from_url(
                self.settings.redis_url,
                decode_responses=True,
                protocol=2,
            )
            self._loop = current_loop
        return self._redis

    async def publish_event(
        self,
        job_id: str,
        event_type: str,
        status: str,
        current_stage: str | None = None,
        stage_progress: float = 0.0,
        data: dict[str, Any] | None = None,
    ) -> None:
        """Publishes an event message to the job's dedicated Redis Pub/Sub channel."""
        channel = f"julius:events:{job_id}"
        payload = {
            "job_id": job_id,
            "event_type": event_type,
            "status": status,
            "current_stage": current_stage,
            "stage_progress": round(stage_progress, 4),
            "timestamp": datetime.now(UTC).isoformat(),
            "data": sanitize_diagnostics(data),
        }
        client = self._get_redis()
        await client.publish(channel, json.dumps(payload))
        logger.debug(
            "event_published_to_redis", channel=channel, event_type=event_type, status=status
        )

    async def subscribe_sse_stream(
        self,
        job_id: str,
        repository: IJobRepository,
        last_event_id: str | None = None,
        heartbeat_interval_seconds: float = 10.0,
    ) -> AsyncGenerator[str, None]:
        """Subscribes to job events and yields RFC-compliant Server-Sent Events strings."""
        event_counter = int(last_event_id) if (last_event_id and last_event_id.isdigit()) else 0
        channel_name = f"julius:events:{job_id}"

        # Step 1: Initial state snapshot
        job: JobEntity | None = await repository.get_by_id(job_id)
        if job is None:
            event_counter += 1
            yield (
                f"id: {event_counter}\n"
                f"event: ERROR\n"
                f"data: {json.dumps({'error': 'Job not found', 'job_id': job_id})}\n\n"
            )
            return

        # Step 2: Subscribe to Redis Pub/Sub before yielding snapshot if not terminal
        pubsub = None
        if not job.status.is_terminal:
            client = self._get_redis()
            pubsub = client.pubsub()
            await pubsub.subscribe(channel_name)
            logger.info("sse_client_connected", job_id=job_id, channel=channel_name)

        # Initial state snapshot
        event_counter += 1
        initial_data = {
            "job_id": job.id,
            "event_type": "SNAPSHOT",
            "status": job.status.value,
            "current_stage": job.current_stage,
            "stage_progress": job.stage_progress,
            "retry_count": job.retry_count,
            "timestamp": datetime.now(UTC).isoformat(),
            "data": {
                "clips_count": len(job.clips),
                "error_message": sanitize_diagnostics(job.error_message),
            },
        }
        yield (f"id: {event_counter}\nevent: SNAPSHOT\ndata: {json.dumps(initial_data)}\n\n")

        # If job is already terminal, end stream immediately
        if job.status.is_terminal:
            event_counter += 1
            yield (
                f"id: {event_counter}\n"
                f"event: END\n"
                f"data: {json.dumps({'job_id': job.id, 'status': job.status.value})}\n\n"
            )
            return

        last_heartbeat = time.time()

        try:
            while True:
                # Non-blocking poll message with 1s timeout
                message = await pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=1.0,
                )

                if message and message.get("type") == "message":
                    raw_data = message.get("data")
                    if raw_data:
                        try:
                            parsed = json.loads(raw_data)
                            event_type = parsed.get("event_type", "MESSAGE")
                            event_counter += 1
                            yield (
                                f"id: {event_counter}\n"
                                f"event: {event_type}\n"
                                f"data: {json.dumps(parsed)}\n\n"
                            )

                            if parsed.get("status") in ("COMPLETED", "FAILED", "CANCELLED"):
                                # Terminal event reached: close stream cleanly
                                event_counter += 1
                                yield (
                                    f"id: {event_counter}\n"
                                    f"event: END\n"
                                    f"data: {json.dumps({'job_id': job_id, 'status': parsed.get('status')})}\n\n"
                                )
                                break
                        except json.JSONDecodeError:
                            pass

                # Check if heartbeat is due
                now = time.time()
                if now - last_heartbeat >= heartbeat_interval_seconds:
                    yield ": ping\n\n"
                    last_heartbeat = now

                    # Fallback check on database state in case pub/sub event was missed
                    fresh_job = await repository.get_by_id(job_id)
                    if fresh_job and fresh_job.status.is_terminal:
                        event_counter += 1
                        yield (
                            f"id: {event_counter}\n"
                            f"event: {fresh_job.status.value}\n"
                            f"data: {json.dumps({'job_id': job_id, 'status': fresh_job.status.value})}\n\n"
                        )
                        break

                await asyncio.sleep(0.05)

        except asyncio.CancelledError:
            logger.info("sse_client_disconnected", job_id=job_id)
        finally:
            try:
                await pubsub.unsubscribe(channel_name)
                await pubsub.aclose()
            except Exception as e:  # noqa: BLE001
                logger.debug("pubsub_close_error", error=str(e))

    async def close(self) -> None:
        """Closes the Redis client connection."""
        if self._redis is not None:
            await self._redis.aclose()
            self._redis = None
