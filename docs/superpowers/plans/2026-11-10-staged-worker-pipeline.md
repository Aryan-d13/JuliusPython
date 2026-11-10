# Staged Worker Pipeline & Telemetry Upgrade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transform Julius from a monolithic single-worker pipeline into an asynchronous, staged assembly-line architecture (Download -> Transcribe -> Analyze -> Render) with independent stage queues, native video-to-Whisper ingestion (bypassing the slow audio normalization bottleneck), separate video/audio download telemetry, a first-class `PENDING` job state, and removal of priority input from the UI.

**Architecture:** 
1. **Staged Queue Architecture (SEDA):** Replace the single monolithic worker loop with 4 specialized stage workers consuming from dedicated Redis streams (`julius:stream:download`, `julius:stream:transcribe`, `julius:stream:analyze`, `julius:stream:render`). Each stage worker operates as a factory station with independent concurrency controls (e.g. 2 download, 1 GPU transcribe, 4 LLM analyze, 1 GPU render), preventing pipeline starvation and maximizing hardware resource saturation.
2. **Direct Media Ingestion:** Eliminate the slow CPU-bound FFmpeg `loudnorm` filter and its 120s timeout by passing downloaded media containers (`source.mp4`) directly into `faster-whisper`'s native PyAV audio decoder in RAM.
3. **Dual-Stream Download Telemetry:** Hook into `yt-dlp` stream format inspection to distinguish video DASH downloads from audio DASH downloads, reporting stream-specific progress without UI counter resets.
4. **FIFO & PENDING State:** Introduce a first-class `JobStatus.PENDING` state indicating jobs waiting in Redis for an available download worker, and remove the priority dropdown from the frontend to enforce clean first-come, first-served (FIFO) execution.

**Tech Stack:** FastAPI, Next.js 14 (App Router, Tailwind CSS, Lucide icons), Redis Streams (aioredis / RESP2), CTranslate2 / faster-whisper, Google Gemini API, FFmpeg / NVENC.

---

## Global Constraints

- Preserve all existing CLI commands and test suites (`pytest`, `pnpm build`).
- Do not introduce breaking API response contract changes for existing endpoints (`/api/v1/jobs/{id}`).
- Redis connections must maintain RESP2 compatibility (`protocol=2`) for Windows compatibility.
- All file links must use clickable `file:///` format in reports.
- All task implementations must adhere strictly to TDD (write failing test first, run, implement, run, verify).

---

## File Structure & Responsibilities

| File Path | Action | Responsibility |
| :--- | :--- | :--- |
| `src/julius/domain/models/job.py` | Modify | Add `JobStatus.PENDING` as canonical state; update state transitions and properties. |
| `src/julius/infrastructure/queue/redis_queue.py` | Modify | Support multi-stage stream routing (`download`, `transcribe`, `analyze`, `render`) and stage enqueuing. |
| `src/julius/infrastructure/media/downloader.py` | Modify | Detect video vs audio DASH stream passes in `yt-dlp` and emit stream metadata (`stream_type: "video" \| "audio"`). |
| `src/julius/infrastructure/audio/whisper_engine.py` | Modify | Allow direct ingestion of `.mp4`, `.mkv`, `.webm` without arbitrary RIFF header rejections. |
| `src/julius/application/use_cases/ingest_and_prepare_audio.py` | Modify | Bypass FFmpeg `loudnorm` filter; output `source.mp4` directly as speech source. |
| `src/julius/workers/worker.py` | Modify | Break monolithic pipeline into dedicated stage execution methods (`execute_download_stage`, `execute_transcribe_stage`, `execute_analyze_stage`, `execute_render_stage`). |
| `src/julius/workers/worker_pool.py` | Modify | Launch dedicated stage worker loops for download, transcribe, analyze, and render queues with granular concurrency. |
| `src/julius/cli/main.py` | Modify | Update `julius worker start` CLI options to accept per-stage concurrency flags (`--download-workers`, `--transcribe-workers`, `--analyze-workers`, `--render-workers`). |
| `src/julius/api/routes/jobs.py` | Modify | Set new jobs to `JobStatus.PENDING`, push to `julius:stream:download`, remove priority requirement. |
| `frontend/src/app/(dashboard)/projects/new/page.tsx` | Modify | Remove "Processing Priority" select element and form schema fields. |
| `frontend/src/app/(dashboard)/projects/[id]/page.tsx` | Modify | Add `PENDING` queue banner; update stages to 4 core stages; render dual video/audio download progress without resetting. |
| `frontend/src/app/(dashboard)/projects/page.tsx` | Modify | Add `PENDING` status badge handling. |
| `frontend/src/app/(dashboard)/dashboard/page.tsx` | Modify | Add `PENDING` status badge handling. |

