# Julius System Architecture

This document details the architectural design, system boundaries, core data flows, state machine invariants, database schemas, and failure recovery protocols of the Julius autonomous video automation platform.

---

## 1. Executive Summary & Design Principles

Julius converts long-form video content (podcasts, lectures, interviews) into high-impact 9:16 vertical short-form clips optimized for YouTube Shorts, TikTok, and Instagram Reels. 

The system implements four core engineering principles:

1.  **Hexagonal Architecture (Ports and Adapters):** Core domain business rules have zero external dependencies. External systems—such as FFmpeg, Google Gemini, OpenAI, Whisper, Redis, and relational databases—are treated as swappable adapters behind strict abstract interfaces.
2.  **Single-Pass Filtergraph Pipeline:** Rendering avoids intermediate file writes and multi-pass transcoding. FFmpeg compiles background blurring, foreground scaling, and dynamic ASS karaoke caption burning into a single execution pass, maximizing hardware encoder utilization.
3.  **Deterministic State Machine with Distributed Leases:** Jobs transition through strictly validated states. Workers acquire distributed leases backed by Redis Streams with periodic heartbeat renewals to guarantee that tasks are processed once and recovered automatically during node crashes.
4.  **Graceful Degradation & Offline Parity:** The platform runs reliably in restricted environments. When cloud LLMs are unconfigured or rate-limited, the system automatically falls back to an offline heuristic analyzer based on speech density and acoustic pauses. If NVIDIA NVENC hardware acceleration is unavailable, it gracefully degrades to CPU encoding (`libx264`).

---

## 2. System Topology

Julius divides responsibilities between an asynchronous **Control Plane**, a distributed **Task Broker**, a multi-worker **Data Plane**, and a decoupled **Storage & Telemetry Layer**.

```mermaid
flowchart TD
    subgraph ClientLayer["Client Layer"]
        CLI["Julius CLI<br>(Typer / Rich)"]
        WebUI["Web Dashboard<br>(Next.js 14 / React Query)"]
    end

    subgraph ControlPlane["Control Plane (FastAPI Gateway)"]
        API["FastAPI REST Engine<br>(/api/v1)"]
        AuthMid["Auth & Rate Limiting<br>(JWT / Sliding Window)"]
        SSEHub["Telemetry Broadcaster<br>(Server-Sent Events)"]
        SSRF["SSRF Defense & URL Validator<br>(RFC 1918 / Cloud Metadata Filter)"]
    end

    subgraph BrokerLayer["Task Broker & State (Redis)"]
        RStream["Redis Stream<br>('julius:stream:jobs')"]
        CGroup["Consumer Group<br>('julius:group:workers')"]
        Leases["Distributed Lease Locks<br>(Lua Scripted Fencing)"]
        DLQ["Dead-Letter Stream<br>('julius:stream:dead_letter')"]
    end

    subgraph DataPlane["Data Plane (Worker Pool)"]
        Supervisor["Worker Pool Supervisor"]
        W1["Job Worker #1"]
        W2["Job Worker #N"]
        GPUSem["Async GPU Concurrency Semaphore"]
    end

    subgraph PipelineEngines["Pipeline Processing Engines"]
        Downloader["Media Downloader<br>(yt-dlp / HTTP Stream)"]
        AudioProc["Audio Normalizer<br>(FFmpeg EBU R128 Loudnorm)"]
        STT["CTranslate2 Whisper Engine<br>(faster-whisper + Silero VAD)"]
        Semantic["Semantic Intelligence<br>(Gemini 2.5 / GPT-4o-mini / Heuristic)"]
        Aligner["Boundary Aligner<br>(Word & Pause Snapping)"]
        Subtitles["Subtitle Engine<br>(ASS Karaoke Highlight Tags)"]
        Renderer["Single-Pass Render Engine<br>(FFmpeg 8.0 NVENC / libx264)"]
    end

    subgraph StorageLayer["Persistence & Storage Layer"]
        DB[("Metadata Store<br>SQLite WAL / Cloud SQL Postgres")]
        Scratch["Ephemeral Scratch SSD<br>('./temp/job_{id}')"]
        DurableStore["Durable Storage<br>(Local Disk / GCS Bucket)"]
    end

    %% Client to Control Plane
    CLI -->|HTTP / Direct Invocation| API
    WebUI -->|REST Requests| AuthMid
    AuthMid --> API
    API -->|Real-time Telemetry| SSEHub
    SSEHub -.->|SSE Stream (Last-Event-ID)| WebUI

    %% Control Plane to Ingestion & Broker
    API --> SSRF
    SSRF --> DB
    API -->|XADD Task| RStream
    RStream --> CGroup

    %% Broker to Data Plane
    CGroup -->|XREADGROUP / XCLAIM| Supervisor
    Supervisor --> W1
    Supervisor --> W2
    W1 <--> Leases
    W1 --> GPUSem

    %% Worker Execution Flow
    W1 --> Downloader
    Downloader --> Scratch
    W1 --> AudioProc
    AudioProc --> STT
    STT --> Semantic
    Semantic --> Aligner
    Aligner --> Subtitles
    Subtitles --> Renderer
    Renderer --> DurableStore

    %% Telemetry & Persistence updates
    W1 -->|State Transitions & Metadata| DB
    W1 -.->|Publish Stage Progress| SSEHub
    W1 -.->|NACK on Failure Exhaustion| DLQ
```

