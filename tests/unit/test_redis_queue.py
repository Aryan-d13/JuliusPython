"""Unit and integration tests for RedisTaskQueue."""

import uuid

import pytest
import redis.asyncio as aioredis

from julius.infrastructure.queue.redis_queue import RedisTaskQueue


@pytest.fixture
async def redis_queue():
    # Use unique stream and consumer group to ensure test isolation
    test_id = uuid.uuid4().hex[:6]
    stream_key = f"test:stream:jobs:{test_id}"
    group_name = f"test:group:workers:{test_id}"
    dlq_key = f"test:stream:dlq:{test_id}"
    consumer_name = f"test-worker-{test_id}"

    client = aioredis.from_url(
        "redis://localhost:6379/0",
        decode_responses=True,
        protocol=2,
    )

    queue = RedisTaskQueue(
        stream_key=stream_key,
        group_name=group_name,
        dlq_key=dlq_key,
        consumer_name=consumer_name,
        client=client,
    )

    try:
        await queue.ensure_group_exists()
        yield queue
    finally:
        # Cleanup test stream keys
        await client.delete(stream_key, dlq_key)
        async for key in client.scan_iter(f"julius:worker:{consumer_name}:*"):
            await client.delete(key)
        async for key in client.scan_iter("julius:lease:test-*"):
            await client.delete(key)
        await queue.close()


@pytest.mark.asyncio
async def test_redis_enqueue_and_dequeue(redis_queue: RedisTaskQueue):
    job_id = "job-queue-001"
    enqueued = await redis_queue.enqueue_job(job_id=job_id, priority=5)
    assert enqueued is True

    # Dequeue
    result = await redis_queue.dequeue_message(timeout_seconds=2)
    assert result is not None
    msg_id, dequeued_job_id, retry_count = result
    assert dequeued_job_id == job_id
    assert retry_count == 0

    # Acknowledge
    acked = await redis_queue.ack_job(msg_id)
    assert acked is True

    # Next dequeue should be None (empty queue)
    empty = await redis_queue.dequeue_message(timeout_seconds=1)
    assert empty is None


@pytest.mark.asyncio
async def test_redis_dequeue_job_convenience(redis_queue: RedisTaskQueue):
    job_id = "job-queue-conv-002"
    await redis_queue.enqueue_job(job_id=job_id)

    dequeued_id = await redis_queue.dequeue_job(timeout_seconds=2)
    assert dequeued_id == job_id


@pytest.mark.asyncio
async def test_redis_nack_requeues_with_backoff(redis_queue: RedisTaskQueue):
    job_id = "job-queue-nack-003"
    await redis_queue.enqueue_job(job_id=job_id, retry_count=0)

    # Dequeue first time
    result = await redis_queue.dequeue_message(timeout_seconds=2)
    assert result is not None
    msg_id, _, retries = result
    assert retries == 0

    # NACK: should requeue with retry_count=1
    requeued = await redis_queue.nack_job(
        message_id=msg_id,
        job_id=job_id,
        error="Temporary connection reset",
        retry_count=retries,
        max_retries=3,
        base_backoff_seconds=0.1,
    )
    assert requeued is True

    # Dequeue second time: should have retry_count=1
    result2 = await redis_queue.dequeue_message(timeout_seconds=2)
    assert result2 is not None
    msg_id2, job_id2, retries2 = result2
    assert job_id2 == job_id
    assert retries2 == 1

    await redis_queue.ack_job(msg_id2)


@pytest.mark.asyncio
async def test_redis_nack_exhausted_routes_to_dlq(redis_queue: RedisTaskQueue):
    job_id = "job-queue-exhaust-004"
    await redis_queue.enqueue_job(job_id=job_id, retry_count=2)

    result = await redis_queue.dequeue_message(timeout_seconds=2)
    assert result is not None
    msg_id, _, retries = result
    assert retries == 2

    # NACK with retries=2 and max_retries=2 -> Exhausted! Routes to DLQ
    requeued = await redis_queue.nack_job(
        message_id=msg_id,
        job_id=job_id,
        error="Persistent fatal error",
        retry_count=retries,
        max_retries=2,
    )
    assert requeued is False

    # Check that DLQ contains the message
    health = await redis_queue.get_queue_health()
    assert health["dlq_length"] == 1

    # Primary queue is now empty
    empty = await redis_queue.dequeue_message(timeout_seconds=1)
    assert empty is None


@pytest.mark.asyncio
async def test_redis_distributed_lease_locking(redis_queue: RedisTaskQueue):
    resource_key = f"test-resource-{uuid.uuid4().hex[:6]}"

    # Acquire lease
    acquired = await redis_queue.acquire_lease(resource_key, ttl_seconds=60)
    assert acquired is True

    # Second acquisition by another consumer should fail
    client2 = aioredis.from_url("redis://localhost:6379/0", decode_responses=True, protocol=2)
    other_queue = RedisTaskQueue(
        stream_key=redis_queue.stream_key,
        group_name=redis_queue.group_name,
        consumer_name="other-worker",
        client=client2,
    )
    try:
        contested = await other_queue.acquire_lease(resource_key, ttl_seconds=60)
        assert contested is False

        # Other consumer cannot release our lock
        released_by_other = await other_queue.release_lease(resource_key)
        assert released_by_other is False

        # Owner can release
        released = await redis_queue.release_lease(resource_key)
        assert released is True

        # Now other worker can acquire
        acquired_now = await other_queue.acquire_lease(resource_key, ttl_seconds=60)
        assert acquired_now is True
        await other_queue.release_lease(resource_key)
    finally:
        await other_queue.close()


@pytest.mark.asyncio
async def test_redis_worker_heartbeat_and_queue_health(redis_queue: RedisTaskQueue):
    await redis_queue.record_heartbeat(ttl_seconds=30)
    health = await redis_queue.get_queue_health()

    assert health["stream_key"] == redis_queue.stream_key
    assert health["active_worker_count"] >= 1
    worker_ids = [w["worker_id"] for w in health["active_workers"]]
    assert redis_queue.consumer_name in worker_ids


@pytest.mark.asyncio
async def test_redis_pending_recovery(redis_queue: RedisTaskQueue):
    # Enqueue a job
    job_id = "job-pending-recovery-005"
    await redis_queue.enqueue_job(job_id=job_id)

    # Consumer A reads the job but crashes / doesn't ACK
    client_a = aioredis.from_url("redis://localhost:6379/0", decode_responses=True, protocol=2)
    queue_a = RedisTaskQueue(
        stream_key=redis_queue.stream_key,
        group_name=redis_queue.group_name,
        consumer_name="worker-crashed-a",
        client=client_a,
    )
    try:
        msg = await queue_a.dequeue_message(timeout_seconds=2)
        assert msg is not None
        msg_id, rec_job_id, _ = msg
        assert rec_job_id == job_id
        # Worker A does NOT ack!
    finally:
        await queue_a.close()

    # Now Consumer B (redis_queue) recovers messages idle for >= 0 seconds
    recovered = await redis_queue.recover_pending_messages(min_idle_seconds=0, count=5)
    assert len(recovered) >= 1
    recovered_msg_id, recovered_job_id, _ = recovered[0]
    assert recovered_job_id == job_id
    assert recovered_msg_id == msg_id

    # Consumer B successfully ACKs
    acked = await redis_queue.ack_job(recovered_msg_id)
    assert acked is True
