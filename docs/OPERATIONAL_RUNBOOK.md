# Julius Operational Runbook & Production Guide

This runbook provides actionable operational procedures, failure recovery guidelines, performance benchmarks, and hardening specifications for deploying and maintaining the **Julius AI Video Automation Platform** in production.

---

## 1. System Architecture & Topology

```mermaid
flowchart TD
    Client[Client / Webhook / Web App] -->|REST API / SSE| API[FastAPI Application :8000]
    API -->|Enqueue Job / Stream| Redis[(Redis Streams & Pub/Sub :6379)]
    API -->|Read / Write State| DB[(SQLite WAL / PostgreSQL)]
    
    subgraph Workers["Distributed Worker Pool"]
        W1[JobWorker 1]
        W2[JobWorker 2]
    end
    
    Redis -->|XREADGROUP / Lease Lock| W1
    Redis -->|XREADGROUP / Lease Lock| W2
    W1 -->|Heartbeat Lease Renewal| Redis
    W2 -->|Heartbeat Lease Renewal| Redis
    
    W1 -->|Publish SSE Telemetry| Redis
    W2 -->|Publish SSE Telemetry| Redis
    
    W1 -->|FFmpeg / Whisper GPU| HW[NVIDIA NVENC / CUDA]
    W2 -->|FFmpeg / Whisper GPU| HW
    
    W1 -->|Persist Job Updates| DB
    W2 -->|Persist Job Updates| DB
```

---

## 2. Production Hardening Features

Julius incorporates Phase 8 production hardening across all layers:

### 2.1 SSRF Protection (`julius.core.security`)
- **DNS Resolution & IP Validation:** All remote URLs submitted via `POST /api/v1/jobs` or ingested via `MediaDownloader` undergo strict DNS resolution before downloading.
- **Prohibited Endpoints:** Explicitly blocks:
  - Loopback addresses (`127.0.0.0/8`, `::1`, `localhost`)
  - Cloud instance metadata services (`169.254.169.254`, `metadata.google.internal`)
  - RFC 1918 private IPv4 subnets (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`)
  - IPv6 link-local and site-local addresses
- **Test Mode Bypass:** Configurable via `JULIUS_ALLOW_PRIVATE_URLS=false` (default: strict blocking).

### 2.2 Database Concurrency & SQLite WAL Mode
- **Write-Ahead Logging (WAL):** Automatically enabled on SQLite initialization (`PRAGMA journal_mode=WAL;`).
- **Busy Timeout:** 30,000ms busy timeout ensures concurrent readers and writers never experience `database is locked` deadlocks.
- **Connection Isolation:** Configured with `connect_args={"timeout": 30.0, "check_same_thread": False}`.

### 2.3 Worker Distributed Lease Renewal Heartbeat
- **Atomic Leases:** Workers acquire distributed locks via Redis (`julius:lease:job:{job_id}`) with a 600-second TTL upon dequeuing.
- **Background Renewal Loop:** An asynchronous heartbeat task runs every 60 seconds during active pipeline processing to extend the lease TTL via an atomic Lua script (`RENEW_LEASE_SCRIPT`).
- **Clean Teardown:** Upon job completion, cancellation, or failure, the heartbeat task is cancelled, and the lease is safely released.

### 2.4 Subprocess Lifecycle & Zombie Reaping
- All FFmpeg and FFprobe asynchronous subprocesses in `probe.py`, `extractor.py`, and `render_engine.py` are wrapped in guarded exception handlers.
- On `TimeoutError` or `asyncio.CancelledError`, the child process is terminated via `proc.kill()` and immediately reaped with `await proc.wait()` to prevent zombie child processes and leaking file descriptors.
- Partial or corrupt temporary files are unlinked in `finally` or exception blocks.

### 2.5 Resilient Server-Sent Events (SSE) Telemetry
- **Persistent Redis Stream Log:** Every published event is appended to `julius:events:stream:{job_id}` with an atomic monotonically increasing event ID.
- **Last-Event-ID Replay:** When a disconnected client reconnects with the `Last-Event-ID` HTTP header, all events published during the network flap are replayed before switching to live Pub/Sub.
- **Deduplication:** Internal `seen_event_ids` tracking prevents duplicate event delivery.
- **Sanitized Payloads:** Absolute drive paths and API keys are masked before leaving the server.

### 2.6 Offline Heuristic Semantic Fallback
- If cloud LLM providers (Gemini or OpenAI) encounter HTTP 429 rate limits, quotas, or network timeouts, the pipeline automatically falls back to `HeuristicSemanticAdapter`.
- Discovers clips using speech cadence, words-per-second density, and boundary snapping without dropping the job.
- Empty or zero-speech videos (e.g. ambient nature or music-only clips) are detected without sending empty tokens to LLMs.

---

## 3. Real Performance Benchmarks

*Measured on Windows 11 (64-bit), Intel Core i5/i7, NVIDIA GeForce RTX 3050 Laptop GPU (4096 MB VRAM).*

| Pipeline Stage | Input Media | Measured Latency | Throughput / RTF | Encoder / Tool |
| :--- | :--- | :--- | :--- | :--- |
| **Media Probe** | 10s 1080p MP4 | **61.29 ms** | Instantaneous | `ffprobe` |
| **Audio Extraction & EBU R128** | 10s 1080p MP4 | **0.300 s** | **0.030x RTF** (33x realtime) | FFmpeg `loudnorm` + `aresample` |
| **Whisper Turbo (Hindi)** | 8.33s Hindi speech | **0.272 s** | **0.033x RTF** (30x realtime) | faster-whisper CTranslate2 CUDA |
| **Whisper Turbo (English)** | 6.24s English speech | **0.315 s** | **0.050x RTF** (20x realtime) | faster-whisper CTranslate2 CUDA |
| **Semantic Intelligence** | 11 words transcript | **0.310 ms** | 1 candidate extracted | Heuristic Speech Density |
| **Video Rendering (1080x1920 9:16)**| 5.0s clip | **4.639 s** | **32.3 FPS** (0.928x RTF) | `h264_nvenc` (NVIDIA GPU) |

---

## 4. Operational Troubleshooting & Runbooks

### 4.1 Dead-Letter Queue (DLQ) Recovery
When a job fails after exhausting retries (`retry_count >= max_retries`), it is routed to `julius:stream:dead_letter`.

**To inspect dead-letter jobs:**
```bash
# Query dead letter entries via Redis CLI
redis-cli XRANGE julius:stream:dead_letter - + COUNT 10
```

**To replay a dead-letter job:**
```bash
# Re-enqueue the job using the Julius CLI
python -m julius.cli.main queue enqueue <JOB_ID> --priority 5
```

### 4.2 Handling GPU / NVENC Resource Starvation
If multiple workers exhaust GPU VRAM on an entry-level GPU (e.g. 4GB RTX 3050):
1. **GPU Semaphore:** Set `gpu_semaphore = asyncio.Semaphore(1)` (default in WorkerPool).
2. **CPU Fallback:** `FFmpegRenderEngine` detects NVENC initialization errors and automatically falls back to CPU `libx264` encoding.
3. **Whisper Precision:** Use `compute_type=int8_float16` or `float16` to cap Whisper memory consumption under 1.2 GB VRAM.

### 4.3 Redis Disconnection Recovery
- Redis connection pools utilize exponential retry policies.
- In-flight jobs remain unacknowledged in consumer group pending entries (`XPENDING`).
- Upon Redis reconnection, `recover_pending_messages()` re-claims abandoned jobs after `min_idle_recovery_seconds` (default: 120s).

---

## 5. Known Limitations
1. **Live Captions in Preview:** The browser video player previews the rendered MP4 with burned subtitles directly; WebVTT sidecar streaming is supported via `/api/v1/jobs/{job_id}/preview`.
2. **Devanagari Subtitle Font Dependency:** Accurate rendering of Hindi conjunct characters in ASS subtitles requires a Unicode OpenType font (e.g. *Nirmala UI* or *Noto Sans Devanagari*) installed in the system font directory.
3. **Single-Node SQLite Concurrency:** SQLite in WAL mode reliably scales up to tens of concurrent worker processes on local NVMe storage. For horizontally distributed multi-server deployments, configure `JULIUS_DATABASE_URL=postgresql+asyncpg://user:pass@host/julius`.

