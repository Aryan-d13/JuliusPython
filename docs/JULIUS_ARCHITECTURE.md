# Julius System Architecture Blueprint
**Project:** Julius – Autonomous AI Video Automation & Short-Form Content Generation Platform  
**Document Version:** 1.0.0  
**Classification:** Core System Architecture Specification  
**Architecture Paradigm:** Clean Architecture (Hexagonal / Ports & Adapters)  
**Language & Runtime:** Python 3.11+ / AsyncIO / Pydantic v2 / FastAPI / FFmpeg 8.0+  

---

## 1. High-Level Architectural Topology

Julius is structured as a decoupled, event-driven distributed system consisting of a lightweight **Control Plane (API & Gateway)**, a high-throughput **Message Broker & Event State Store (Redis)**, an independent pool of **Data Plane Workers (Media & AI Processing Units)**, and an abstract **Object & Database Storage Layer**.

```
+-----------------------------------------------------------------------------------+
|                                  CLIENT LAYER                                     |
|           Web Dashboard (Next.js/React)   |   CLI Tool (`julius-cli`)             |
+-----------------------------------------------------------------------------------+
                                          | HTTP / REST & WebSockets (or SSE)
                                          v
+-----------------------------------------------------------------------------------+
|                          CONTROL PLANE: FASTAPI SERVICE                           |
|  - Auth & Rate Limiting       - Job Submission API         - SSE / WS Event Stream|
|  - Preset & Template Config   - Clip Management API        - Health & Telemetry   |
+-----------------------------------------------------------------------------------+
           |                                                       |
           | Persist Job State                                     | Push Job Task
           v                                                       v
+-----------------------+                         +---------------------------------+
|   METADATA STORAGE    |                         |     MESSAGE BROKER & STATE      |
| PostgreSQL / SQLite   |                         |  Redis (Streams / Task Queues)  |
| SQLAlchemy 2.0 Async  |                         |  Distributed Locks & Leases     |
+-----------------------+                         +---------------------------------+
                                                                   |
                                          +------------------------+
                                          | Pull & Claim Tasks (Lease fencing)
                                          v
+-----------------------------------------------------------------------------------+
|                           DATA PLANE: ASYNC WORKERS                               |
|                                                                                   |
|  +-----------------------+  +------------------------+  +-----------------------+ |
|  |   Ingestion Worker    |  |  Transcription Worker  |  |   Analysis Worker     | |
|  | - yt-dlp download     |  | - 16kHz PCM downmix    |  | - Transcript parsing  | |
|  | - Format probe        |  | - faster-whisper Cuda  |  | - LLM Viral Hook Score| |
|  | - SHA256 checksum     |  | - Word-level alignment |  | - Pydantic JSON spec  | |
|  +-----------------------+  +------------------------+  +-----------------------+ |
|                                                                                   |
|  +-----------------------+  +------------------------+  +-----------------------+ |
|  |  Smart Render Worker  |  |     Janitor Worker     |  |    Publish Worker     | |
|  | - 9:16 Filtergraph    |  | - Temp disk recycling  |  | - Presigned URLs      | |
|  | - ASS Subtitle engine |  | - Zombie job recovery  |  | - Webhook dispatch    | |
|  | - NVENC hardware enc  |  | - Lease expiration     |  | - Storage sync        | |
|  +-----------------------+  +------------------------+  +-----------------------+ |
+-----------------------------------------------------------------------------------+
           |                                                       |
           v                                                       v
+-----------------------------------------------------------------------------------+
|                              SHARED STORAGE LAYER                                 |
|  Local Ephemeral SSD Cache (`/tmp/julius`)  <--->  Cloud Object Store (S3 / GCS)   |
+-----------------------------------------------------------------------------------+
```

---

## 2. Clean Architecture & Module Decoupling

Julius strictly adheres to **Clean Architecture** (Ports and Adapters). Core business rules remain 100% agnostic of external I/O, database systems, AI model providers, and render implementations.