---

## Tasks

### Task 1: Job Domain Model - Add `PENDING` State & Transition Machine

**Files:**
- Modify: `src/julius/domain/models/job.py:13-75`
- Test: `tests/unit/test_job_domain_model.py`

**Interfaces:**
- Consumes: None
- Produces: `JobStatus.PENDING`, updated `VALID_TRANSITIONS` mapping where `PENDING -> {DOWNLOADING, CANCELLED, FAILED}`.

- [ ] **Step 1: Write failing unit test for `JobStatus.PENDING`**

```python
# tests/unit/test_job_domain_model.py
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
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\pytest tests/unit/test_job_domain_model.py -v`
Expected: FAIL (AttributeError or assertion failure because default status is `QUEUED`).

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
Set default `status = JobStatus.PENDING` and `current_stage = "Waiting for available worker..."` in `JobEntity`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\pytest tests/unit/test_job_domain_model.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/julius/domain/models/job.py tests/unit/test_job_domain_model.py
git commit -m "feat(domain): add first-class PENDING job status and transitions"
```

---

### Task 2: Downloader Dual-Stream Telemetry (Video vs Audio DASH Passes)

**Files:**
- Modify: `src/julius/infrastructure/media/downloader.py:173-245`
- Test: `tests/unit/test_downloader_telemetry.py`

**Interfaces:**
- Consumes: `yt_dlp` hook dictionary
- Produces: `progress_callback("INGESTING", fraction, meta)` where `meta` includes:
  - `stream_type: "video" | "audio"`
  - `downloaded_bytes: int`
  - `total_bytes: int`
  - `speed_bps: float`
  - `eta_seconds: float`

- [ ] **Step 1: Write failing unit test for dual-stream detection**

```python
# tests/unit/test_downloader_telemetry.py
from julius.infrastructure.media.downloader import MediaDownloader

def test_downloader_stream_type_detection():
    downloader = MediaDownloader()
    # Video stream hook payload
    video_d = {"status": "downloading", "info_dict": {"vcodec": "av01.0.05M.08", "acodec": "none"}, "downloaded_bytes": 1000, "total_bytes": 5000}
    stream_type_v = downloader._inspect_stream_type(video_d)
    assert stream_type_v == "video"

    # Audio stream hook payload
    audio_d = {"status": "downloading", "info_dict": {"vcodec": "none", "acodec": "mp4a.40.2"}, "downloaded_bytes": 500, "total_bytes": 1000}
    stream_type_a = downloader._inspect_stream_type(audio_d)
    assert stream_type_a == "audio"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\pytest tests/unit/test_downloader_telemetry.py -v`
Expected: FAIL (`AttributeError: 'MediaDownloader' object has no attribute '_inspect_stream_type'`).

- [ ] **Step 3: Implement `_inspect_stream_type` and dual-stream progress smoothing**

In `src/julius/infrastructure/media/downloader.py`:
1. Add `_inspect_stream_type(d: dict) -> str` checking `vcodec` and `acodec`.
2. In `_progress_hook`:
   - Compute `stream_type = self._inspect_stream_type(d)`.
   - Scale video progress across 0.0 to 0.85; scale audio progress across 0.85 to 1.0.
   - Include `stream_type` in `meta` dictionary sent to `progress_callback`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\pytest tests/unit/test_downloader_telemetry.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/julius/infrastructure/media/downloader.py tests/unit/test_downloader_telemetry.py
git commit -m "feat(media): distinguish video and audio DASH streams in download hook"
```

---

### Task 3: Direct Media Ingestion into Whisper (Bypassing `loudnorm` Bottleneck)

**Files:**
- Modify: `src/julius/infrastructure/audio/whisper_engine.py:240-265`
- Modify: `src/julius/application/use_cases/ingest_and_prepare_audio.py:95-140`
- Test: `tests/unit/test_whisper_direct_media.py`

**Interfaces:**
- Consumes: `source.mp4` path
- Produces: `WhisperEngine.transcribe(audio_path=source_path)` accepting video containers directly via PyAV.

- [ ] **Step 1: Write failing unit test for direct MP4 transcription support**

