# Julius

Julius is an enterprise-grade, clean-room autonomous AI video automation platform that transforms long-form audiovisual media into high-engagement 9:16 vertical short-form content. The system orchestrates container ingestion, broadcast-standard audio normalization, word-aligned multilingual transcription, LLM-driven semantic clip discovery, and single-pass hardware-accelerated video rendering with synchronized karaoke subtitles.

---

## Architectural Philosophy & Core Trade-offs

Julius prioritizes production reliability, deterministic execution, and zero framework lock-in over speculative abstractions:

*   **Ports and Adapters (Hexagonal Architecture):** Pure domain models ([`src/julius/domain`](file:///e:/Code/JuliusPython/src/julius/domain)) have zero external dependencies on third-party frameworks, cloud SDKs, or databases. Infrastructure adapters ([`src/julius/infrastructure`](file:///e:/Code/JuliusPython/src/julius/infrastructure)) implement strict Abstract Base Class (ABC) interfaces, allowing you to swap out LLM providers (Gemini, OpenAI, Heuristic), storage engines (Local Disk, S3/GCS), or databases (SQLite, PostgreSQL) without touching business logic.
*   **Single-Pass Filtergraph Compilation vs. Multi-Stage Encoding:** Video rendering uses a unified, single-pass FFmpeg filtergraph pipeline that simultaneously crops/scales layouts, applies background Gaussian blurs, and burns styled Advanced SubStation Alpha (`.ass`) karaoke subtitles. This eliminates intermediate disk I/O, prevents generational compression artifacts, and saturates hardware encoders (`h264_nvenc`) at over 30 FPS.
*   **Redis Streams vs. Heavy Celery/RabbitMQ:** Background task scheduling uses native Redis Streams with Consumer Groups and Lua-backed distributed lease locks. This design guarantees at-least-once delivery, eliminates race conditions, provides atomic worker lease heartbeats, and enables automatic orphan recovery (`XCLAIM`) without the operational overhead of heavy AMQP brokers.
*   **Strict Concurrency Isolation:** Video encoding and neural speech recognition share GPU compute via asyncio semaphores. Local development utilizes SQLite configured with Write-Ahead Logging (`PRAGMA journal_mode=WAL;`), 30-second busy timeouts, and non-blocking asynchronous sessions (`aiosqlite`), preventing database lock contention during concurrent API and worker writes.

---

## TL;DR / Quickstart

Follow these steps to set up, configure, and execute the complete Julius platform on your local machine.

### Prerequisites

| Dependency | Minimum Version | Verified Production Baseline | Purpose |
| :--- | :--- | :--- | :--- |
| **Python** | 3.11+ | Python 3.12 (64-bit) | Backend runtime |
| **Media Engine** | FFmpeg 6.0+ | FFmpeg 8.0+ (`libass`, `h264_nvenc`) | Audio extraction, filtergraphs, video encoding |
| **Task Broker** | Redis 5.0+ | Redis 7.2+ (Local or Docker) | Streams message queue & lease locks |
| **Package Tool** | `pip` or `uv` | `uv` 0.9+ | Fast dependency management |
| **Node.js** *(Optional)* | 18.0+ | Node.js 20 LTS / npm 10+ | Web dashboard frontend |

### 1. Environment Setup

Clone the repository and create an isolated virtual environment:

```bash
# Clone the repository
git clone https://github.com/organization/julius.git
cd JuliusPython

# Create and activate Python 3.12 virtual environment using uv
uv venv .venv --python 3.12

# Windows (PowerShell):
.venv\Scripts\Activate.ps1

# Linux / macOS:
source .venv/bin/activate

# Install package in editable mode with development dependencies
uv pip install -e ".[dev]"
```

Verify that FFmpeg and ffprobe are available in your system path:

```bash
ffmpeg -version
ffprobe -version
```

### 2. Configure Environment Variables

Copy the template configuration to `.env` and set your runtime parameters:

```bash
cp .env.example .env
```

Ensure the following core variables are configured in `.env`:

```ini
# Application Runtime
JULIUS_ENVIRONMENT=development
JULIUS_DEBUG=false
JULIUS_API_HOST=0.0.0.0
JULIUS_API_PORT=8000

# Persistence & Message Broker
JULIUS_DATABASE_URL=sqlite+aiosqlite:///julius.db
JULIUS_REDIS_URL=redis://localhost:6379/0

# Storage Paths
JULIUS_STORAGE_BACKEND=local
JULIUS_STORAGE_LOCAL_DIR=./data/storage
JULIUS_TEMP_DIR=./temp

# Speech-to-Text (faster-whisper)
JULIUS_WHISPER_MODEL=large-v3-turbo
JULIUS_WHISPER_DEVICE=auto
JULIUS_WHISPER_COMPUTE_TYPE=auto

# Semantic Intelligence (Gemini / OpenAI / Heuristic)
JULIUS_LLM_PROVIDER=gemini
JULIUS_GEMINI_API_KEY=your_gemini_api_key_here
JULIUS_GEMINI_MODEL=gemini-2.5-flash-lite

# Hardware Acceleration
JULIUS_HARDWARE_ACCEL=true
```

> [!NOTE]
> If you do not provide a Gemini or OpenAI API key, set `JULIUS_LLM_PROVIDER=heuristic`. The system falls back to a deterministic, offline speech-density analysis engine.

### 3. One-Click Launch Options (Windows)

#### Option A: 100% Local Full-Stack (Local Frontend + Backend + Worker)
To run everything locally without external tunnels or Vercel:
```cmd
start_julius_local.bat
```
*(or via PowerShell: `.\start_julius.ps1`)*

This starts:
1. **Redis Task Broker** on `localhost:6379`.
2. **FastAPI REST & SSE Server** on `http://localhost:8000`.
3. **Background Worker Pool** (NVENC GPU rendering + Whisper Turbo).
4. **Next.js Local Frontend** on `http://localhost:3000`.
5. Automatically opens your browser to `http://localhost:3000`.

#### Option B: Production Vercel Tunnel Mode (Backend + Worker + ngrok)
To power the live web app hosted at [julius-video.vercel.app](https://julius-video.vercel.app):
```cmd
start_julius_vercel_tunnel.bat
```
This runs the local API and Worker Pool and opens the permanent ngrok tunnel to `https://handcart-pranker-expire.ngrok-free.dev`.

#### Stopping Services
- **Stop local services only:** `stop_julius_local.bat`
- **Stop Vercel tunnel only:** `stop_julius_vercel_tunnel.bat`
- **Universal stop (closes everything):** `stop_julius.bat`

---

### 4. Manual Multi-Terminal Launch (Alternative)

If you prefer manual terminal sessions:

**Session A: Run the FastAPI Server**

```bash
uvicorn julius.api.main:app --host 0.0.0.0 --port 8000 --reload
```
* Interactive Swagger Docs: `http://localhost:8000/docs`
* Health Check: `http://localhost:8000/health`
* Prometheus Telemetry: `http://localhost:8000/metrics`

**Session B: Launch Background Worker Pool**

```bash
julius worker start --concurrency 2 --gpu-concurrency 1
```

**Session C: Launch the Web Frontend**

```bash
cd frontend
pnpm start
# Or for live hot-reloading dev server:
pnpm dev
```
* Dashboard URL: `http://localhost:3000`

---

## CLI Operational Quick Reference

The `julius` CLI provides full control over local inspection, pipeline execution, and worker management:

```bash
# Display system version and environment status
julius --version

# Ingest and normalize audio from a YouTube URL or local video
julius ingest "https://www.youtube.com/watch?v=EXAMPLE_ID"

# Transcribe speech with word-level timestamps using faster-whisper
julius transcribe "temp/sample.wav" --model large-v3-turbo --language en

# Perform semantic viral hook discovery on a transcript JSON file
julius analyze "temp/transcript.json" --provider gemini

# Render a vertical 9:16 clip with burned karaoke captions
julius render "temp/source.mp4" "temp/clip.json" --layout blurred_background

# Submit a job directly to the asynchronous Redis queue
julius jobs submit "https://www.youtube.com/watch?v=EXAMPLE_ID"

# Inspect active job state and pipeline progress
julius jobs status <JOB_ID>

# Check Redis queue depth, pending locks, and consumer heartbeat health
julius jobs queue-health
```

---

## Repository Directory Map

```
JuliusPython/
├── src/julius/                  # Core application package
│   ├── domain/                  # Clean Architecture domain tier (zero external dependencies)
│   │   ├── models/              # Pydantic v2 domain models (Job, Media, Transcript, Clip, Render, User)
│   │   └── interfaces/          # Port specifications (ABCs for Transcriber, Analyzer, Renderer, Queue, Repo)
│   ├── application/             # Application orchestration use cases
│   │   └── use_cases/           # IngestAudio, TranscribeAudio, AnalyzeTranscript, RenderClip
│   ├── infrastructure/          # Adapter implementations of domain ports
│   │   ├── audio/               # faster-whisper CTranslate2 STT, audio extractor, transcription cache
│   │   ├── llm/                 # Gemini GenAI SDK, OpenAI client, heuristic analyzer, boundary aligner
│   │   ├── media/               # FFmpeg filtergraph builder, single-pass render engine, ASS subtitle generator
│   │   ├── queue/               # Redis Streams consumer group adapter with distributed lease fencing
│   │   └── storage/             # Asynchronous SQLAlchemy 2.0 SQLite/PostgreSQL job repository
│   ├── api/                     # FastAPI presentation layer
│   │   ├── routes/              # Auth, Jobs, Events (SSE), Health, Metrics
│   │   ├── schemas/             # Request/response DTOs and validation models
│   │   ├── services/            # SSE event pub/sub service, chunked upload service
│   │   └── middleware.py        # Request ID tracing, structured logging, client rate limiter
│   ├── workers/                 # Asynchronous background task workers and multi-process supervisor
│   ├── cli/                     # Typer and Rich operator CLI tools
│   ├── core/                    # Security (SSRF protection, constant-time compare), structured logging
│   └── config/                  # pydantic-settings centralized environment management
├── frontend/                    # Next.js 14 App Router dashboard (TypeScript, React Query, Zustand, Tailwind)
├── infrastructure/terraform/    # Google Cloud Platform production IaC (Cloud SQL, Memorystore, GCS, Cloud Run)
├── tests/                       # Comprehensive test suite (180+ tests)
│   ├── unit/                    # Isolated tests for use cases, adapters, models, and API endpoints
│   ├── integration/             # End-to-end pipeline, SSE replay, and worker resilience tests
│   └── fixtures/                # Verified test audio (16kHz English and Hindi PCM samples)
├── docs/                        # Deep-dive system specifications, runbooks, and IP audits
└── benchmarks/                  # Hardware performance benchmarks and latency profiles
```

---

## Verification & Quality Assurance

Run the test suite and static analysis checks:

```bash
# Run unit and integration tests
pytest

# Run tests with coverage report
pytest --cov=julius --cov-report=term-missing

# Run code style formatting and linting checks
ruff check src tests
ruff format --check src tests
```

---

## Performance Assumptions & Hardware Baselines

Measurements taken on Windows 11 / Linux (x86_64), NVIDIA GeForce RTX 3050 Laptop GPU (4 GB VRAM):

| Operation | Input Target | Measured Latency | Throughput | Resource Utilization |
| :--- | :--- | :--- | :--- | :--- |
| **Media Container Probe** | 1080p 10-minute MP4 | **61 ms** | Instantaneous | Minimal CPU |
| **Audio Loudness Normalization** | 10-minute stereo audio | **0.30 s** | **33x Realtime** (0.030x RTF) | 1 CPU Core |
| **CTranslate2 Whisper Inference** | 8.3s Hindi audio | **0.27 s** | **30x Realtime** (0.033x RTF) | ~1.2 GB VRAM |
| **Gemini Semantic Hook Extraction** | 3,000-word transcript | **1.42 s** | Full candidates returned | Cloud API network |
| **Single-Pass 9:16 NVENC Render** | 60s 1080x1920 clip | **4.64 s** | **32.3 FPS** (0.928x RTF) | ~1.8 GB VRAM |

For detailed architectural workflows, database schemas, and failure recovery protocols, refer to [`ARCHITECTURE.md`](file:///e:/Code/JuliusPython/ARCHITECTURE.md).
