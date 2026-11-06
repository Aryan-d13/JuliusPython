# Julius 24-Hour Implementation Sprint Roadmap
**Project:** Julius – Autonomous AI Video Automation Platform  
**Target Milestone:** Production-Ready MVP (Single-Pass Video Engine + AI Agent Pipeline + REST API)  
**Total Sprint Duration:** 24 Hours  
**Execution Paradigm:** Test-Driven Development (TDD) / Clean Architecture / Zero Proprietary Code  

---

## 1. Sprint Overview & Hour-by-Hour Timeline

```
+--------------------------------------------------------------------------------------------+
|                                24-HOUR EXECUTION SCHEDULE                                  |
+-------------------+-----------------------------------+------------------------------------+
| Time Window       | Phase Name                        | Core Output Artifact               |
+-------------------+-----------------------------------+------------------------------------+
| Hours 00:00-02:00 | Foundation & Domain Contracts     | pyproject.toml, Pydantic Models    |
| Hours 02:00-05:00 | Ingestion & Audio Pipeline        | Downloader, Normalizer, Probe      |
| Hours 05:00-08:00 | Transcription & Word Alignment    | Faster-Whisper Adapter + Timings   |
| Hours 08:00-11:00 | Semantic AI Clip Selection        | LLM Analyzer + Virality Scoring    |
| Hours 11:00-15:00 | Video Rendering Engine            | ASS Karaoke Subtitles + FFmpeg     |
| Hours 15:00-18:00 | Async Orchestration & Queue       | Redis Queue, Workers, State Machine|
| Hours 18:00-21:00 | REST API & Real-time Telemetry    | FastAPI Endpoints + SSE Stream     |
| Hours 21:00-23:00 | End-to-End Testing & Hardening    | Synthetic Test Suite + NVENC Bench |
| Hours 23:00-24:00 | Deployment Packaging & Handover   | Dockerfile, CLI Runner, Runbook    |
+-------------------+-----------------------------------+------------------------------------+
```

---

## 2. Granular Sprint Phases

### Phase 1: Environment Setup, Foundation & Domain Contracts (Hours 00:00 – 02:00)
- **Objective:** Establish the development environment, virtual environment, dependency management, and core Pydantic v2 domain models.
- **Tasks:**
  1. Initialize Python 3.11/3.12 virtual environment using `uv` or standard `python -m venv venv311`.
  2. Create modern `pyproject.toml` with pinned dependencies (`fastapi`, `uvicorn`, `pydantic>=2.7`, `pydantic-settings`, `faster-whisper`, `google-genai`, `openai`, `redis`, `sqlalchemy>=2.0`, `alembic`, `structlog`, `pytest`, `pytest-asyncio`).
  3. Author pure domain entities in `src/domain/models/`:
     - `JobEntity`, `JobStatus` enum.
     - `WordTiming`, `TranscriptSegment`, `TranscriptEntity`.
     - `ClipCandidate`, `ViralityScore`, `PlatformTag`.
     - `RenderPlan`, `LayoutMode`, `SubtitleStyle`.
  4. Define abstract interface protocols in `src/domain/interfaces/`.
- **Milestone 1 Gate:** All domain models compile cleanly under `pytest` with 100% type annotations validated by `mypy`/`pyright`.

---

### Phase 2: Ingestion & Audio Pre-Processing Engine (Hours 02:00 – 05:00)
- **Objective:** Build robust media acquisition, format probing, and loudness normalization.
- **Tasks:**
  1. Implement `src/infrastructure/media/probe.py`: Wrapper around `ffprobe` to extract duration, fps, resolution, audio channels, and codec info into a typed `MediaProbeResult`.
  2. Implement `src/infrastructure/media/downloader.py`: Resilient downloader supporting local file validation and YouTube/web extraction via `yt-dlp` with progress hooks and error traps.
  3. Implement `src/infrastructure/audio/extractor.py`: FFmpeg audio extraction command converting input video into 16kHz 16-bit mono PCM WAV normalized via EBU R128 `loudnorm`.
