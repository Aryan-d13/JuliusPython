# Task 4 Brief: Multi-Stage Redis Queue Streams

**Files:**
- Modify: `src/julius/infrastructure/queue/redis_queue.py`
- Test: `tests/unit/test_multi_stage_redis_queue.py`

**Interfaces:**
- Consumes: Redis streams connection
- Produces:
  - `STAGE_STREAM_MAP = {"download": "julius:stream:download", "transcribe": "julius:stream:transcribe", "analyze": "julius:stream:analyze", "render": "julius:stream:render"}`
  - `get_stage_stream_key(stage: str) -> str`
  - `get_stage_group_name(stage: str) -> str`
  - `ensure_stage_group_exists(stage: str) -> None`
  - `enqueue_stage_job(stage: str, job_id: str, priority: int = 0, retry_count: int = 0) -> bool`
  - `dequeue_stage_message(stage: str, timeout_seconds: int = 5, min_idle_recovery_seconds: int = 120) -> tuple[str, str, int] | None`
  - `ack_stage_job(stage: str, message_id: str) -> bool`

### Steps:
- [ ] **Step 1: Write failing unit test for multi-stage Redis queue**

Create `tests/unit/test_multi_stage_redis_queue.py`:
```python
import pytest
from unittest.mock import AsyncMock, MagicMock
from julius.infrastructure.queue.redis_queue import RedisTaskQueue, STAGE_STREAM_MAP

def test_stage_stream_map_keys():
    assert "download" in STAGE_STREAM_MAP
    assert "transcribe" in STAGE_STREAM_MAP
    assert "analyze" in STAGE_STREAM_MAP
    assert "render" in STAGE_STREAM_MAP
    assert STAGE_STREAM_MAP["download"] == "julius:stream:download"

def test_get_stage_stream_and_group():
    mock_client = MagicMock()
    queue = RedisTaskQueue(client=mock_client)
    assert queue.get_stage_stream_key("download") == "julius:stream:download"
    assert queue.get_stage_stream_key("transcribe") == "julius:stream:transcribe"
    assert queue.get_stage_group_name("download") == "julius:group:download"
    assert queue.get_stage_group_name("render") == "julius:group:render"

@pytest.mark.asyncio
async def test_enqueue_stage_job():
    mock_client = AsyncMock()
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
    mock_client.xack.return_value = 1
    queue = RedisTaskQueue(client=mock_client)

    ok = await queue.ack_stage_job("download", "1000-0")
    assert ok is True
    mock_client.xack.assert_awaited_once_with(
        "julius:stream:download", "julius:group:download", "1000-0"
    )
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\pytest tests/unit/test_multi_stage_redis_queue.py -v`

- [ ] **Step 3: Implement stage routing methods in `src/julius/infrastructure/queue/redis_queue.py`**

1. Define `STAGE_STREAM_MAP` and `STAGE_GROUP_MAP`:
```python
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
```
2. Implement:
   - `get_stage_stream_key(self, stage: str) -> str`
   - `get_stage_group_name(self, stage: str) -> str`
   - `async def ensure_stage_group_exists(self, stage: str) -> None`:
     Creates consumer group on the stage stream idempotently (handling BUSYGROUP).
   - `async def enqueue_stage_job(self, stage: str, job_id: str, priority: int = 0, retry_count: int = 0) -> bool`:
     Calls `ensure_stage_group_exists(stage)` and `xadd(stream_key, payload)`.
   - `async def dequeue_stage_message(self, stage: str, timeout_seconds: int = 5, min_idle_recovery_seconds: int = 120) -> tuple[str, str, int] | None`:
     Pulls next message from `stream_key` using `group_name` with `xreadgroup` (and pending recovery).
   - `async def ack_stage_job(self, stage: str, message_id: str) -> bool`:
     Calls `xack(stream_key, group_name, message_id)`.

- [ ] **Step 4: Run unit tests to verify**

Run: `.venv\Scripts\pytest tests/unit/test_multi_stage_redis_queue.py tests/unit/test_redis_queue.py -v`

- [ ] **Step 5: Commit**

```bash
git add src/julius/infrastructure/queue/redis_queue.py tests/unit/test_multi_stage_redis_queue.py
git commit -m "feat(queue): implement multi-stage redis queue streams and consumer groups"
```

