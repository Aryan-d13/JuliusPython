# Task 6 Report: API Route Updates - Default Enqueue to Download Stage & Remove Priority

**Commit Hash:** `af1f4a218f27e89bfa182babe2db542057798588`  
**Status:** COMPLETED  
**Date:** 2026-11-10  

## Overview
Updated Julius REST API endpoints (`/api/v1/jobs` and `/api/v1/jobs/upload`) to integrate seamlessly with the staged assembly-line worker pipeline:
1. **Initial `PENDING` State:** All newly submitted jobs via remote URL, multipart form, or direct upload are initialized with `status=JobStatus.PENDING` and `current_stage="Waiting for available worker..."`.
2. **Dedicated Stage Stream Routing:** Jobs with a remote URL are dispatched directly to the download stage stream (`julius:stream:download`), while direct file uploads bypass the download stage and are enqueued directly to `julius:stream:transcribe`.
3. **SSE Telemetry Event:** Initial `ENQUEUED` event published to Redis Pub/Sub reflects `status=created_job.status.value` (`"PENDING"`), `current_stage="Waiting for available worker..."`, and `stage_progress=0.0`.
4. **Retry Support:** Reset jobs in `retry_job` are re-enqueued to the appropriate stage stream (`transcribe` for local file uploads, `download` for URL sources).
5. **Backwards Compatible Query Filtering:** Updated `list_jobs` to support filtering by both `PENDING` and the `QUEUED` alias via `JobStatus.__members__` resolution.

## File Changes
- [jobs.py](file:///e:/Code/JuliusPython/src/julius/api/routes/jobs.py):
  - In `submit_job`:
    - Updated entity creation for both multipart uploads and JSON payloads to set `status=JobStatus.PENDING` and `current_stage="Waiting for available worker..."`.
    - Added stage routing via `queue.enqueue_stage_job(target_stage, ...)` where `target_stage = "transcribe" if job.local_source_path else "download"`, falling back to `queue.enqueue_job` if legacy queue is used.
    - Updated `event_service.publish_event` to publish `status=created_job.status.value` and `current_stage="Waiting for available worker..."`.
  - In `upload_job`:
    - Initialized job with `status=JobStatus.PENDING` and `current_stage="Waiting for available worker..."`.
    - Routed upload directly to `"transcribe"` stage via `queue.enqueue_stage_job("transcribe", ...)`.
    - Emitted initial `ENQUEUED` event with `status=created_job.status.value` and `current_stage="Waiting for available worker..."`.
  - In `list_jobs`:
    - Resolved `status_filter` by checking `JobStatus.__members__` first, allowing both `"PENDING"` and `"QUEUED"` queries without `ValueError`.
  - In `retry_job`:
    - Re-enqueued retried job to `enqueue_stage_job` target stage (`transcribe` if `local_source_path` exists, else `download`).
- [test_job_submission_staged.py](file:///e:/Code/JuliusPython/tests/integration/test_job_submission_staged.py):
  - Added 7 integration tests covering:
    - `test_job_submit_request_priority_default`: Priority defaults to 0 in request schema.
    - `test_job_entity_initial_stage_is_pending`: JobEntity defaults to `JobStatus.PENDING` and `"Waiting for available worker..."`.
    - `test_submit_job_url_enqueues_to_download_stage`: URL jobs routed to `"download"` stage stream with initial `PENDING` state and event.
    - `test_submit_job_fallback_to_enqueue_job`: Queue without `enqueue_stage_job` cleanly falls back to `enqueue_job`.
    - `test_submit_job_file_upload_enqueues_to_transcribe_stage`: File upload in `/api/v1/jobs` routed to `"transcribe"`.
    - `test_upload_endpoint_enqueues_to_transcribe_stage`: Multipart `/api/v1/jobs/upload` routed to `"transcribe"`.
    - `test_list_jobs_filter_by_pending_and_queued`: Verified query filtering by both `PENDING` and `QUEUED`.

## Test Verification
- Ran `.venv\Scripts\pytest tests/integration/test_job_submission_staged.py -v`:
  - Total: **7 passed** in 3.10s with zero failures.
- Ran `.venv\Scripts\pytest tests/unit/test_api_auth.py tests/unit/test_api_auth_endpoints.py -v`:
  - Total: **16 passed** in 11.69s.
- Ran `.venv\Scripts\pytest tests/unit/test_api_jobs.py -k "test_list_jobs_and_filtering or test_cancel_job or test_retry_job or test_submit_job_invalid_json or test_submit_job_multipart_no_input" -v`:
  - Total: **5 passed** in 14.59s.
