# Task 5 Report: Staged Assembly-Line Worker & WorkerPool

**Commit Hash:** `f5dbee5e6030dccc014ff7fd38bf9f936598b168`  
**Status:** COMPLETED  
**Date:** 2026-11-10  

## Overview
Transformed Julius worker architecture from a single monolithic pipeline loop into an asynchronous staged assembly-line pattern (SEDA - Staged Event-Driven Architecture) across four dedicated stages:
1. **Download Stage:** Consumes from `julius:stream:download`, downloads media with dual-stream telemetry, updates `local_source_path` and `media_metadata`, transitions job to `TRANSCRIBING`, enqueues to `julius:stream:transcribe`, and acknowledges the `download` stream message.
2. **Transcribe Stage:** Consumes from `julius:stream:transcribe`, runs Whisper speech-to-text inference directly on `source.mp4` (bypassing WAV extraction / loudnorm), saves `transcript.json`, transitions job to `ANALYZING`, enqueues to `julius:stream:analyze`, and acknowledges the `transcribe` stream message.
3. **Analyze Stage:** Consumes from `julius:stream:analyze`, runs Gemini LLM content intelligence analysis to extract viral clip proposals, transitions job to `RENDERING` (or `COMPLETED` if no clip candidates found), enqueues to `julius:stream:render`, and acknowledges the `analyze` stream message.
4. **Render Stage:** Consumes from `julius:stream:render`, composes vertical 9:16 video clips with ASS subtitles and language-specific copy overlay, transitions job to `COMPLETED`, and acknowledges the `render` stream message.

## File Changes
- [worker.py](file:///e:/Code/JuliusPython/src/julius/workers/worker.py):
  - Added `process_stage_job(self, stage: str, timeout_seconds: int = 5) -> bool` with per-stage distributed lease acquisition (`job:{stage}:{job_id}`), lease heartbeat loop, structured error handling, cancellation detection, and per-stage stream acknowledgement.
  - Added stage handlers: `_execute_download_stage`, `_execute_transcribe_stage`, `_execute_analyze_stage`, and `_execute_render_stage`.
  - Preserved `process_one_job()` and `_execute_pipeline()` for backwards compatibility.
- [worker_pool.py](file:///e:/Code/JuliusPython/src/julius/workers/worker_pool.py):
  - Extended `WorkerPool.__init__` to support per-stage concurrency settings with clean defaults:
    - `download_concurrency: int = 2`
    - `transcribe_concurrency: int = 1`
    - `analyze_concurrency: int = 4`
    - `render_concurrency: int = 1`
  - Updated `_worker_loop` to accept `stage: str | None`, instantiating per-stage workers (`{consumer}-{stage}-{index}`) running `process_stage_job(stage)`.
  - Updated `start()` to spawn dedicated worker tasks per stage queue and create stream consumer groups idempotently.
  - Updated `_janitor_loop` to scan and recover stalled/orphaned pending tasks across all active stage streams.
  - Maintained full backwards compatibility for monolithic worker pools when legacy `concurrency` is explicitly provided.
- [main.py](file:///e:/Code/JuliusPython/src/julius/cli/main.py):
  - Updated CLI command `julius worker start` with flags:
    - `--download-workers` (default 2)
    - `--transcribe-workers` (default 1)
    - `--analyze-workers` (default 4)
    - `--render-workers` (default 1)
    - Retained `--concurrency` (`-c`) as deprecated fallback.
- [test_staged_workers.py](file:///e:/Code/JuliusPython/tests/unit/test_staged_workers.py):
  - Added 10 comprehensive unit tests covering:
    - `test_job_worker_process_stage_job_interface`
    - `test_worker_pool_stage_concurrency_defaults`
    - `test_stage_download_worker_success`
    - `test_stage_transcribe_worker_success`
    - `test_stage_analyze_worker_success`
    - `test_stage_analyze_worker_no_clips_completes`
    - `test_stage_render_worker_success`
    - `test_stage_worker_cancellation`
    - `test_stage_worker_failure`
    - `test_worker_pool_staged_lifecycle`

## Test Verification
- Ran `.venv\Scripts\pytest tests/unit/test_staged_workers.py tests/unit/test_worker_pipeline.py -v`:
  - `tests/unit/test_staged_workers.py`: 10 passed
  - `tests/unit/test_worker_pipeline.py`: 5 passed
  - Total: **15 passed** in 2.49s with zero failures and zero regressions.