```
       +-------------------------------------------------------------+
       |                     Presentation Layer                      |
       |  FastAPI Routes  |  WebSocket Handlers  |  CLI Controllers  |
       +-------------------------------------------------------------+
                                      |
                                      v
       +-------------------------------------------------------------+
       |                      Application Layer                      |
       |  Use Cases: IngestSource, RunTranscription, AnalyzeClips,   |
       |             CompileRenderPlan, ExecuteRender                |
       +-------------------------------------------------------------+
                                      |
                                      v
       +-------------------------------------------------------------+
       |                        Domain Layer                         |
       |  Pure Entities & Value Objects: Job, MediaSource,           |
       |  Transcript, Word, ClipCandidate, RenderSpec, SubtitleStyle |
       +-------------------------------------------------------------+
                                      ^
                                      |
       +-------------------------------------------------------------+
       |                    Infrastructure Layer                     |
       |  - Storage: S3StorageAdapter, LocalDiskAdapter              |
       |  - Transcriber: FasterWhisperAdapter, GroqWhisperAdapter    |
       |  - Analyzer: GeminiLLMAdapter, OpenAILLMAdapter             |
       |  - Renderer: FFmpegSubprocessAdapter, NVENCEncoder          |
       |  - Queue: RedisBrokerAdapter, PostgreSQLJobRepository       |
       +-------------------------------------------------------------+
```

### Module Organization in `JuliusPython/`

```
src/
├── domain/                      # 100% pure domain models (Zero framework dependencies)
│   ├── models/
│   │   ├── job.py               # Job state machine, Status enum, JobEntity
│   │   ├── transcript.py        # Segment, Word, TranscriptEntity
│   │   ├── clip.py              # ClipCandidate, ViralHookScore, AspectRatio
│   │   └── render.py            # RenderPlan, VisualLayout, SubtitleStyle
│   └── interfaces/              # Abstract Ports (Protocols / ABCs)
│       ├── transcriber.py       # ITranscriptionService
│       ├── analyzer.py          # ISemanticAnalyzer
│       ├── renderer.py          # IRenderEngine
│       ├── storage.py           # IStorageService
│       └── queue.py             # ITaskQueue, IJobRepository
├── application/                 # Use cases and orchestration workflows
│   ├── use_cases/
│   │   ├── ingest_source.py     # Download, probe, normalize
│   │   ├── transcribe_audio.py  # Audio extraction, STT, word alignment
│   │   ├── extract_clips.py     # Prompt formatting, LLM scoring, clipping
│   │   └── render_clip.py       # Layout generation, subtitle build, render
│   └── dto/                     # Data Transfer Objects
├── infrastructure/              # Concrete implementations of domain interfaces
│   ├── audio/
│   │   └── whisper_engine.py    # faster-whisper CTranslate2 adapter
│   ├── llm/
│   │   ├── gemini_adapter.py    # Google Gemini structured output adapter
│   │   └── openai_adapter.py    # OpenAI structured output adapter
│   ├── media/
│   │   ├── downloader.py        # yt-dlp & streaming HTTP downloader
│   │   ├── ffmpeg_builder.py    # Filtergraph compiler & process runner
│   │   ├── subtitles.py         # Dynamic ASS karaoke script generator
│   │   └── probe.py             # ffprobe metadata inspection
│   ├── storage/
│   │   ├── local.py             # Local filesystem driver
│   │   └── s3.py                # S3 / MinIO / Cloud blob driver
│   └── queue/
│       ├── redis_queue.py       # Redis task queue & distributed lock
│       └── db_repository.py     # SQLAlchemy 2.0 async repository
├── api/                         # Presentation: FastAPI REST & WebSocket endpoints
│   ├── dependencies.py          # Dependency injection container
│   ├── routes/
│   │   ├── jobs.py              # /api/v1/jobs CRUD & execution
│   │   ├── clips.py             # /api/v1/clips preview & download
│   │   ├── presets.py           # /api/v1/presets styling & layout templates
│   │   └── events.py            # /api/v1/events SSE/WebSocket progress
│   └── main.py                  # ASGI Application entry point
├── workers/                     # Background queue consumers
│   ├── worker_pool.py           # Multiprocessing / AsyncIO task runner
│   └── janitor.py               # Orphaned lock cleanup & temp file purge
└── config/                      # Environment variables & pydantic-settings
    └── settings.py              # Strongly-typed configuration
```

