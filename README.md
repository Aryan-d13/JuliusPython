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

- [x] **Phase 1: Foundation (Current)**
  - Project initialization, Clean Architecture structure.
  - Pydantic v2 domain models and deterministic state machine.
  - Abstract interface ports for transcription, LLM, rendering, storage, repository, queue.
  - Centralized `pydantic-settings` configuration and structured logging (`structlog`).
  - Unit tests with 100% pass rate.
- [ ] **Phase 2: Ingestion & Audio Pipeline**
  - Media downloader (`yt-dlp`), stream probing (`ffprobe`), and EBU R128 audio normalization.
- [ ] **Phase 3: High-Performance Transcription**
  - `faster-whisper` CUDA adapter with word-level alignment and Silero VAD.
- [ ] **Phase 4: Semantic Content Intelligence**
  - Gemini / OpenAI structured prompt viral segment analyzer and hook scorer.
- [ ] **Phase 5: Subtitle & Video Rendering Engine**
  - ASS dynamic karaoke script generator and single-pass NVENC hardware filtergraph.
- [ ] **Phase 6: Async Task Queue & Worker State Machine**
  - Redis distributed task queue, task leases, and zombie cleanup janitor.
- [ ] **Phase 7: REST API & Telemetry**
  - FastAPI endpoints, Server-Sent Events (SSE) progress streams, and CLI runner.

---

## ⚖️ Legal & Intellectual Property Notice

Julius is an independently conceived, clean-room software project. All domain models, interfaces, prompt structures, rendering filtergraphs, and queue workflows are authored de novo from public specifications and first-principles software engineering. See [`docs/IP_BOUNDARIES.md`](docs/IP_BOUNDARIES.md) for formal IP compliance certifications.
