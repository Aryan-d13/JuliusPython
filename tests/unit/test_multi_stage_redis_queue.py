import pytest
from unittest.mock import AsyncMock, MagicMock
from redis.exceptions import ResponseError
from julius.infrastructure.queue.redis_queue import (
    RedisTaskQueue,
    STAGE_STREAM_MAP,
    STAGE_GROUP_MAP,
)


def test_stage_stream_map_keys():
    assert "download" in STAGE_STREAM_MAP
    assert "transcribe" in STAGE_STREAM_MAP
    assert "analyze" in STAGE_STREAM_MAP
    assert "render" in STAGE_STREAM_MAP
    assert STAGE_STREAM_MAP["download"] == "julius:stream:download"
    assert STAGE_STREAM_MAP["transcribe"] == "julius:stream:transcribe"
    assert STAGE_STREAM_MAP["analyze"] == "julius:stream:analyze"
    assert STAGE_STREAM_MAP["render"] == "julius:stream:render"


def test_get_stage_stream_and_group():
    mock_client = MagicMock()
    queue = RedisTaskQueue(client=mock_client)
    assert queue.get_stage_stream_key("download") == "julius:stream:download"
    assert queue.get_stage_stream_key("transcribe") == "julius:stream:transcribe"
    assert queue.get_stage_group_name("download") == "julius:group:download"
    assert queue.get_stage_group_name("render") == "julius:group:render"


@pytest.mark.asyncio
async def test_ensure_stage_group_exists():
    mock_client = AsyncMock()
    mock_client.register_script = MagicMock()
    queue = RedisTaskQueue(client=mock_client)

    await queue.ensure_stage_group_exists("download")
    mock_client.xgroup_create.assert_awaited_once_with(
        name="julius:stream:download",
        groupname="julius:group:download",
        id="0",
        mkstream=True,
    )


@pytest.mark.asyncio
async def test_ensure_stage_group_exists_busygroup():
    mock_client = AsyncMock()
    mock_client.register_script = MagicMock()
    mock_client.xgroup_create.side_effect = ResponseError("BUSYGROUP Consumer Group name already exists")
    queue = RedisTaskQueue(client=mock_client)

    # Should not raise exception
    await queue.ensure_stage_group_exists("transcribe")
    mock_client.xgroup_create.assert_awaited_once()


@pytest.mark.asyncio
async def test_enqueue_stage_job():
    mock_client = AsyncMock()
    mock_client.register_script = MagicMock()
    mock_client.xadd.return_value = "1000-0"
    queue = RedisTaskQueue(client=mock_client)
    queue.ensure_stage_group_exists = AsyncMock()

    ok = await queue.enqueue_stage_job("download", "job-123", priority=0)
    assert ok is True
    queue.ensure_stage_group_exists.assert_awaited_once_with("download")
    mock_client.xadd.assert_awaited_once()
    args, kwargs = mock_client.xadd.call_args
    assert args[0] == "julius:stream:download"
    assert kwargs["fields"]["job_id"] == "job-123"


@pytest.mark.asyncio
async def test_ack_stage_job():
    mock_client = AsyncMock()
    mock_client.register_script = MagicMock()
    mock_client.xack.return_value = 1
    queue = RedisTaskQueue(client=mock_client)

    ok = await queue.ack_stage_job("download", "1000-0")
    assert ok is True
    mock_client.xack.assert_awaited_once_with(
        "julius:stream:download", "julius:group:download", "1000-0"
    )


@pytest.mark.asyncio
async def test_dequeue_stage_message():
    mock_client = AsyncMock()
    mock_client.register_script = MagicMock()
    mock_client.xpending.return_value = {"pending": 0}
    mock_client.xreadgroup.return_value = [
        (
            "julius:stream:analyze",
            [("1001-0", {"job_id": "job-456", "retry_count": "1"})],
        )
    ]
    queue = RedisTaskQueue(client=mock_client)
    queue.ensure_stage_group_exists = AsyncMock()

    result = await queue.dequeue_stage_message("analyze", timeout_seconds=2)
    assert result is not None
    msg_id, job_id, retry_count = result
    assert msg_id == "1001-0"
    assert job_id == "job-456"
    assert retry_count == 1
    queue.ensure_stage_group_exists.assert_awaited_once_with("analyze")
    mock_client.xreadgroup.assert_awaited_once_with(
        groupname="julius:group:analyze",
        consumername=queue.consumer_name,
        streams={"julius:stream:analyze": ">"},
        count=1,
        block=2000,
    )