---

## 3. End-to-End Video Processing Pipeline

The Julius processing lifecycle is divided into 7 distinct, idempotent stages. Each stage receives a validated Pydantic contract, executes its unit of work, persists output artifacts to storage, and emits real-time progress events.

```mermaid
sequenceDiagram
    autonumber
    actor Client
    participant API as FastAPI Gateway
    participant DB as Postgres/SQLite
    participant Queue as Redis Queue
    participant Worker as Data Plane Worker
    participant Storage as Shared Storage (Disk/S3)
    participant LLM as Cloud LLM (Gemini/OpenAI)

    Client->>API: POST /api/v1/jobs (URL or Upload)
    API->>DB: Insert Job (Status: PENDING)
    API->>Queue: Enqueue Job Task (job_id)
    API-->>Client: 202 Accepted {job_id, status: "PENDING"}

    Worker->>Queue: Claim Task with Lease
    Worker->>DB: Update Status: INGESTING

    Note over Worker,Storage: Stage 1: Ingestion & Probe
    Worker->>Storage: Download raw video via yt-dlp / stream
    Worker->>Worker: Run ffprobe (duration, fps, resolution)

    Note over Worker,Storage: Stage 2: Audio Extraction
    Worker->>Worker: FFmpeg extract 16kHz mono PCM WAV + EBU R128 Norm
    Worker->>Storage: Save normalized.wav

    Note over Worker,Storage: Stage 3: Transcription
    Worker->>DB: Update Status: TRANSCRIBING
    Worker->>Worker: faster-whisper CTranslate2 (CUDA/CPU)
    Worker->>Storage: Persist transcript.json (word-level timestamps)

    Note over Worker,LLM: Stage 4: Semantic Analysis
    Worker->>DB: Update Status: ANALYZING
    Worker->>LLM: Send transcript + prompt (Strict JSON Schema)
    LLM-->>Worker: Return Clip Candidates (hooks, start/end, virality scores)
    Worker->>DB: Persist Clip Records

    loop For each selected Clip
        Note over Worker,Storage: Stage 5: Plan & Caption Build
        Worker->>Worker: Calculate 9:16 layout (crop or blur-pad)
        Worker->>Worker: Generate ASS karaoke subtitles (word highlights)
        
        Note over Worker,Storage: Stage 6: FFmpeg Render
        Worker->>DB: Update Status: RENDERING (clip_id)
        Worker->>Worker: Execute NVENC hardware filtergraph
        Worker->>Storage: Save rendered_clip.mp4 + thumbnail.webp
    end

    Worker->>DB: Update Status: COMPLETED
    Worker->>Client: Emit WebSocket/SSE "JOB_COMPLETED"
```

---

## 4. Pipeline Stage Specifications & Technical Mechanics

### Stage 1: Ingestion & Media Validation
- **Input:** Direct MP4/MOV file upload OR web URL (YouTube, Vimeo, Twitter/X).
- **Execution:**
  - Streaming chunked download to local working scratch space (`/tmp/julius/{job_id}/source.mp4`).
  - Strict format verification via `ffprobe -v quiet -print_format json -show_format -show_streams`.
  - Guardrails: Reject streams > 4 hours or corrupt containers before allocating expensive downstream compute.

### Stage 2: Audio Extraction & EBU R128 Loudness Normalization
- **Purpose:** Provide an optimal audio track for both the transcription model and final video mix.
- **FFmpeg Execution Command:**
  ```bash
  ffmpeg -y -i source.mp4 -vn -af "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=16000" -ac 1 -c:a pcm_s16le audio_16k_normalized.wav
  ```
