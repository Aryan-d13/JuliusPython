# Julius: AI-Powered Autonomous Video Automation Platform

[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB.svg?logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![FFmpeg 8.0](https://img.shields.io/badge/FFmpeg-8.0_NVENC-007808.svg?logo=ffmpeg&logoColor=white)](https://ffmpeg.org/)
[![Pydantic v2](https://img.shields.io/badge/Pydantic-v2.14-E92063.svg?logo=pydantic&logoColor=white)](https://docs.pydantic.dev/)
[![Code Style: Ruff](https://img.shields.io/badge/Code%20Style-Ruff-black.svg?logo=ruff&logoColor=white)](https://docs.astral.sh/ruff/)
[![Clean Architecture](https://img.shields.io/badge/Architecture-Clean%20%2F%20Hexagonal-blueviolet.svg)](#architecture)

Julius is an enterprise-grade, clean-room AI video automation platform designed to ingest long-form media, perform semantic narrative analysis, identify viral hooks, and render high-impact 9:16 vertical short-form clips complete with synchronized animated karaoke subtitles and hardware-accelerated FFmpeg rendering.

---

## 🏛️ Architecture & Clean-Room Boundaries

Julius is built from first principles using **Clean Architecture (Ports and Adapters)**. The domain logic is 100% decoupled from external frameworks, databases, LLM SDKs, and media processing binaries.

```
src/julius/
├── domain/                      # Pure Enterprise Business Rules (Zero External Dependencies)
│   ├── models/                  # Domain Entities & Value Objects (Pydantic v2)
│   │   ├── job.py               # JobEntity, JobStatus State Machine
│   │   ├── media.py             # MediaProbeResult, aspect ratio inspection
│   │   ├── transcript.py        # WordTiming, TranscriptSegment, TranscriptEntity
│   │   ├── clip.py              # ClipCandidate, ViralityScore, Tagging
│   │   └── render.py            # RenderPlan, LayoutMode, SubtitleStyle
│   └── interfaces/              # Abstract Ports (Abstract Base Classes)
│       ├── transcriber.py       # ITranscriptionService
│       ├── analyzer.py          # ISemanticAnalyzer
│       ├── renderer.py          # IRenderEngine
│       ├── storage.py           # IStorageService
│       ├── repository.py        # IJobRepository
│       └── queue.py             # ITaskQueue
├── config/                      # Centralized Configuration (pydantic-settings)
│   └── settings.py              # Strongly-typed environment variables
├── core/                        # Cross-Cutting Infrastructure
│   └── logging.py               # Structured logging (structlog JSON / Dev console)
├── application/                 # Use Cases & Orchestration (Phase 2+)
├── infrastructure/              # Concrete Adapters (FFmpeg, Whisper, Redis, Gemini)
├── api/                         # Presentation Layer (FastAPI REST & WebSockets)
└── workers/                     # Background Asynchronous Task Workers
```

---

## 📋 System Requirements

| Component | Minimum Requirement | Recommended Specification |
| :--- | :--- | :--- |
| **Python** | Python 3.11+ / 3.12 (CPython) | Python 3.12.12 |
| **Package Manager** | `pip` or `uv` | `uv` 0.9+ (10x faster installation) |
| **Media Toolkit** | FFmpeg 6.0+ | FFmpeg 8.0+ with NVENC & libass |
| **GPU Hardware** | Optional (CPU fallback) | NVIDIA RTX GPU with CUDA 12+/13+ (e.g. RTX 3050+) |
| **Queue / Broker** | Redis 7.0+ | Redis 7.2+ (Local or Managed) |

---

## 🚀 Quickstart & Developer Setup

### 1. Clone & Set Up Virtual Environment

```bash
# Clone the repository
git clone https://github.com/organization/julius.git
cd JuliusPython

# Create Python 3.12 virtual environment using uv
uv venv .venv --python 3.12

# Activate virtual environment
# On Windows (PowerShell):
.venv\Scripts\Activate.ps1
# On Linux / macOS:
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
# Install core package in editable mode along with developer tools
uv pip install -e ".[dev]"
```

### 3. Configure Environment Variables

Create a `.env` file in the project root (or copy from `.env.example`):

```bash
# Core Application
JULIUS_ENVIRONMENT=development
JULIUS_DEBUG=true
JULIUS_API_PORT=8000

# Metadata & Queue
JULIUS_DATABASE_URL=sqlite+aiosqlite:///julius.db
JULIUS_REDIS_URL=redis://localhost:6379/0

# Storage
JULIUS_STORAGE_BACKEND=local
JULIUS_STORAGE_LOCAL_DIR=./data/storage
JULIUS_TEMP_DIR=./temp

# Speech-to-Text & AI
JULIUS_WHISPER_MODEL=small
JULIUS_WHISPER_DEVICE=auto
JULIUS_LLM_PROVIDER=gemini
JULIUS_GEMINI_API_KEY=your_gemini_api_key_here
JULIUS_OPENAI_API_KEY=your_openai_api_key_here

# Hardware Acceleration
JULIUS_HARDWARE_ACCEL=true
```

---

## 🧪 Testing, Quality & Linting

Julius enforces strict **Test-Driven Development (TDD)** and type discipline:

```bash
# Run complete test suite
pytest -v

# Run with coverage report
pytest --cov=julius --cov-report=term-missing

# Run Ruff linter and code formatting checks
ruff check src tests
ruff format --check src tests
```

---

## 🗺️ Implementation Sprint Roadmap

- [x] **Phase 1: Foundation**
  - Project initialization, Clean Architecture structure.
  - Pydantic v2 domain models and deterministic state machine.
  - Abstract interface ports for transcription, LLM, rendering, storage, repository, queue.
  - Centralized `pydantic-settings` configuration and structured logging (`structlog`).
- [x] **Phase 2: Ingestion & Audio Pipeline**
  - Media downloader (`yt-dlp`), stream probing (`ffprobe`), and EBU R128 audio normalization.
- [x] **Phase 3: High-Performance Multilingual Transcription**
  - `faster-whisper` (CTranslate2) adapter with word-level alignment, Silero VAD, Hindi Devanagari & English.
- [x] **Phase 4: Semantic Content Intelligence**
  - Google Gemini & OpenAI structured output adapters, prompt engineering, virality ranking & boundary alignment.
- [x] **Phase 5: Subtitle & Video Rendering Engine**
  - ASS dynamic karaoke word-level highlighting, 9:16 vertical layouts (blurred canvas, center crop, split-screen), and NVENC/CPU rendering.
- [x] **Phase 6: Async Task Queue & Worker State Machine**
  - Redis Streams queue, consumer groups, pending message recovery (`XCLAIM`), dead-letter queue, and distributed lease locks.
- [x] **Phase 7: REST API & Real-Time Telemetry**
  - FastAPI versioned endpoints (`/api/v1`), streaming multipart uploads, Server-Sent Events (SSE) telemetry, and Prometheus metrics.
- [x] **Phase 8: System Hardening & Production Readiness**
  - SSRF protection on remote URLs, SQLite WAL concurrency, worker lease renewal heartbeats, persistent SSE stream replay (`Last-Event-ID`), and offline heuristic fallback.

---

## ⚡ Performance Benchmarks

*Real measurements captured on Windows 11 (64-bit), NVIDIA GeForce RTX 3050 Laptop GPU (4096 MB VRAM):*

| Component | Task | Measured Duration | Throughput / RTF |
| :--- | :--- | :--- | :--- |
| **Media Probe** | 10s 1080p MP4 | **61.29 ms** | Instantaneous |
| **Audio Extraction** | 10s 1080p MP4 | **0.300 s** | **0.030x RTF** (33x realtime) |
| **Speech-to-Text** | 8.33s Hindi speech | **0.272 s** | **0.033x RTF** (30x realtime) |
| **Speech-to-Text** | 6.24s English speech | **0.315 s** | **0.050x RTF** (20x realtime) |
| **Semantic AI** | 11 words transcript | **0.310 ms** | 1 candidate extracted |
| **Video Rendering** | 5.0s clip (1080x1920 9:16) | **4.639 s** | **32.3 FPS** (0.928x RTF) |

For complete deployment specifications and operational procedures, see [`docs/OPERATIONAL_RUNBOOK.md`](docs/OPERATIONAL_RUNBOOK.md).

---

## ⚖️ Legal & Intellectual Property Notice

Julius is an independently conceived, clean-room software project. All domain models, interfaces, prompt structures, rendering filtergraphs, and queue workflows are authored de novo from public specifications and first-principles software engineering. See [`docs/IP_BOUNDARIES.md`](docs/IP_BOUNDARIES.md) for formal IP compliance certifications.
