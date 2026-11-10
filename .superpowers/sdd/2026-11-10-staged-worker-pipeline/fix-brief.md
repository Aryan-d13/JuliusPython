# Fix Brief: Final Code Review Remediation

**Items to Fix:**

1. **Implement `JobStatus._missing_` in `src/julius/domain/models/job.py`:**
```python
    @classmethod
    def _missing_(cls, value: object) -> Any:
        if isinstance(value, str):
            val_upper = value.upper()
            if val_upper == "QUEUED":
                return cls.PENDING
            if val_upper == "INGESTING":
                return cls.DOWNLOADING
        return None
```

2. **Idempotent Download Stage Transition in `src/julius/workers/worker.py`:**
In `_execute_download_stage()`:
Guard `transition_to(JobStatus.DOWNLOADING)`:
```python
if job.status != JobStatus.DOWNLOADING:
    job.transition_to(
        JobStatus.DOWNLOADING,
        progress=0.05,
        stage="Downloading source media",
    )
    await self.repository.update(job)
    await self._emit_event(job, "STAGE_PROGRESS")
```

3. **Remove Redundant `ensure_stage_group_exists` on Each Poll in `src/julius/infrastructure/queue/redis_queue.py`:**
In `dequeue_stage_message()`, do not call `await self.ensure_stage_group_exists(stage)` unconditionally on every single poll iteration. Let the existing `NOGROUP` handler or startup group creation handle it.

4. **Update Legacy Test Assertions:**
Update the 10 legacy tests asserting `QUEUED`, `audio_16k_normalized.wav`, or `pcm_s16le` to accept the new `PENDING` state and direct media ingestion:
- `tests/unit/test_api_jobs.py` (`test_submit_job_url_success`, `test_get_job_by_id`): assert `data["status"] in ("PENDING", "QUEUED")`.
- `tests/unit/test_api_events.py` (`test_sse_stream_initial_snapshot`): assert `"PENDING"` in snapshot.
- `tests/unit/test_api_upload.py` (`test_upload_job_success_multipart`, `test_submit_job_with_file_upload`): assert `data["status"] in ("PENDING", "QUEUED")`.
- `tests/unit/test_api_metrics.py` (`test_prometheus_metrics_endpoint`): accept `status="PENDING"` or `status="QUEUED"`.
- `tests/unit/test_cli.py`:
  - `test_cli_ingest_command`: assert probe output path without requiring `audio_16k_normalized.wav`.
  - `test_cli_jobs_submit_and_list_and_status`: assert `PENDING` in table output.
- `tests/integration/test_api_e2e.py`: assert `job_data["status"] in ("PENDING", "QUEUED")`.
- `tests/integration/test_ingestion_workflow.py`: assert media properties without requiring `codec_name == "pcm_s16le"`.

5. **Verify Full Test Suite:**
Run: `.venv\Scripts\pytest tests/unit tests/integration -v`
Ensure all tests pass.