- **Guarantees:** Single-channel, 16,000 Hz sample rate, consistent speech intelligibility, silence-stripped headers.

### Stage 3: High-Performance Transcription & Word Alignment
- **Engine:** `faster-whisper` (CTranslate2 inference engine) with CUDA acceleration.
- **Model Size Selection:**
  - Host (RTX 3050 4GB): `base` or `small` with `compute_type="float16"` or `int8_float16` consumes ~1.2 GB VRAM.
  - Optional Cloud Fallback: Groq Whisper API (processing a 60-minute file in < 15 seconds) or Deepgram Nova-2.
- **Word Timestamps:** Every token contains `{word: str, start: float, end: float, confidence: float}`.
- **Output:** Standardized internal `TranscriptEntity` containing sentence segments and discrete word arrays.

### Stage 4: Semantic Intelligence & Viral Hook Scoring
- **Engine:** Google Gemini 2.0 / 1.5 Flash or OpenAI GPT-4o-mini via official SDKs.
- **Clean-Room Prompting Strategy:**
  - Provide whole transcript with timestamps in 5-second chunk blocks.
  - Instruct the model to act as a senior video editor specializing in short-form virality.
  - Require detection of standalone stories with:
    1. Strong opening hook (0–5 seconds).
    2. Core tension / insight / punchline (5–45 seconds).
    3. Satisfying resolution (45–60 seconds).
  - Enforce Pydantic JSON Schema response:
    ```json
    {
      "clips": [
        {
          "start_time": 142.5,
          "end_time": 198.2,
          "title": "Why Compilers Are Built Like Onion Layers",
          "hook": "You have been taught compilers wrong your entire life.",
          "virality_score": 92,
          "rationale": "High curiosity gap, clear educational insight, punchy cadence.",
          "suggested_tags": ["#programming", "#computerscience", "#tech"]
        }
      ]
    }
    ```

### Stage 5: Visual Framing & Aspect Ratio Conversion
Converting 16:9 landscape video (1920x1080) to 9:16 vertical video (1080x1920) is handled via three distinct layout presets:

1. **Preset A: Blurred Background Canvas (Safe & Universal)**
   - Target Canvas: 1080x1920.
   - Background: Source video cropped and scaled to 1080x1920, processed with high-radius Gaussian Blur (`boxblur=20:5` or `gblur=sigma=30`), dimmed by 40% (`eq=brightness=-0.2:contrast=0.9`).
   - Foreground: Original 16:9 video scaled to fit width (1080x608), centered at `y = (1920 - 608) / 2 = 656`, with a subtle drop shadow.

2. **Preset B: Dynamic Center Crop (High Energy / Single Speaker)**
   - Canvas: 1080x1920.
   - The central 608 pixels of width are cropped: `crop=ih*9/16:ih:(iw-ow)/2:0,scale=1080:1920`.

3. **Preset C: Split-Screen Dual Stream (Podcast / Gaming / Reaction)**
   - Top Half (1080x960): Primary speaker cropped to 9:8 aspect ratio.
   - Bottom Half (1080x960): Secondary speaker or reaction footage cropped to 9:8 aspect ratio.

### Stage 6: Dynamic Subtitle & Typography Engine
- **Format:** Advanced SubStation Alpha (`.ass` v4+ Script).
- **Why ASS?** SubStation Alpha provides millisecond-precise karaoke tags (`{\k<duration>}`), precise bounding box positioning, outline strokes, drop shadows, and custom font family references without requiring expensive multi-layer image rasterization in Python.
- **Safe Zone Compliance:**
  - Vertical positioning placed between `y = 1200` and `y = 1450` (on a 1920h canvas), safely avoiding platform UI elements (TikTok captions, profile icons, like buttons).
- **Karaoke Word Highlighting:**
  - Current word styled with primary highlight color (e.g., `#FFE800` yellow or `#00FFFF` cyan) with 110% font size scaling, while inactive words remain white with a dark outline.

