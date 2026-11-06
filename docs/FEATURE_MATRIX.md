# Julius Feature Matrix & Scope Categorization
**Project:** Julius – Autonomous AI Video Automation & Short-Form Content Generation Platform  
**Document Version:** 1.0.0  
**Classification:** Product Scope, Feature Prioritization & Acceptance Criteria  
**Sprint Baseline:** 24-Hour MVP vs. Post-MVP vs. Enterprise Roadmap  

---

## 1. Scope Prioritization Framework

To maximize engineering velocity and deliver a battle-tested, high-reliability video automation platform within a **24-hour development sprint**, features are categorized into three distinct operational tiers:

- **Tier 1 (P0 - MVP Critical):** Absolute must-have capabilities required for end-to-end ingestion, transcription, AI segment selection, vertical layout conversion, animated subtitle burning, rendering, and API access. Must be 100% operational within the 24-hour sprint.
- **Tier 2 (P1 - Phase 2 Enhancements):** Features that enhance quality, visual aesthetics, or operator control (e.g., dynamic active speaker tracking, multi-speaker split layouts, custom logo branding, automated sound ducking).
- **Tier 3 (P2 - Enterprise Scale):** Advanced multi-tenant isolation, team billing, direct social media publishing OAuth, and Kubernetes auto-scaling.

---

## 2. Comprehensive Feature Matrix

