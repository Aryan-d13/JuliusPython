# Task 5 Brief: Staged Assembly-Line Worker & WorkerPool

**Files:**
- Modify: `src/julius/workers/worker.py`
- Modify: `src/julius/workers/worker_pool.py`
- Modify: `src/julius/cli/main.py:480-550`
- Test: `tests/unit/test_staged_workers.py`

**Interfaces:**
- Consumes: Stage queues from `RedisTaskQueue`
- Produces:
  - `JobWorker.process_stage_job(stage: str, timeout_seconds: int = 5) -> bool`
  - `WorkerPool` launching independent concurrent worker tasks for:
    - `download` (`download_concurrency=2`)
    - `transcribe` (`transcribe_concurrency=1`)
    - `analyze` (`analyze_concurrency=4`)
    - `render` (`render_concurrency=1`)
  - CLI `julius worker start` accepting per-stage concurrency flags.

### Steps:
- [ ] **Step 1: Write failing unit test for `JobWorker.process_stage_job`**

Create `tests/unit/test_staged_workers.py`:
```python
from unittest.mock import AsyncMock, MagicMock
from pathlib import Path
import pytest
from julius.domain.models.job import JobEntity, JobStatus
from julius.workers.worker import JobWorker
from julius.workers.worker_pool import WorkerPool

@pytest.mark.asyncio
async def test_job_worker_process_stage_job_interface():
    repo = AsyncMock()
    queue = AsyncMock()
    worker = JobWorker(worker_id="test-w1", queue=queue, repository=repo)
    assert hasattr(worker, "process_stage_job")

@pytest.mark.asyncio
async def test_worker_pool_stage_concurrency_defaults():
    queue = AsyncMock()
    repo = AsyncMock()
    pool = WorkerPool(
        queue=queue,
        repository=repo,
        download_concurrency=3,
        transcribe_concurrency=1,
        analyze_concurrency=5,
        render_concurrency=2,
    )
    assert pool.download_concurrency == 3
    assert pool.transcribe_concurrency == 1
    assert pool.analyze_concurrency == 5
    assert pool.render_concurrency == 2
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\pytest tests/unit/test_staged_workers.py -v`

- [ ] **Step 3: Update `src/julius/workers/worker.py`**

1. Implement `process_stage_job(self, stage: str, timeout_seconds: int = 5) -> bool`:
   - Dequeue from stage stream using `self.queue.dequeue_stage_message(stage, timeout_seconds)`.
   - Acquire stage lease: `lease_key = f"job:{stage}:{job_id}"`.
   - Heartbeat loop for lease.
   - Dispatch to stage handler:
     - `_execute_download_stage(job, scratch_dir, log)`: runs ingest use case, saves local source path, updates job, enqueues to `transcribe`, acks `download`.
     - `_execute_transcribe_stage(job, scratch_dir, log)`: runs Whisper inference on `source.mp4`, updates job, enqueues to `analyze`, acks `transcribe`.
     - `_execute_analyze_stage(job, scratch_dir, log)`: runs Gemini viral analysis, updates job, enqueues to `render`, acks `analyze`.
     - `_execute_render_stage(job, scratch_dir, log)`: renders clips via FFmpeg/NVENC, updates job to `COMPLETED`, acks `render`.
   - Exception handling: mark job failed if unhandled exception occurs in any stage.
   - Cancellation handling: check `cancellation_requested` and gracefully abort.
2. Preserve `process_one_job()` for backward compatibility.

- [ ] **Step 4: Update `src/julius/workers/worker_pool.py`**

1. In `__init__`, accept per-stage concurrency arguments with clean defaults:
   - `download_concurrency: int = 2`
   - `transcribe_concurrency: int = 1`
   - `analyze_concurrency: int = 4`
   - `render_concurrency: int = 1`
2. Update `_worker_loop(self, worker_index: int, stage: str)` to run:
   ```python
   worker_id = f"{self.queue.consumer_name}-{stage}-{worker_index}"
   worker = self.create_worker(worker_id=worker_id)
   while not self.stop_event.is_set():
       handled = await worker.process_stage_job(stage, timeout_seconds=2)
       if not handled and not self.stop_event.is_set():
           await asyncio.sleep(0.1)
   ```
3. Update `start()` to spawn tasks across all 4 stages:
   ```python
   for i in range(self.download_concurrency):
       self._worker_tasks.append(asyncio.create_task(self._worker_loop(i, "download")))
   for i in range(self.transcribe_concurrency):
       self._worker_tasks.append(asyncio.create_task(self._worker_loop(i, "transcribe")))
   for i in range(self.analyze_concurrency):
       self._worker_tasks.append(asyncio.create_task(self._worker_loop(i, "analyze")))
   for i in range(self.render_concurrency):
       self._worker_tasks.append(asyncio.create_task(self._worker_loop(i, "render")))
   ```

- [ ] **Step 5: Update `src/julius/cli/main.py`**

In `worker_start` CLI command:
Add options:
- `--download-workers`: default 2
- `--transcribe-workers`: default 1
- `--analyze-workers`: default 4
- `--render-workers`: default 1
Pass them to `WorkerPool`.

- [ ] **Step 6: Run tests to verify**

Run: `.venv\Scripts\pytest tests/unit/test_staged_workers.py tests/unit/test_worker_pipeline.py -v`

- [ ] **Step 7: Commit**

```bash
git add src/julius/workers/worker.py src/julius/workers/worker_pool.py src/julius/cli/main.py tests/unit/test_staged_workers.py
git commit -m "feat(workers): implement staged assembly-line worker pool architecture"
```

