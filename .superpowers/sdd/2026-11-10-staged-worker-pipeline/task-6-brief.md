# Task 6 Brief: API Route Updates - Default Enqueue to Download Stage & Remove Priority

**Files:**
- Modify: `src/julius/api/routes/jobs.py:70-225`
- Test: `tests/integration/test_job_submission_staged.py`

**Interfaces:**
- Consumes: POST `/api/v1/jobs` and POST `/api/v1/jobs/upload`
- Produces: Initial job created with `status=JobStatus.PENDING`, `current_stage="Waiting for available worker..."`, and enqueued to `julius:stream:download` (or `julius:stream:transcribe` if direct file upload).

### Steps:
- [ ] **Step 1: Write integration test for staged job submission**

Create `tests/integration/test_job_submission_staged.py`:
```python
import pytest
from unittest.mock import AsyncMock, MagicMock
from julius.domain.models.job import JobEntity, JobStatus
from julius.api.schemas.jobs import JobSubmitUrlRequest

def test_job_submit_request_priority_default():
    req = JobSubmitUrlRequest(source_url="https://youtu.be/dummy")
    assert req.priority == 0

def test_job_entity_initial_stage_is_pending():
    job = JobEntity(id="job-api-1", source_url="https://youtu.be/dummy")
    assert job.status == JobStatus.PENDING
    assert job.current_stage == "Waiting for available worker..."
```

- [ ] **Step 2: Run test to verify it passes or fails**

Run: `.venv\Scripts\pytest tests/integration/test_job_submission_staged.py -v`

- [ ] **Step 3: Update `src/julius/api/routes/jobs.py`**

1. In `submit_job`:
   - For both multipart form and JSON payloads:
     - Set `status=JobStatus.PENDING`
     - Set `current_stage="Waiting for available worker..."`
     - Enqueue:
       ```python
       if hasattr(queue, "enqueue_stage_job"):
           target_stage = "transcribe" if job.local_source_path else "download"
           await queue.enqueue_stage_job(target_stage, job_id=created_job.id, priority=priority)
       else:
           await queue.enqueue_job(job_id=created_job.id, priority=priority)
       ```
     - Publish event:
       ```python
       await event_service.publish_event(
           job_id=created_job.id,
           event_type="ENQUEUED",
           status=created_job.status.value,
           current_stage="Waiting for available worker...",
           stage_progress=0.0,
       )
       ```
2. In `upload_job`:
   - Set `status=JobStatus.PENDING`
   - Set `current_stage="Waiting for available worker..."`
   - Enqueue to `"transcribe"` stage via `queue.enqueue_stage_job("transcribe", job_id=created_job.id)` if available, else `queue.enqueue_job`.
   - Publish event with `status=created_job.status.value`.

- [ ] **Step 4: Run integration and unit tests**

Run: `.venv\Scripts\pytest tests/integration/test_job_submission_staged.py tests/integration/test_api_e2e.py -v`

- [ ] **Step 5: Commit**

```bash
git add src/julius/api/routes/jobs.py tests/integration/test_job_submission_staged.py
git commit -m "feat(api): enqueue new jobs to staged streams with initial PENDING status"
```

