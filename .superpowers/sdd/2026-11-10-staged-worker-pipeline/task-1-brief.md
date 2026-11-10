# Task 1 Brief: Job Domain Model - Add `PENDING` State & Transition Machine

**Files:**
- Modify: `src/julius/domain/models/job.py:13-75`
- Test: `tests/unit/test_job_domain_model.py`

**Interfaces:**
- Consumes: None
- Produces: `JobStatus.PENDING`, updated `VALID_TRANSITIONS` mapping where `PENDING -> {DOWNLOADING, CANCELLED, FAILED}`.

### Steps:
- [ ] **Step 1: Write failing unit test for `JobStatus.PENDING`**

Create `tests/unit/test_job_domain_model.py`:
```python
from julius.domain.models.job import JobEntity, JobStatus

def test_job_pending_initial_state():
    job = JobEntity(id="job-test-1", source_url="https://youtu.be/dummy")
    assert job.status == JobStatus.PENDING
    assert job.current_stage == "Waiting for available worker..."
    assert not job.status.is_terminal

def test_job_pending_to_downloading_transition():
    job = JobEntity(id="job-test-2", source_url="https://youtu.be/dummy")
    job.transition_to(JobStatus.DOWNLOADING, stage="Downloading source media")
    assert job.status == JobStatus.DOWNLOADING

def test_job_queued_alias_compatibility():
    assert JobStatus.QUEUED == JobStatus.PENDING
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\pytest tests/unit/test_job_domain_model.py -v`

- [ ] **Step 3: Update `src/julius/domain/models/job.py`**

Make `PENDING` a primary enum value in `JobStatus` and update `VALID_TRANSITIONS`:
```python
class JobStatus(str, Enum):
    PENDING = "PENDING"
    DOWNLOADING = "DOWNLOADING"
    PREPARING_AUDIO = "PREPARING_AUDIO"  # Retained for legacy compatibility
    TRANSCRIBING = "TRANSCRIBING"
    ANALYZING = "ANALYZING"
    RENDERING = "RENDERING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"

    QUEUED = "PENDING"
```
In `VALID_TRANSITIONS`:
```python
VALID_TRANSITIONS: dict[JobStatus, set[JobStatus]] = {
    JobStatus.PENDING: {JobStatus.DOWNLOADING, JobStatus.CANCELLED, JobStatus.FAILED},
    JobStatus.DOWNLOADING: {
        JobStatus.PREPARING_AUDIO,
        JobStatus.TRANSCRIBING,
        JobStatus.CANCELLED,
        JobStatus.FAILED,
    },
    ...
```
In `JobEntity`:
```python
    status: JobStatus = Field(
        default=JobStatus.PENDING, description="Current execution state"
    )
    current_stage: str = Field(
        default="Waiting for available worker...",
        description="Human-readable sub-phase label within active stage",
    )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\pytest tests/unit/test_job_domain_model.py -v`

- [ ] **Step 5: Run existing unit tests to ensure no regressions**

Run: `.venv\Scripts\pytest tests/unit/test_job_entity.py -v` (if exists) or other domain unit tests.

- [ ] **Step 6: Commit**

```bash
git add src/julius/domain/models/job.py tests/unit/test_job_domain_model.py
git commit -m "feat(domain): add first-class PENDING job status and transitions"
```

