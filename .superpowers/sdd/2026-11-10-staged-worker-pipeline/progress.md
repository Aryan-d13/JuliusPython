# SDD ledger — plan: docs/superpowers/plans/2026-11-10-staged-worker-pipeline.md

## Pre-Flight Scan & Rulings
| Task Pair | Produces / Consumes | Scan Result | Ruling |
| :--- | :--- | :--- | :--- |
| Task 1 & Task 4 | Task 1 produces `JobStatus.PENDING`, Task 4 routes `download` stage | Clean alignment. Jobs enter `PENDING` in `julius:stream:download`. | Approved. |
| Task 2 & Task 5 | Task 2 produces stream metadata (`video`/`audio`), Task 5 emits it | Clean alignment. Downloader progress reports stream type directly. | Approved. |
| Task 3 & Task 5 | Task 3 allows `.mp4` into `transcribe`, Task 5 passes `source.mp4` | Clean alignment. Eliminates `loudnorm` filter and WAV generation. | Approved. |
| Task 6 & Task 7 | Task 6 removes priority requirement, Task 7 removes UI select | Clean alignment. UI and API both treat priority as 0. | Approved. |

## Progress
- [x] Task 1: Job Domain Model - Add `PENDING` State & Transition Machine (commit: 55476a6)
- [x] Task 2: Downloader Dual-Stream Telemetry (Video vs Audio DASH Passes) (commit: c0ac5e3)
- [x] Task 3: Direct Media Ingestion into Whisper (Bypassing `loudnorm` Bottleneck) (commit: 81af5e6)
- [x] Task 4: Multi-Stage Redis Queue Streams (commit: b2c57f6)
- [x] Task 5: Staged Assembly-Line Worker & WorkerPool (commit: f5dbee5)
- [x] Task 6: API Route Updates - Default Enqueue to Download Stage & Remove Priority (commit: af1f4a2)
- [x] Task 7: Frontend UI Redesign - Remove Priority & Modernize Pipeline Stages (commit: ad9c055)
- [x] Task 8: Full End-to-End Verification & Launcher Configuration (commit: 842b1a4)

