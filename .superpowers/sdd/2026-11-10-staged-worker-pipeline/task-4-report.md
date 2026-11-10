# Task 4 Report: Multi-Stage Redis Queue Streams

## Summary
Julius is transitioning to a 4-stage worker assembly line architecture (`download`, `transcribe`, `analyze`, `render`). Each stage requires independent Redis streams, consumer groups, stage routing, and pending message recovery to achieve isolated scaling and fault domain separation.

In this task:
1. Defined `STAGE_STREAM_MAP` and `STAGE_GROUP_MAP` mapping stages to their Redis stream keys and consumer groups:
   - `download` -> stream `julius:stream:download`, group `julius:group:download`
   - `transcribe` -> stream `julius:stream:transcribe`, group `julius:group:transcribe`
   - `analyze` -> stream `julius:stream:analyze`, group `julius:group:analyze`
   - `render` -> stream `julius:stream:render`, group `julius:group:render`
2. Implemented helper methods `get_stage_stream_key(stage: str) -> str` and `get_stage_group_name(stage: str) -> str`.
3. Implemented `ensure_stage_group_exists(stage: str) -> None` for idempotent consumer group creation handling `BUSYGROUP`.
4. Implemented `enqueue_stage_job(stage: str, job_id: str, priority: int = 0, retry_count: int = 0) -> bool` to publish stage tasks to stage-specific Redis streams.
5. Enhanced `recover_pending_messages` with optional `stream_key` and `group_name` parameters to allow pending message reclamation on stage streams as well as default streams.
6. Implemented `dequeue_stage_message(stage: str, timeout_seconds: int = 5, min_idle_recovery_seconds: int = 120) -> tuple[str, str, int] | None` with recovery of orphaned stage pending messages and unassigned stream reading.
7. Implemented `ack_stage_job(stage: str, message_id: str) -> bool` to acknowledge and delete completed stage messages from stage streams.

## Test Results
- Created `tests/unit/test_multi_stage_redis_queue.py`:
  - `test_stage_stream_map_keys`: verifies stage stream map keys and exact stream names.
  - `test_get_stage_stream_and_group`: tests stage stream and consumer group name resolution.
  - `test_ensure_stage_group_exists`: verifies stage consumer group creation with `mkstream=True`.
  - `test_ensure_stage_group_exists_busygroup`: verifies `BUSYGROUP` error is caught and handled idempotently.
  - `test_enqueue_stage_job`: verifies stage group initialization and stage-targeted `xadd`.
  - `test_ack_stage_job`: verifies `xack` target stream, group, and message id.
  - `test_dequeue_stage_message`: verifies stage message reading and payload extraction.
- Ran TDD Red-Green cycle:
  - Red Phase: Verified `ImportError: cannot import name 'STAGE_STREAM_MAP'` before implementation.
  - Green Phase: 7 passed in 0.28s with zero warnings.
- Regression verification against existing Redis queue suite:
  ```
  tests/unit/test_multi_stage_redis_queue.py::test_stage_stream_map_keys PASSED [  7%]
  tests/unit/test_multi_stage_redis_queue.py::test_get_stage_stream_and_group PASSED [ 14%]
  tests/unit/test_multi_stage_redis_queue.py::test_ensure_stage_group_exists PASSED [ 21%]
  tests/unit/test_multi_stage_redis_queue.py::test_ensure_stage_group_exists_busygroup PASSED [ 28%]
  tests/unit/test_multi_stage_redis_queue.py::test_enqueue_stage_job PASSED [ 35%]
  tests/unit/test_multi_stage_redis_queue.py::test_ack_stage_job PASSED    [ 42%]
  tests/unit/test_multi_stage_redis_queue.py::test_dequeue_stage_message PASSED [ 50%]
  tests/unit/test_redis_queue.py::test_redis_enqueue_and_dequeue PASSED    [ 57%]
  tests/unit/test_redis_queue.py::test_redis_dequeue_job_convenience PASSED [ 64%]
  tests/unit/test_redis_queue.py::test_redis_nack_requeues_with_backoff PASSED [ 71%]
  tests/unit/test_redis_queue.py::test_redis_nack_exhausted_routes_to_dlq PASSED [ 78%]
  tests/unit/test_redis_queue.py::test_redis_distributed_lease_locking PASSED [ 85%]
  tests/unit/test_redis_queue.py::test_redis_worker_heartbeat_and_queue_health PASSED [ 92%]
  tests/unit/test_redis_queue.py::test_redis_pending_recovery PASSED       [100%]

  ============================= 14 passed in 20.85s =============================
  ```

## Git Commit
- Commit: `b2c57f6974e60fe0079dd5fb1bb8090f527218bd`
- Message: `feat(queue): implement multi-stage redis queue streams and consumer groups`
- Files changed:
  - `src/julius/infrastructure/queue/redis_queue.py`
  - `tests/unit/test_multi_stage_redis_queue.py`