| Feature | Tier | Priority | Complexity | Prerequisites / Dependencies | Acceptance Criteria & Edge Cases |
| :--- | :---: | :---: | :---: | :--- | :--- |
| **Direct Media Ingestion** | Tier 1 | **P0 (MVP)** | Medium | `yt-dlp`, `requests`, `aiofiles` | **Acceptance:** Ingests local MP4/MOV files up to 2GB and YouTube URLs up to 2 hours. Downloads cleanly into working scratch space.<br>**Edge Cases:** Network disconnects, invalid URLs, YouTube rate limiting, private/geo-restricted videos. |
| **Media Probing & Sanitization** | Tier 1 | **P0 (MVP)** | Low | `ffprobe` (FFmpeg) | **Acceptance:** Extracts accurate duration, width, height, fps, video codec, audio sample rate, and audio channel count.<br>**Edge Cases:** Corrupted MP4 headers, variable framerate (VFR) footage, missing audio stream. |
| **Audio Extraction & Normalization** | Tier 1 | **P0 (MVP)** | Low | `ffmpeg`, `loudnorm` filter | **Acceptance:** Generates 16kHz 16-bit mono PCM WAV normalized to EBU R128 (-16 LUFS integrated).<br>**Edge Cases:** Extreme dynamic range audio (whispers + gunshots), multi-channel 5.1 surround downmix. |
| **Speech-to-Text with Word Timestamps** | Tier 1 | **P0 (MVP)** | High | `faster-whisper`, CUDA / PyTorch | **Acceptance:** Generates full text transcript with exact start/end timestamps per word ($\pm 50$ms accuracy).<br>**Edge Cases:** Heavy background music, overlapping speech, strong regional accents, silence stretches. |
| **Semantic AI Viral Clip Extraction** | Tier 1 | **P0 (MVP)** | High | Google Gemini 2.0/1.5 API / OpenAI API | **Acceptance:** Returns structured JSON containing 1–5 candidate clips, each with start/end bounds (30–60s), virality score (1–100), title, and hook.<br>**Edge Cases:** Incoherent speech, low-content videos, LLM token budget exhaustion, prompt hallucination. |
| **9:16 Blurred Background Layout** | Tier 1 | **P0 (MVP)** | Medium | FFmpeg `boxblur`, `scale`, `overlay` | **Acceptance:** Renders clean 1080x1920 video with blurred, dimmed background and sharp, centered 16:9 foreground with zero distortion.<br>**Edge Cases:** Vertical 9:16 source videos (pass through without double-blur), 4:3 legacy aspect ratios. |
| **9:16 Smart Center Crop Layout** | Tier 1 | **P0 (MVP)** | Low | FFmpeg `crop`, `scale` | **Acceptance:** Crops central 608x1080 area and scales up to 1080x1920 with crisp edge definition.<br>**Edge Cases:** Subject positioned far on the lateral edge (off-center). |
| **Dynamic Karaoke Subtitles** | Tier 1 | **P0 (MVP)** | High | ASS SubStation Alpha / `libass` | **Acceptance:** Generates animated captions where active spoken words light up in accent color (e.g., #FFE800) in sync with speech. Max 3–5 words per line.<br>**Edge Cases:** Rapid speech (>200 WPM), punctuation formatting, non-ASCII Unicode characters. |
| **Hardware Video Encoding (NVENC/CPU)**| Tier 1 | **P0 (MVP)** | Medium | FFmpeg (`h264_nvenc` + `libx264`) | **Acceptance:** Renders final 1080x1920 H.264 MP4 with AAC audio at 30/60 fps. Uses NVENC when available; auto-falls back to CPU if GPU is busy.<br>**Edge Cases:** GPU out of memory (OOM), driver crash, missing NVENC encoders. |
| **Async Task Queue & Job State Machine** | Tier 1 | **P0 (MVP)** | High | `redis`, `sqlalchemy`, SQLite/Postgres | **Acceptance:** Submits job asynchronously; state machine transitions deterministically through all 7 stages; provides idempotent recovery.<br>**Edge Cases:** Worker process SIGKILL, Redis connection drop, duplicate job submissions. |
| **FastAPI REST & Event Streaming API** | Tier 1 | **P0 (MVP)** | Medium | `fastapi`, `uvicorn`, SSE/WebSockets | **Acceptance:** Full REST endpoints for job creation, status polling, clip retrieval, and real-time progress event streaming.<br>**Edge Cases:** Client disconnection mid-stream, payload validation rejections. |
| **CLI Runner Tool (`julius-cli`)** | Tier 1 | **P0 (MVP)** | Low | `click` / `typer`, `rich` | **Acceptance:** Operators can run `julius process <url>` directly from terminal with live terminal progress bars.<br>**Edge Cases:** Terminal window resizing, keyboard interrupt (Ctrl+C) graceful shutdown. |
| **Active Speaker Face Tracking** | Tier 2 | P1 (Phase 2) | High | `mediapipe` or `opencv` | **Acceptance:** Detects speaker face bounding box and smoothly interpolates crop coordinates toward active speaker.<br>**Edge Cases:** Multiple speakers talking at once, speakers walking off screen, profile views. |
| **Multi-Speaker Split Layout** | Tier 2 | P1 (Phase 2) | High | FFmpeg complex filter, MediaPipe | **Acceptance:** Splits 9:16 canvas into upper and lower frames for interview or podcast formats.<br>**Edge Cases:** Single speaker video (auto-detect and downgrade to blurred-background). |
| **Audio Ducking & B-Roll Mixing** | Tier 2 | P1 (Phase 2) | Medium | FFmpeg `sidechaincompress` | **Acceptance:** Automatically ducks background music volume during spoken dialogue.<br>**Edge Cases:** Inaudible voice track, music louder than speech. |
| **Custom Watermarking & Brand Kits** | Tier 2 | P1 (Phase 2) | Low | FFmpeg overlay | **Acceptance:** Overlays customizable PNG logos and branding cards at specified canvas coordinates.<br>**Edge Cases:** Transparent PNG alpha blending bugs. |
| **Direct Social Media Auto-Publishing** | Tier 3 | P2 (Enterprise) | High | YouTube Data API, TikTok API, Meta Graph | **Acceptance:** Uploads rendered clip directly to social platforms with scheduled release dates and tags.<br>**Edge Cases:** OAuth token expiration, platform upload rate limits, video copyright flags. |
| **Multi-Tenant Organizations & RBAC** | Tier 3 | P2 (Enterprise) | High | PostgreSQL, JWT RBAC, Stripe | **Acceptance:** Isolated tenant namespaces, user quotas, subscription tiers, and audit logging.<br>**Edge Cases:** Quota overages, concurrent tenant queue starvation. |
| **Kubernetes Autoscaling with KEDA** | Tier 3 | P2 (Enterprise) | High | Kubernetes, Helm, KEDA | **Acceptance:** Auto-scales GPU worker pods from 0 to N based on pending Redis queue depth.<br>**Edge Cases:** Cloud GPU spot instance preemption, cold start latency. |

---

## 3. 24-Hour MVP Feature Scope (Strict Inclusion List)

The following 8 components form the strict boundary of the **24-Hour Julius MVP**. No Tier 2 or Tier 3 features will be built until all Tier 1 components satisfy their acceptance tests:

```
[ Julius 24-Hour MVP Core Engine ]
├── 1. Ingestion: Local MP4/MOV upload + YouTube URL resolution via yt-dlp
├── 2. Extraction: FFmpeg 16kHz mono audio extraction + EBU R128 loudness normalization
├── 3. Transcription: faster-whisper (CUDA/CPU) with word-level start/end timestamps
├── 4. Analysis: Google Gemini / OpenAI structured prompt producing ClipCandidates
├── 5. Subtitles: SubStation Alpha (.ass) karaoke generator with active-word highlighting
├── 6. Layout: FFmpeg 9:16 filtergraph (Blurred Background & Smart Center-Crop)
├── 7. Renderer: Single-pass FFmpeg compilation with NVENC / libx264 fallback
└── 8. Gateway: FastAPI REST endpoints + Redis async worker queue + CLI runner
```

---

## 4. MVP Acceptance Test Specifications

Every MVP component must pass the following verifiable criteria:

### Test Case 1: Ingestion & Probe Validation
- **Given:** A valid YouTube URL (e.g., standard 1080p 10-minute podcast clip) or local sample MP4.
- **When:** Handled by `IngestionWorker`.
- **Then:**
  1. File is saved to local scratch directory with unique UUID.
  2. `ffprobe` returns duration $>0$, resolution is recorded, video stream is H.264/VP9/AV1, audio is AAC/Opus.
  3. Execution completes with exit code 0.

### Test Case 2: Audio Normalization Verification
- **Given:** Ingested media file.
- **When:** Handled by `AudioExtractor`.
- **Then:**
  1. Extracted file is valid WAV: 16,000 Hz, 1 channel, 16-bit PCM.
  2. Integrated loudness is measured between $-17.0$ LUFS and $-15.0$ LUFS.
  3. Peak audio amplitude does not exceed $-1.0$ dBFS.

### Test Case 3: Word-Level Transcription Verification
- **Given:** Normalized 16kHz WAV file.
- **When:** Handled by `WhisperTranscriber`.
- **Then:**
  1. Returns `TranscriptEntity` containing at least one segment.
  2. Total words $>0$.
  3. Every word has $start < end$ and $duration > 0$.
  4. Timestamp delta between consecutive words is monotonically increasing.

### Test Case 4: Semantic Clip Extraction Contract
- **Given:** A complete transcript with word timestamps.
- **When:** Evaluated by `SemanticAnalyzer` against LLM API.
- **Then:**
  1. Response parses strictly into `List[ClipCandidate]`.
  2. Each clip duration is between 25.0 and 75.0 seconds.
  3. `virality_score` is an integer between 1 and 100.
  4. `hook` is non-empty string.

### Test Case 5: ASS Subtitle Script Generation
- **Given:** A `ClipCandidate` with words falling between $t_{start}$ and $t_{end}$.
- **When:** Processed by `SubtitleEngine`.
- **Then:**
  1. Produces valid `.ass` script file with valid `[Script Info]`, `[V4+ Styles]`, and `[Events]` sections.
  2. Subtitle dialogue lines contain valid karaoke `{\k<centiseconds>}` tags.
  3. Timestamps are offset relative to the clip start ($t=0.0s$).

### Test Case 6: FFmpeg Render & Output Verification
- **Given:** Ingested video, valid `ClipCandidate`, and generated `.ass` file.
- **When:** Executed by `FFmpegRenderer` with `h264_nvenc` or `libx264`.
- **Then:**
  1. Render exits with returncode 0.
  2. Output video file exists and is $> 100$ KB.
  3. `ffprobe` on output confirms: width = 1080, height = 1920 (9:16 vertical), pixel format = `yuv420p`, audio codec = `aac`.
  4. Actual video duration matches `end_time - start_time` $\pm 0.5$ seconds.
  5. Audio is in sync with visual speech.

### Test Case 7: API Job Lifecycle & Concurrency
- **Given:** Running FastAPI app and Redis worker.
- **When:** `POST /api/v1/jobs` is called with a video URL.
- **Then:**
  1. Immediately returns `202 Accepted` with `job_id`.
  2. Polling `GET /api/v1/jobs/{job_id}` progresses from `PENDING` $\rightarrow$ `TRANSCRIBING` $\rightarrow$ `ANALYZING` $\rightarrow$ `RENDERING` $\rightarrow$ `COMPLETED`.
  3. When `COMPLETED`, returns array of generated clips with direct streaming/download URLs.