```python
# tests/unit/test_whisper_direct_media.py
from pathlib import Path
import pytest
from julius.infrastructure.audio.whisper_engine import WhisperEngine

@pytest.mark.asyncio
async def test_whisper_engine_accepts_mp4_container():
    engine = WhisperEngine()
    test_mp4 = Path("temp/test_sample.mp4")
    if not test_mp4.exists():
        pytest.skip("Test sample MP4 not present")
    # Verify it does not raise CorruptedAudioError on .mp4 file
    await engine._validate_audio_file(test_mp4)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\pytest tests/unit/test_whisper_direct_media.py -v`
Expected: FAIL (`CorruptedAudioError: Audio file does not have a recognized audio container header`).

- [ ] **Step 3: Modify `WhisperEngine` and `IngestAndPrepareAudioUseCase`**

1. In `src/julius/infrastructure/audio/whisper_engine.py`:
   - Update `_validate_audio_file` or header checks to permit media containers (`.mp4`, `.mkv`, `.webm`, `.m4a`, `.wav`, `.mp3`).
2. In `src/julius/application/use_cases/ingest_and_prepare_audio.py`:
   - Remove the execution of `self.audio_extractor.extract_and_normalize(...)` and `measure_loudness(...)`.
   - Set `audio_wav_path = local_source_path` directly.
   - Return `IngestionResult` immediately after probing completes.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\pytest tests/unit/test_whisper_direct_media.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/julius/infrastructure/audio/whisper_engine.py src/julius/application/use_cases/ingest_and_prepare_audio.py tests/unit/test_whisper_direct_media.py
git commit -m "perf(audio): bypass ffmpeg loudnorm and allow direct mp4 ingestion to faster-whisper"
```

---

### Task 4: Multi-Stage Redis Queue Streams

**Files:**
- Modify: `src/julius/infrastructure/queue/redis_queue.py:40-150`
- Test: `tests/unit/test_multi_stage_redis_queue.py`

**Interfaces:**
- Consumes: Redis streams
- Produces:
  - `enqueue_stage_job(stage: str, job_id: str) -> bool`
  - `dequeue_stage_message(stage: str, timeout_seconds: int) -> tuple[str, str, int] | None`
  - Streams: `julius:stream:download`, `julius:stream:transcribe`, `julius:stream:analyze`, `julius:stream:render`

- [ ] **Step 1: Write failing unit test for stage queue routing**

```python
# tests/unit/test_multi_stage_redis_queue.py
from unittest.mock import AsyncMock, MagicMock
import pytest
from julius.infrastructure.queue.redis_queue import RedisTaskQueue

@pytest.mark.asyncio
async def test_multi_stage_queue_routing():
    queue = RedisTaskQueue()
    assert queue.get_stage_stream_key("download") == "julius:stream:download"
    assert queue.get_stage_stream_key("transcribe") == "julius:stream:transcribe"
    assert queue.get_stage_stream_key("analyze") == "julius:stream:analyze"
    assert queue.get_stage_stream_key("render") == "julius:stream:render"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\pytest tests/unit/test_multi_stage_redis_queue.py -v`
Expected: FAIL (`AttributeError: 'RedisTaskQueue' object has no attribute 'get_stage_stream_key'`).

- [ ] **Step 3: Implement stage stream methods in `RedisTaskQueue`**

In `src/julius/infrastructure/queue/redis_queue.py`:
1. Implement `get_stage_stream_key(stage: str) -> str`.
2. Add `enqueue_stage_job(stage: str, job_id: str, priority: int = 0) -> bool`.
3. Add `dequeue_stage_message(stage: str, timeout_seconds: int = 5) -> tuple[str, str, int] | None`.
4. Ensure consumer groups exist for each stage stream idempotently.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\pytest tests/unit/test_multi_stage_redis_queue.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/julius/infrastructure/queue/redis_queue.py tests/unit/test_multi_stage_redis_queue.py
git commit -m "feat(queue): implement multi-stage redis streams routing"
```

---

### Task 5: Staged Assembly-Line Worker & WorkerPool

**Files:**
- Modify: `src/julius/workers/worker.py`
- Modify: `src/julius/workers/worker_pool.py`
- Modify: `src/julius/cli/main.py:480-530`
- Test: `tests/unit/test_staged_workers.py`