### Stage 7: High-Speed Video Rendering via FFmpeg Filtergraph
All visual filters, crop operations, blur overlays, and subtitle streams are merged into a single-pass filtergraph to maximize NVENC hardware utilization:

```bash
ffmpeg -y \
  -ss {start_time} -to {end_time} -i source.mp4 \
  -filter_complex "\
    [0:v]split=2[bg_src][fg_src];\
    [bg_src]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=25:5,eq=brightness=-0.15[bg];\
    [fg_src]scale=1080:-1[fg];\
    [bg][fg]overlay=(W-w)/2:(H-h)/2[base];\
    [base]ass=subtitles.ass[final_v]" \
  -map "[final_v]" -map 0:a \
  -c:v h264_nvenc -preset p4 -tune hq -b:v 6000k -maxrate 8000k -bufsize 12000k -pix_fmt yuv420p \
  -c:a aac -b:a 192k -ar 48000 \
  -movflags +faststart \
  output_clip.mp4
```
*(If NVENC fails or is not available, the worker falls back dynamically to `-c:v libx264 -preset veryfast -crf 20`.)*

---

## 5. Domain Data Contracts (Pydantic v2 Specifications)

To enforce strict boundary integrity, all domain state transitions use strongly-typed contracts:

```python
from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field

class JobStatus(str, Enum):
    PENDING = "PENDING"
    INGESTING = "INGESTING"
    TRANSCRIBING = "TRANSCRIBING"
    ANALYZING = "ANALYZING"
    RENDERING = "RENDERING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"

class LayoutMode(str, Enum):
    BLURRED_BACKGROUND = "blurred_background"
    CENTER_CROP = "center_crop"
    SPLIT_SCREEN = "split_screen"

class WordTiming(BaseModel):
    word: str
    start: float = Field(..., description="Start timestamp in seconds")
    end: float = Field(..., description="End timestamp in seconds")
    probability: float = Field(default=1.0)

class TranscriptSegment(BaseModel):
    id: int
    start: float
    end: float
    text: str
    words: List[WordTiming]

class ClipCandidate(BaseModel):
    id: str
    job_id: str
    start_time: float
    end_time: float
    duration: float
    title: str
    hook: str
    virality_score: int = Field(..., ge=1, le=100)
    rationale: str
    tags: List[str]
    selected_for_render: bool = True

class SubtitleConfig(BaseModel):
    font_name: str = "Inter"
    font_size: int = 54
    primary_color: str = "&H00FFFFFF"     # White
    highlight_color: str = "&H0000E8FF"   # Electric Yellow / Gold (ASS hex BGR)
    outline_color: str = "&H00000000"     # Black outline
    outline_width: int = 3
    shadow_depth: int = 2
    max_words_per_line: int = 4
    uppercase: bool = True

class RenderPlan(BaseModel):
    clip_id: str
    source_video_path: str
    output_video_path: str
    start_time: float
    end_time: float
    layout: LayoutMode = LayoutMode.BLURRED_BACKGROUND
    subtitle_config: SubtitleConfig = Field(default_factory=SubtitleConfig)
    target_width: int = 1080
    target_height: int = 1920
    use_hardware_accel: bool = True
```

---

## 6. Distributed State, Concurrency & Reliability Engineering

### 6.1 Lease-Based Task Fencing
To prevent multiple workers from executing duplicate renders or zombie processes after a temporary worker freeze:
- When a worker claims a task from Redis, it acquires a **Distributed Lease Lock** with an explicit Time-To-Live (TTL = 180 seconds).
- The worker executes an asynchronous heartbeat task that refreshes the lease every 30 seconds while the pipeline stage is active.
- If a worker crashes or encounters an unhandled exception, the lease expires naturally.