---

## 3. End-to-End Data Flow Pipeline

Every video processing job progresses through seven sequential stages:

```
[ Ingest & Validate ] -> [ Audio Normalization ] -> [ Multilingual STT ] -> [ Semantic Discovery ] -> [ Boundary Alignment ] -> [ Subtitle Synthesis ] -> [ Single-Pass Render ]
```

### Stage 1: Media Ingestion & Security Sanitization
*   **Input:** Public media URL (e.g., YouTube) or direct multipart file upload (`.mp4`, `.mov`, `.mkv`, `.webm`).
*   **Security Boundary:** URLs pass through [`validate_remote_url`](file:///e:/Code/JuliusPython/src/julius/core/security.py). The validator resolves target hostnames via DNS and rejects private, loopback, link-local, and cloud metadata addresses (`169.254.169.254`).
*   **Execution:** [`MediaDownloader`](file:///e:/Code/JuliusPython/src/julius/infrastructure/media/downloader.py) streams remote assets to an isolated scratch folder (`./temp/job_{job_id}/source.mp4`). It computes a streaming SHA-256 fingerprint and enforces a maximum file size limit (default: 2 GiB).
*   **Stream Probing:** [`MediaProbe`](file:///e:/Code/JuliusPython/src/julius/infrastructure/media/probe.py) runs `ffprobe` to verify video codecs, container duration, framerate, and audio track validity.

### Stage 2: Audio Extraction & Broadcast Loudness Normalization
*   **Why It Matters:** Raw video audio exhibits unpredictable levels, background noise, and multi-channel configurations that degrade Speech-to-Text accuracy.
*   **Execution:** [`AudioExtractor`](file:///e:/Code/JuliusPython/src/julius/infrastructure/audio/extractor.py) extracts and downmixes audio to a single-channel 16,000 Hz 16-bit PCM WAV file.
*   **Acoustic Standard:** The extraction pipeline applies FFmpeg's `loudnorm` filter calibrated to the international EBU R128 broadcast standard:
    *   Integrated Loudness Target: **-16.0 LUFS** ($\pm 1.0$ LUFS tolerance)
    *   Maximum True Peak: **-1.0 dBFS**
    *   Loudness Range Target: **11.0 LU**

### Stage 3: High-Performance Speech-to-Text with Word Timestamps
*   **Engine:** [`WhisperEngine`](file:///e:/Code/JuliusPython/src/julius/infrastructure/audio/whisper_engine.py) leverages `faster-whisper` based on the CTranslate2 inference engine, achieving 20x to 33x realtime transcription.
*   **Word-Level Timestamps:** The engine generates precise word timings ($\pm 50\text{ ms}$) required for synchronized karaoke animations.
*   **Voice Activity Detection (VAD):** Integrated Silero VAD filters out music passages, applause, and prolonged silence, preventing hallucinations and reducing decoding latency.
*   **Deduplication Cache:** [`TranscriptionCache`](file:///e:/Code/JuliusPython/src/julius/infrastructure/audio/transcription_cache.py) persists transcription results indexed by the source audio's SHA-256 fingerprint. Re-running the pipeline on identical media resolves instantaneously from disk.

### Stage 4: Semantic Content Intelligence
*   **Prompt Architecture:** [`VIRAL_ANALYSIS_SYSTEM_PROMPT`](file:///e:/Code/JuliusPython/src/julius/infrastructure/llm/prompts.py) instructs the LLM to act as a viral editorial producer. The model evaluates narrative tension, emotional hooks, punchlines, and educational value.
*   **Structured Output:** Cloud providers (Gemini 2.5 Flash Lite or OpenAI GPT-4o-mini) return strictly validated JSON matching [`LLMSemanticAnalysisResponse`](file:///e:/Code/JuliusPython/src/julius/infrastructure/llm/schemas.py), containing 1 to 5 candidate clips with virality scores (1–100), hook descriptions, and target timestamps.
*   **Offline Fallback:** If cloud APIs are unreachable, [`HeuristicSemanticAdapter`](file:///e:/Code/JuliusPython/src/julius/infrastructure/llm/heuristic_adapter.py) detects high-cadence speech clusters separated by natural conversational pauses.

### Stage 5: Timestamp Boundary Alignment
*   **Why It Matters:** LLMs generate approximate timestamps based on high-level sentences. Cutting raw video on loose timestamps cuts words in half or interrupts closing thoughts.
*   **Execution:** [`ClipBoundaryAligner`](file:///e:/Code/JuliusPython/src/julius/infrastructure/llm/boundary_aligner.py) takes the LLM's start/end timestamps and snaps them to the exact boundaries of spoken words and sentence segments:
    *   Start Boundary: Snaps to the beginning of the initial word token or preceding pause.
    *   End Boundary: Snaps to the terminal punctuation or natural silence pause ($> 0.6\text{s}$) within a configurable window (target duration: 25s–75s).

### Stage 6: ASS Subtitle Synthesis & Layout Compilation
*   **Dynamic Highlighting:** [`SubtitleGenerator`](file:///e:/Code/JuliusPython/src/julius/infrastructure/media/subtitles.py) converts aligned word timestamps into Advanced SubStation Alpha (`.ass`) scripts. It utilizes `{\k<duration>}` karaoke override tags to highlight active words in bright accent color (e.g., `#FFE800`) while past words render in clean white.
*   **UI Safe-Zone Margins:** Bottom margins are offset by 280 pixels to keep captions clear of TikTok and Reels interface overlays (like buttons, sound titles, and descriptions).
*   **Typography & Script Support:** Latin text is capitalized for social visual punch. For Hindi or Hinglish dialogue, the generator switches font styling to Nirmala UI with full Devanagari script shaping.

### Stage 7: Single-Pass Hardware-Accelerated Rendering
*   **Filtergraph Assembly:** [`FFmpegFiltergraphBuilder`](file:///e:/Code/JuliusPython/src/julius/infrastructure/media/ffmpeg_builder.py) constructs an optimized filtergraph string based on the chosen [`LayoutMode`](file:///e:/Code/JuliusPython/src/julius/domain/models/render.py):
    *   `BLURRED_BACKGROUND` (Default): Splits input video. The background layer scales to fill 1080x1920, applies a `boxblur=25:5` blur, and darkens brightness by -15%. The foreground layer scales proportionally and overlays cleanly in the center.
    *   `CENTER_CROP`: Crops the central 9:16 aspect ratio ($608\times 1080$) and scales up to $1080\times 1920$.
    *   `SPLIT_SCREEN`: Splits two distinct camera regions into a 50/50 vertical stack.
*   **Encoder Selection:** [`FFmpegRenderEngine`](file:///e:/Code/JuliusPython/src/julius/infrastructure/media/render_engine.py) probes for NVIDIA NVENC (`h264_nvenc`, `-preset p4 -cq 23`). If GPU encoding fails, it immediately falls back to high-quality CPU encoding (`libx264`, `-preset fast -crf 22`).
*   **Windows Path Safety:** Drive colons and slashes are escaped (`C\\:/...`) to prevent filtergraph syntax errors on Windows hosts.

---

## 4. State Management & Deterministic State Machine

Jobs move through a strictly validated lifecycle. Transitions that violate the state machine raise an immediate `ValueError`, preventing state corruption.

```mermaid
stateDiagram-v2
    [*] --> QUEUED
    QUEUED --> DOWNLOADING
    DOWNLOADING --> PREPARING_AUDIO
    PREPARING_AUDIO --> TRANSCRIBING
    TRANSCRIBING --> ANALYZING
    ANALYZING --> RENDERING
    RENDERING --> COMPLETED
    
    QUEUED --> CANCELLED
    DOWNLOADING --> CANCELLED
    PREPARING_AUDIO --> CANCELLED
    TRANSCRIBING --> CANCELLED
    ANALYZING --> CANCELLED
    RENDERING --> CANCELLED
    
    QUEUED --> FAILED
    DOWNLOADING --> FAILED
    PREPARING_AUDIO --> FAILED
    TRANSCRIBING --> FAILED
    ANALYZING --> FAILED
    RENDERING --> FAILED

    COMPLETED --> [*]
    FAILED --> [*]
    CANCELLED --> [*]
```

### State Definitions & Invariants

| State | Transient / Terminal | Description | Invariants & Pre-conditions |
| :--- | :---: | :--- | :--- |
| `QUEUED` | Transient | Job registered in database and pushed to Redis Stream. | Source URL or local upload path must exist. |
| `DOWNLOADING` | Transient | Worker has dequeued task and is streaming raw media. | Distributed lease acquired on `job:{job_id}`. |
| `PREPARING_AUDIO` | Transient | Extracting 16kHz mono WAV and applying EBU R128 loudness. | Source media file verified by `ffprobe`. |
| `TRANSCRIBING` | Transient | Executing Whisper STT inference. | Normalized WAV file exists in scratch storage. |
| `ANALYZING` | Transient | Querying LLM and aligning segment boundaries. | Valid `TranscriptEntity` with word timings. |
| `RENDERING` | Transient | Compiling ASS subtitles and executing FFmpeg NVENC/CPU render. | At least one `ClipCandidate` identified. |
| `COMPLETED` | **Terminal** | Rendered vertical clips verified on disk. | Final video probe confirms $1080\times 1920$ resolution. |
| `FAILED` | **Terminal** | Pipeline halted due to unrecoverable exception or retries exhausted. | Diagnostic error message and details logged in DB. |
| `CANCELLED` | **Terminal** | Operator manually requested abortion via API or CLI. | Worker releases distributed lease and purges scratch. |

### Distributed Lease Fencing & Recovery

To prevent race conditions and duplicate processing across distributed workers:

1.  **Lease Acquisition:** Before processing, the worker issues an atomic Redis command:
    ```redis
    SET julius:lease:job:{job_id} {worker_id} NX EX 600
    ```
2.  **Heartbeat Renewal:** A background worker task renews the lease every 60 seconds via an atomic Lua script:
    ```lua
    if redis.call("get", KEYS[1]) == ARGV[1] then
        return redis.call("expire", KEYS[1], ARGV[2])
    else
        return 0
    end
    ```
3.  **Zombie Job Recovery (`XCLAIM`):** If a worker terminates abruptly (e.g., node preemption or hardware failure), its lease expires. Surviving workers inspect pending tasks using `XPENDING` and claim idle tasks older than 120 seconds (`min_idle_recovery_seconds`) via `XCLAIM`.
4.  **Dead-Letter Handling:** Tasks that fail repeatedly are pushed to `julius:stream:dead_letter` after reaching `max_retries` (default: 3).

---

## 5. Persistence & Database Schemas

The database tier is designed with **dual-engine parity**: SQLite (with WAL mode enabled) provides zero-configuration local execution, while Cloud SQL PostgreSQL supports enterprise multi-instance clustering. 

Both engines use identical SQLAlchemy 2.0 async models ([`src/julius/infrastructure/storage/sqlite_repository.py`](file:///e:/Code/JuliusPython/src/julius/infrastructure/storage/sqlite_repository.py)).

### SQLite Concurrency Settings
On startup, [`init_db`](file:///e:/Code/JuliusPython/src/julius/infrastructure/storage/sqlite_repository.py#L125) configures the SQLite connection pool with production-grade pragmas:
```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = NORMAL;
PRAGMA busy_timeout = 30000;
```
*   `journal_mode = WAL`: Allows concurrent readers to read without blocking writers, and writers to commit without blocking readers.
*   `busy_timeout = 30000`: Causes concurrent connections to wait up to 30 seconds for locks to clear before raising a lock error.

### Relational Schema: `jobs`

| Column | Type | Nullable | Default | Description |
| :--- | :--- | :---: | :---: | :--- |
| `id` | `VARCHAR(64)` | No | - | Primary Key. Unique job identifier (e.g., `job-uuid`). |
| `user_id` | `VARCHAR(64)` | Yes | `NULL` | Foreign key referencing `users.id` for multi-tenant isolation. |
| `source_url` | `TEXT` | Yes | `NULL` | Original remote URL if ingested from web. |
| `local_source_path`| `TEXT` | Yes | `NULL` | Filesystem path to cached or uploaded master video. |
| `status` | `VARCHAR(32)` | No | `'QUEUED'` | Current lifecycle state (Indexed). |
| `current_stage` | `VARCHAR(64)` | Yes | `NULL` | Human-readable pipeline step description. |
| `stage_progress` | `FLOAT` | No | `0.0` | Normalized stage execution progress ($0.0$ to $1.0$). |
| `error_message` | `TEXT` | Yes | `NULL` | High-level failure reason. |
| `error_details` | `JSON` | Yes | `NULL` | Diagnostic dictionary (stack trace, worker ID, retry count). |
| `retry_count` | `INTEGER` | No | `0` | Number of times this job has been retried. |
| `max_retries` | `INTEGER` | No | `3` | Maximum permitted retry attempts. |
| `cancellation_requested` | `BOOLEAN` | No | `FALSE` | Flag checked by workers between stages to abort execution. |
| `media_metadata` | `JSON` | Yes | `NULL` | Technical stream attributes probed by ffprobe. |
| `transcript_path` | `TEXT` | Yes | `NULL` | Path to persistent word-aligned transcript JSON file. |
| `clip_candidates` | `JSON` | No | `'[]'` | Serialized list of candidate clip metadata. |
| `rendered_clips` | `JSON` | No | `'[]'` | Metadata of successfully rendered output clips (paths, duration, resolution). |
| `clips` | `JSON` | No | `'[]'` | Array of rendered clip output paths for quick retrieval. |
| `created_at` | `TIMESTAMP` | No | UTC Now | Job creation timestamp (Indexed). |
| `updated_at` | `TIMESTAMP` | No | UTC Now | Timestamp of last state mutation. |
| `completed_at` | `TIMESTAMP` | Yes | `NULL` | Timestamp of terminal completion or failure. |

### Relational Schema: `users`

| Column | Type | Nullable | Default | Description |
| :--- | :--- | :---: | :---: | :--- |
| `id` | `VARCHAR(64)` | No | - | Primary Key. Unique user account identifier. |
| `email` | `VARCHAR(255)`| No | - | Unique user email address (Indexed). |
| `hashed_password` | `VARCHAR(255)`| No | - | Salted bcrypt password hash. |
| `full_name` | `VARCHAR(128)`| Yes | `NULL` | Display name of the operator. |
| `is_verified` | `BOOLEAN` | No | `FALSE` | Email verification flag. |
| `is_active` | `BOOLEAN` | No | `TRUE` | Account operational status. |
| `created_at` | `TIMESTAMP` | No | UTC Now | Account registration timestamp (Indexed). |
| `updated_at` | `TIMESTAMP` | No | UTC Now | Account modification timestamp. |

---

## 6. External Service Integrations & Operational Guardrails

```
+-------------------+------------------------------+------------------------------------+---------------------------------------+
| External Service  | Integration Purpose          | Transport / Protocol               | Operational Guardrail & Resilience    |
+-------------------+------------------------------+------------------------------------+---------------------------------------+
| yt-dlp            | Ingest remote web video      | Process Execution / HTTPS Stream   | SSRF validation, 2GB size cap,        |
|                   |                              |                                    | 300s socket timeout                   |
+-------------------+------------------------------+------------------------------------+---------------------------------------+
| faster-whisper    | Word-level transcription     | CTranslate2 C++ / CUDA Bindings    | Silero VAD, SHA-256 disk cache,       |
|                   |                              |                                    | GPU semaphore locking                 |
+-------------------+------------------------------+------------------------------------+---------------------------------------+
| Google Gemini API | Viral hook intelligence      | HTTPS REST (google-genai SDK)      | Pydantic JSON schema enforcement,     |
|                   |                              |                                    | Tenacity backoff, Heuristic fallback  |
+-------------------+------------------------------+------------------------------------+---------------------------------------+
| OpenAI API        | Alternative LLM analyzer     | HTTPS REST (openai SDK)            | Strict JSON schema mode, rate-limit   |
|                   |                              |                                    | error catch, Heuristic fallback       |
+-------------------+------------------------------+------------------------------------+---------------------------------------+
| Redis             | Task queues, leases & SSE    | RESP2 Protocol (redis.asyncio)     | Consumer groups, heartbeat leases,    |
|                   |                              |                                    | XCLAIM orphan recovery, DLQ           |
+-------------------+------------------------------+------------------------------------+---------------------------------------+
| FFmpeg & ffprobe  | Probing, audio & rendering   | Subprocess / UNIX & Win32 Pipes    | Single-pass filtergraphs, Win32 path  |
|                   |                              |                                    | escaping, NVENC -> CPU auto-fallback  |
+-------------------+------------------------------+------------------------------------+---------------------------------------+
```

---

## 7. Edge Cases, Failure Modes & Invariants

```
+------------------------------------+-------------------------------------------+-------------------------------------------------------+
| Failure Mode / Edge Case           | Detection Mechanism                       | Architectural Mitigation                              |
+------------------------------------+-------------------------------------------+-------------------------------------------------------+
| SSRF Network Exfiltration Attack   | validate_remote_url DNS inspection        | Blocks RFC 1918 private IPs, loopbacks, and           |
|                                    |                                           | 169.254.169.254 metadata endpoints before socket opens|
+------------------------------------+-------------------------------------------+-------------------------------------------------------+
| Worker Process Abrupt Termination  | Redis lease TTL expiry (600s)             | Surviving workers execute XCLAIM on idle pending      |
| (SIGKILL / Node Preemption)        |                                           | tasks; state machine recovers job without data loss   |
+------------------------------------+-------------------------------------------+-------------------------------------------------------+
| GPU Out-of-Memory (OOM)            | CUDA runtime exception during NVENC       | FFmpegRenderEngine automatically catches hardware     |
|                                    | encoding                                  | failure and executes single-pass libx264 CPU fallback |
+------------------------------------+-------------------------------------------+-------------------------------------------------------+
| Word Clipping Mid-Syllable         | ClipBoundaryAligner timestamp verification| Snaps start/end boundaries to nearest spoken word     |
|                                    |                                           | token and silence pause (>0.6s)                       |
+------------------------------------+-------------------------------------------+-------------------------------------------------------+
| Cloud LLM Outage or Rate Limiting  | HTTP 429/503 or MissingApiKeyError caught | Automatically delegates analysis to offline           |
|                                    | in AnalyzeTranscriptUseCase               | HeuristicSemanticAdapter based on speech density      |
+------------------------------------+-------------------------------------------+-------------------------------------------------------+
| Operator In-Flight Cancellation    | _check_cancellation polling repository    | Worker aborts active FFmpeg subprocess, purges        |
|                                    | before each major stage transition        | scratch disk directory, and transitions to CANCELLED  |
+------------------------------------+-------------------------------------------+-------------------------------------------------------+
| Client SSE Disconnection mid-job   | Starlette client disconnect detection     | EventService maintains a memory ring buffer; client   |
|                                    |                                           | reconnects with Last-Event-ID to replay missed events |
+------------------------------------+-------------------------------------------+-------------------------------------------------------+
| Database Concurrency Contention    | SQLite busy exception                     | WAL mode enabled with 30s busy timeout and async      |
|                                    |                                           | session pools preventing locked database errors       |
+------------------------------------+-------------------------------------------+-------------------------------------------------------+
```

---

## 8. Security & Operational Assumptions

1.  **Network Isolation:** In production environments, Data Plane Workers should be deployed in private subnets with egress limited to authorized LLM APIs and Cloud Object Storage.
2.  **API Key & Secret Sanitization:** Sensitive credentials (`JULIUS_JWT_SECRET_KEY`, `JULIUS_GEMINI_API_KEY`) must never appear in diagnostic logs. The logging system and event streaming service automatically redact filesystem paths and credentials before dispatching payloads to clients.
3.  **Constant-Time Comparisons:** Protected API routes verify authentication tokens and API keys using constant-time comparisons (`secrets.compare_digest`) to prevent timing side-channel attacks.
4.  **Hardware Concurrency:** Whisper STT inference and NVENC video rendering are protected by an `asyncio.Semaphore` (default: 1 per worker) to prevent GPU memory saturation and thermal throttling.