**Interfaces:**
- Consumes: Stage messages from Redis
- Produces:
  - `process_download_job()` -> enqueues to `transcribe`
  - `process_transcribe_job()` -> enqueues to `analyze`
  - `process_analyze_job()` -> enqueues to `render`
  - `process_render_job()` -> marks `COMPLETED`
- WorkerPool runs independent asynchronous tasks per stage with configurable concurrency.

- [ ] **Step 1: Write failing test for stage worker execution**

```python
# tests/unit/test_staged_workers.py
from unittest.mock import AsyncMock, MagicMock
import pytest
from julius.domain.models.job import JobEntity, JobStatus
from julius.workers.worker import JobWorker

@pytest.mark.asyncio
async def test_stage_worker_dispatches_next_stage():
    repo = AsyncMock()
    queue = AsyncMock()
    worker = JobWorker(worker_id="test-w", queue=queue, repository=repo)
    job = JobEntity(id="job-123", source_url="https://youtu.be/dummy")
    repo.get_by_id.return_value = job

    # Assert worker can process individual stage
    assert hasattr(worker, "process_stage_job")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `.venv\Scripts\pytest tests/unit/test_staged_workers.py -v`
Expected: FAIL (`AttributeError: 'JobWorker' object has no attribute 'process_stage_job'`).

- [ ] **Step 3: Refactor `JobWorker` and `WorkerPool`**

1. In `src/julius/workers/worker.py`:
   - Implement `process_stage_job(stage: str, timeout_seconds: int = 5) -> bool`.
   - Implement handlers:
     - `_run_download_stage(job)`: downloads media, emits progress events, transitions to `TRANSCRIBING`, and calls `queue.enqueue_stage_job("transcribe", job.id)`.
     - `_run_transcribe_stage(job)`: executes Whisper inference, transitions to `ANALYZING`, and calls `queue.enqueue_stage_job("analyze", job.id)`.
     - `_run_analyze_stage(job)`: executes Gemini viral analysis, transitions to `RENDERING`, and calls `queue.enqueue_stage_job("render", job.id)`.
     - `_run_render_stage(job)`: renders clips via FFmpeg/NVENC, transitions to `COMPLETED`.
2. In `src/julius/workers/worker_pool.py`:
   - Launch concurrent loops according to configuration:
     - `download_concurrency` (default 2)
     - `transcribe_concurrency` (default 1)
     - `analyze_concurrency` (default 4)
     - `render_concurrency` (default 1)
3. In `src/julius/cli/main.py`:
   - Update `worker start` CLI flags to accept `--download-workers`, `--transcribe-workers`, `--analyze-workers`, `--render-workers`.

- [ ] **Step 4: Run test to verify it passes**

Run: `.venv\Scripts\pytest tests/unit/test_staged_workers.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/julius/workers/worker.py src/julius/workers/worker_pool.py src/julius/cli/main.py tests/unit/test_staged_workers.py
git commit -m "feat(workers): implement staged assembly-line worker pool architecture"
```

---

### Task 6: API Route Updates - Default Enqueue to Download Stage & Remove Priority

**Files:**
- Modify: `src/julius/api/routes/jobs.py:70-170`
- Test: `tests/integration/test_job_submission_staged.py`

**Interfaces:**
- Consumes: POST `/api/v1/jobs`
- Produces: Initial job created with `status=JobStatus.PENDING`, enqueued to `julius:stream:download`, priority optional/defaulted to 0.

- [ ] **Step 1: Write failing test for job submission state**

```python
# tests/integration/test_job_submission_staged.py
from unittest.mock import AsyncMock
import pytest
from julius.domain.models.job import JobStatus

@pytest.mark.asyncio
async def test_job_submission_creates_pending_job():
    from julius.api.routes.jobs import JobSubmitUrlRequest
    payload = JobSubmitUrlRequest(source_url="https://youtu.be/dummy")
    assert payload.priority == 0