### 6.2 Janitor Worker & Zombie Recovery
- A standalone background daemon (`JanitorWorker`) runs on a 60-second cron interval.
- It scans the database for jobs stuck in `INGESTING`, `TRANSCRIBING`, or `RENDERING` whose heartbeat has lapsed > 3 minutes.
- The Janitor automatically increments the job's retry counter. If retries < 3, it re-queues the job with an exponential backoff delay. If retries $\ge 3$, it marks the job as `FAILED` with an informative error trace and dispatches a Dead-Letter-Queue (DLQ) notification.
- It purges temporary scratch files (`/tmp/julius/*`) older than 6 hours to prevent disk saturation.

### 6.3 Idempotent Pipeline Caching
Each stage generates an artifact identified by a content-hash key:
- `audio_cache_key = SHA256(source_video_path + file_size)`
- `transcript_cache_key = SHA256(audio_cache_key + whisper_model_name)`
- `analysis_cache_key = SHA256(transcript_cache_key + prompt_version + llm_model)`
- If a job fails during Stage 6 (Rendering), restarting the job will immediately reuse the cached audio, transcript, and clip analysis, resuming execution directly at the rendering step within seconds.

---

## 7. Storage Abstraction Architecture

Julius implements an abstract `StorageService` interface allowing zero-downtime switching between storage targets:

```python
from abc import ABC, abstractmethod
from pathlib import Path

class IStorageService(ABC):
    @abstractmethod
    async def upload_file(self, local_path: Path, destination_key: str) -> str:
        """Uploads a local file and returns the canonical storage URI."""
        pass

    @abstractmethod
    async def download_file(self, storage_key: str, local_destination: Path) -> Path:
        """Downloads a remote asset to local disk."""
        pass

    @abstractmethod
    async def get_presigned_url(self, storage_key: str, expires_in_seconds: int = 3600) -> str:
        """Generates a temporary secure download URL for client playback."""
        pass

    @abstractmethod
    async def delete_file(self, storage_key: str) -> bool:
        """Deletes an asset from storage."""
        pass
```

- **Development Mode:** `LocalStorageService` writes to a local assets directory (`./data/storage/`) and serves files via FastAPI static mounts.
- **Production Mode:** `S3StorageService` (powered by `aioboto3` or standard AWS S3 / Cloudflare R2 / MinIO) streams directly to cloud buckets with signed CDN distribution URLs.

---

## 8. Deployment Topologies & Sizing

### 8.1 Local Developer / Single-Node Topology
- **Host:** Windows 11 / Linux with NVIDIA GPU (RTX 3050 4GB or CPU fallback).
- **Process Composition:**
  - Process 1: `uvicorn src.api.main:app --port 8000`
  - Process 2: `python -m src.workers.worker_pool --concurrency 2`
  - Process 3: Local Redis server (Docker or native Windows Redis port).
  - Database: Local SQLite file (`julius.db`) or local PostgreSQL container.

### 8.2 Production Kubernetes / Containerized Cloud Topology
```
[Cloudflare / AWS CloudFront]
              |
              v
[Ingress Controller / Traefik]
              |
              v
[FastAPI Pods (HPA: 2-10 replicas, CPU-based)]
              |
   +----------+----------+
   |                     |
   v                     v
[AWS ElastiCache Redis]  [AWS Aurora PostgreSQL]
   ^
   | Task Queue
+--+-----------------------------------------------+
|  KEDA (Kubernetes Event-driven Autoscaling)      |
|  Scales GPU workers based on Redis Queue depth   |
+--------------------------------------------------+
   |
   +---> [CPU Worker Pool: Ingest, Audio, Janitor] (t3.xlarge)
   |
   +---> [GPU Worker Pool: Whisper & NVENC Render] (g4dn.xlarge / g5.xlarge with T4/A10G)
```

---

## 9. Architectural Verification & Guarantees

1. **Separation of Concerns:** 100% decoupling between video processing engines and web APIs.
2. **Zero Code Duplication:** Unified Pydantic models for both API validation and worker task execution.
3. **Graceful Degradation:** Automatic fallbacks from GPU to CPU, from local Whisper to Cloud STT, and from NVENC to libx264.
4. **Deterministic Builds:** Pinned dependencies via `pyproject.toml` with strict semantic versioning.