- **Milestone 2 Gate:** Unit test runs against a sample test video: extracts audio, validates that audio file is exactly 16,000 Hz, single channel, and integrated loudness is between -17 and -15 LUFS.

---

### Phase 3: High-Performance Transcription & Word Alignment (Hours 05:00 – 08:00)
- **Objective:** Implement local GPU-accelerated speech-to-text with millisecond word timestamps and cloud fallback.
- **Tasks:**
  1. Implement `src/infrastructure/audio/whisper_engine.py` implementing `ITranscriptionService`.
  2. Configure CTranslate2 engine with `compute_type="float16"` (falling back to `int8` or CPU if CUDA initialization fails).
  3. Add word-level alignment extraction parsing word tokens into `WordTiming(word, start, end, probability)`.
  4. Implement Silero VAD (Voice Activity Detection) filter integration to skip non-speech segments.
  5. Add transcript serialization to JSON and caching by audio hash.
- **Milestone 3 Gate:** Transcription unit test produces verbatim text with word-level start/end timestamps from a 60-second speech sample in $< 5$ seconds on RTX 3050.

---

### Phase 4: Semantic Content Intelligence & Viral Clip Selection (Hours 08:00 – 11:00)
- **Objective:** Implement LLM-powered viral clip discovery using structured outputs.
- **Tasks:**
  1. Implement `src/infrastructure/llm/gemini_adapter.py` and `openai_adapter.py` implementing `ISemanticAnalyzer`.
  2. Design independent, clean-room viral analysis system prompt:
     - Identifies narrative hook, premise, and conclusion.
     - Constrains clip lengths to 30–60 seconds.
     - Calculates virality score based on curiosity gap, information density, and hook strength.
  3. Enforce strict Pydantic JSON schema parsing using `pydantic` response schemas.
  4. Implement boundary alignment logic: Ensure clip `start_time` and `end_time` snap cleanly to sentence and word boundaries (avoiding cutting off mid-word).
- **Milestone 4 Gate:** Passing a raw transcript fixture to the analyzer returns 1–3 valid `ClipCandidate` objects with valid start/end bounds and virality ratings.

---

### Phase 5: Subtitle Engine & Hardware-Accelerated Video Rendering (Hours 11:00 – 15:00)
- **Objective:** Construct the dynamic ASS karaoke caption generator and single-pass FFmpeg render pipeline.
- **Tasks:**
  1. Implement `src/infrastructure/media/subtitles.py`:
     - Converts `WordTiming` slices into Advanced SubStation Alpha (`.ass`) karaoke scripts.
     - Groups words into 3–5 word lines.
     - Adds `{\k<centiseconds>}` karaoke tags for progressive highlighting.
     - Computes safe-zone margins (bottom padding 450px on 1920h canvas).
  2. Implement `src/infrastructure/media/ffmpeg_builder.py`:
     - Compiles single-pass filtergraph for 9:16 vertical layout:
       - **Blurred Background:** Scale & boxblur background + center foreground + overlay subtitles.
       - **Center Crop:** Direct 9:16 crop filter + overlay subtitles.
     - Hardware acceleration auto-detection: selects `h264_nvenc` with fallback to `libx264`.
     - Output encoding parameters: `yuv420p`, `aac`, `-movflags +faststart`.
- **Milestone 5 Gate:** Complete render of a 30-second test clip from a 1080p source outputs a 1080x1920 MP4 with animated subtitles and blurred background in $< 15$ seconds on RTX 3050 NVENC.

---

### Phase 6: Async Task Queue, State Machine & Reliability (Hours 15:00 – 18:00)
- **Objective:** Decouple pipeline execution using Redis queues, distributed task leases, and error recovery.
- **Tasks:**
  1. Implement `src/infrastructure/queue/redis_queue.py`:
     - Asynchronous queue push/pop using Redis Lists/Streams.
     - Distributed locking with TTL lease heartbeat.
  2. Implement `src/infrastructure/queue/db_repository.py`:
     - Async SQLAlchemy 2.0 repository for SQLite/PostgreSQL.
     - Tracks `Job` and `Clip` records with stage timings.
  3. Implement `src/workers/worker_pool.py`:
     - Asynchronous task worker loop pulling jobs, executing use cases, updating status, and releasing leases.
  4. Implement `src/workers/janitor.py`:
     - Recovers stalled/zombie jobs and cleans scratch files older than 6 hours.