```

- [ ] **Step 2: Run test to verify it passes or fails**

Run: `.venv\Scripts\pytest tests/integration/test_job_submission_staged.py -v`

- [ ] **Step 3: Modify `src/julius/api/routes/jobs.py`**

1. Set `job.status = JobStatus.PENDING`.
2. Set `job.current_stage = "Waiting for available worker..."`.
3. Call `queue.enqueue_stage_job("download", job_id=created_job.id)`.
4. Publish event: `event_type="ENQUEUED"`, `status="PENDING"`.

- [ ] **Step 4: Run tests to verify**

Run: `.venv\Scripts\pytest tests/integration/test_job_submission_staged.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add src/julius/api/routes/jobs.py tests/integration/test_job_submission_staged.py
git commit -m "feat(api): enqueue new jobs to download stream with initial PENDING status"
```

---

### Task 7: Frontend UI Redesign - Remove Priority & Modernize Pipeline Stages

**Files:**
- Modify: `frontend/src/app/(dashboard)/projects/new/page.tsx`
- Modify: `frontend/src/app/(dashboard)/projects/[id]/page.tsx`
- Modify: `frontend/src/app/(dashboard)/projects/page.tsx`
- Modify: `frontend/src/app/(dashboard)/dashboard/page.tsx`

**Interfaces:**
- Frontend form: Remove priority select.
- Project Detail Page:
  - 4 stages: Media Ingest, Whisper Turbo, Gemini Analysis, Vertical Video Render.
  - Distinct `PENDING` card / banner: "Pending in Queue - Waiting for available worker...".
  - Stream-specific download progress (displaying Video vs Audio stream).

- [ ] **Step 1: Remove Priority from `frontend/src/app/(dashboard)/projects/new/page.tsx`**

1. Remove `priority` from `urlSchema` and `form.defaultValues`.
2. Remove JSX `<select {...register("priority")}>` block.
3. Update helper text to reflect direct stream ingestion without EBU R128 lag.

- [ ] **Step 2: Update `frontend/src/app/(dashboard)/projects/[id]/page.tsx`**

1. Update `PIPELINE_STAGES` array:
   ```typescript
   const PIPELINE_STAGES = [
     { key: "DOWNLOADING", label: "Media Ingest", desc: "Download & probe source container" },
     { key: "TRANSCRIBING", label: "Whisper Turbo", desc: "Word-level timestamp alignments" },
     { key: "ANALYZING", label: "Gemini Analysis", desc: "Hook scoring & viral copy generation" },
     { key: "RENDERING", label: "Vertical Video Render", desc: "ASS karaoke subtitles & 9:16 layout" },
   ];
   ```
2. Update `getStageIndex`:
   - If `status === "PENDING"`, return `-2` (do not activate Stage 0).
   - If `status === "DOWNLOADING"`, return `0`.
   - If `status === "TRANSCRIBING"`, return `1`.
   - If `status === "ANALYZING"`, return `2`.
   - If `status === "RENDERING"`, return `3`.
   - If `status === "COMPLETED"`, return `4`.
3. Add `PENDING` banner above the pipeline stages:
   When `activeStatus === "PENDING"`:
   Display amber badge `<Clock className="w-4 h-4 text-amber-400 animate-spin" />` with text: *"Job Pending in Queue — Waiting for available worker..."*.
4. Update download progress card:
   Read `lastEvent?.data?.download?.stream_type`:
   - If `"audio"`, show `"Downloading Audio Stream (X MB / Y MB)"`.
   - Otherwise, show `"Downloading Video Stream (X MB / Y MB)"`.

- [ ] **Step 3: Update `projects/page.tsx` & `dashboard/page.tsx` Status Badges**

Add case for `PENDING`:
```tsx
case "PENDING":
  return <Badge className="bg-amber-500/10 text-amber-400 border-amber-500/20">Pending in Queue</Badge>;
```

- [ ] **Step 4: Verify frontend build**

Run: `cd frontend && pnpm build`
Expected: Build succeeds with 0 TypeScript and lint errors.

- [ ] **Step 5: Commit**

```bash
git add frontend/
git commit -m "feat(ui): remove priority select, add PENDING queue telemetry and 4-stage pipeline"
```

---

### Task 8: Full End-to-End Verification

**Files:**
- Full stack verification across backend, worker pool, and frontend.

- [ ] **Step 1: Run comprehensive backend test suite**

Run: `.venv\Scripts\pytest tests/unit tests/integration -v`
Expected: All tests PASS.

- [ ] **Step 2: Verify `start_julius.bat` launcher configuration**

Update worker pool launcher command in `start_julius.bat` to run the staged worker pool:
```bat
julius worker start --download-workers 2 --transcribe-workers 1 --analyze-workers 4 --render-workers 1
```

- [ ] **Step 3: Commit**

```bash
git add start_julius.bat
git commit -m "chore: configure staged worker concurrency in start_julius launcher"
```

---

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-11-10-staged-worker-pipeline.md`. Two execution options:

1. **Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration.
2. **Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints.

Which approach?