- **Milestone 6 Gate:** Submitting 3 concurrent jobs to the queue executes them sequentially/concurrently without deadlocks or resource starvation; killed worker tasks are recovered by the Janitor.

---

### Phase 7: REST API, Real-Time Telemetry & CLI Tool (Hours 18:00 – 21:00)
- **Objective:** Expose the platform via clean REST endpoints, real-time event streaming, and an operator CLI.
- **Tasks:**
  1. Implement FastAPI endpoints in `src/api/routes/`:
     - `POST /api/v1/jobs` (submit URL or upload video).
     - `GET /api/v1/jobs/{job_id}` (query status, stage progress, errors).
     - `GET /api/v1/jobs/{job_id}/clips` (list generated clips with preview URLs).
     - `GET /api/v1/jobs/{job_id}/events` (Server-Sent Events / SSE real-time stream).
  2. Implement static/presigned file delivery for rendered video streaming.
  3. Implement `src/cli/main.py`: Click/Typer CLI for running video processing directly from the terminal with live Rich progress bars.
- **Milestone 7 Gate:** Executing `curl` or `julius run <url>` submits a job, logs real-time SSE progress, and downloads the final 9:16 MP4 upon completion.

---

### Phase 8: End-to-End Hardening, Edge Cases & Verification (Hours 21:00 – 23:00)
- **Objective:** Execute comprehensive integration test suite, handle edge cases, and run performance benchmarks.
- **Tasks:**
  1. Test edge cases:
     - Long silence stretches in video.
     - Source video with non-standard aspect ratio (e.g. 4:3, 21:9).
     - Rapid overlapping dialogue.
     - Out-of-memory or driver timeout handling.
  2. Implement graceful degradation: NVENC $\rightarrow$ CPU fallback, local Whisper $\rightarrow$ Cloud STT fallback.
  3. Run full integration suite with `pytest -v tests/`.
- **Milestone 8 Gate:** 100% test pass rate across unit, integration, and contract tests.

---

### Phase 9: Deployment Packaging, Runbooks & Handover (Hours 23:00 – 24:00)
- **Objective:** Package Julius for one-command execution and document operations.
- **Tasks:**
  1. Write production `Dockerfile` (multi-stage build with CUDA runtime and FFmpeg 8.0).
  2. Write `docker-compose.yml` (FastAPI app + Redis + Worker + Postgres).
  3. Write developer runbook `README.md` with quickstart instructions.
  4. Final architecture sign-off and milestone verification.
- **Milestone 9 Gate:** System runs out-of-the-box via `docker compose up` or local `uvicorn` command.

---

## 3. Risk Assessment & Mitigation Plan

| Risk Description | Probability | Impact | Mitigation Strategy |
| :--- | :---: | :---: | :--- |
| **CUDA / PyTorch 3.14 Wheel Incompatibility** | High | Critical | Standardize local environment and container base image on **Python 3.11 / 3.12**. Provide explicit `venv` setup scripts. |
| **GPU VRAM Exhaustion (4GB RTX 3050)** | Medium | High | Use `faster-whisper` `small` with `float16` or `int8_float16` quantization (~1.2 GB VRAM). Never run Whisper and NVENC simultaneously on the same thread; sequence them. |
| **FFmpeg Filtergraph Syntax Errors** | Medium | High | Encapsulate filtergraph generation inside a dedicated `FFmpegFilterBuilder` class that validates filter chains and escapes text before execution. |
| **LLM Output Formatting Drift** | Low | Medium | Use Pydantic schema-guided decoding (Gemini Structured Outputs / OpenAI `response_format={"type": "json_schema"}`). Implement automated retries via Tenacity. |
| **YouTube Rate Limiting / Bot Detection** | Medium | Medium | Implement proxy rotation hooks and support direct file uploads as first-class citizens. |

