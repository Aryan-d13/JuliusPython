# Task 7 Report: Frontend UI Redesign - Remove Priority & Modernize Pipeline Stages

**Commit Hash:** `ad9c055`  
**Status:** COMPLETED  
**Date:** 2026-11-10  

## Overview
Redesigned and modernized the Next.js frontend UI to align with the staged worker pipeline architecture:
1. **Removed "Processing Priority" Field:** Cleaned up project creation form (`projects/new/page.tsx`), removing the priority dropdown and schema validation. Submissions default priority to 0.
2. **Updated Ingestion Copy:** Removed outdated EBU R128 (-16 LUFS) normalization notice and updated copy to describe streaming ingestion, Faster-Whisper Turbo transcription, and viral short clipping.
3. **Streamlined Pipeline to 4 Core Stages:** Replaced the legacy 5-stage pipeline with the modern 4-stage pipeline:
   - Stage 01: Media Ingest (`DOWNLOADING`)
   - Stage 02: Whisper Turbo (`TRANSCRIBING`)
   - Stage 03: Gemini Analysis (`ANALYZING`)
   - Stage 04: Vertical Video Render (`RENDERING`)
4. **Dedicated `PENDING` State Banner:** When a job is in `PENDING` or `QUEUED` state, `getStageIndex` returns `-1` (preventing Stage 0 from erroneously appearing active), and a prominent amber telemetry card is displayed indicating the job is pending in the queue waiting for an available pool worker.
5. **Dual-Stream Download Telemetry:** Upgraded download progress telemetry on the Media Ingest card to display the active stream type ("Audio Track" vs "Video Stream") and exact byte progress, permanently eliminating the fallback `0MB / 0MB` bug.
6. **Pending Queue Badges:** Added "Pending in Queue" warning badge handling in both `projects/page.tsx` and `dashboard/page.tsx` for `PENDING` and `QUEUED` statuses.

## File Changes
- [projects/new/page.tsx](file:///e:/Code/JuliusPython/frontend/src/app/(dashboard)/projects/new/page.tsx):
  - Removed `priority: z.number()` from `urlSchema`.
  - Removed `priority` from `defaultValues` in `useForm<UrlFormValues>`.
  - Removed the `Processing Priority` select element from the Remote URL ingestion tab.
  - Set `priority: 0` explicitly in `jobsApi.submitJobUrl`.
  - Updated helper text from EBU R128 notice to: *"Full video will be streamed, transcribed with Whisper Turbo, and clipped into viral shorts."*
  - Cleaned up unused Lucide icon imports (`ArrowRight`, `CheckCircle2`).
- [projects/[id]/page.tsx](file:///e:/Code/JuliusPython/frontend/src/app/(dashboard)/projects/[id]/page.tsx):
  - Updated pipeline stages constant to `PIPELINE_STAGES` with 4 stages: Media Ingest, Whisper Turbo, Gemini Analysis, and Vertical Video Render.
  - Updated `getStageIndex` to return `-1` for `PENDING` and `QUEUED` states, `0` for `DOWNLOADING`, `1` for `TRANSCRIBING` / `PREPARING_AUDIO`, `2` for `ANALYZING`, `3` for `RENDERING`, and `4` for `COMPLETED`.
  - Added dedicated amber alert card when `activeStatus === "PENDING" || activeStatus === "QUEUED"`.
  - Updated telemetry header text when `PENDING` or `QUEUED` to: *"Job Pending in Queue — Waiting for available worker..."*.
  - Updated `downloadProgress` parser to extract `stream_type`, `stream_percent`, `downloaded_mb`, `total_mb`, `speed_str`, and `eta_str`.
  - Rendered dual-stream telemetry ("Audio Track" vs "Video Stream") with cyan/indigo progress gradient.
  - Changed grid from 5 columns (`md:grid-cols-5`) to 4 columns (`md:grid-cols-4`).
  - Removed unused imports (`Badge`, `ClipCandidate`, `router`).
- [projects/page.tsx](file:///e:/Code/JuliusPython/frontend/src/app/(dashboard)/projects/page.tsx):
  - Added `case "PENDING": case "QUEUED": return <Badge variant="warning">Pending in Queue</Badge>;` in `getStatusBadge`.
  - Removed unused `Filter` import.
- [dashboard/page.tsx](file:///e:/Code/JuliusPython/frontend/src/app/(dashboard)/dashboard/page.tsx):
  - Added `case "PENDING": case "QUEUED": return <Badge variant="warning">Pending in Queue</Badge>;` in `getStatusBadge`.
  - Removed unused `Play`, `AlertCircle`, and `CardDescription` imports.
- [.gitignore](file:///e:/Code/JuliusPython/.gitignore) & [types.ts](file:///e:/Code/JuliusPython/frontend/src/lib/api/types.ts):
  - Fixed `/lib/` ignore pattern so that frontend TypeScript library definitions (`frontend/src/lib/api/types.ts`, `jobs.ts`, etc.) are tracked properly.
  - Updated `JobStatus` to include `"PENDING"`.
  - Updated `JobDownloadProgress` to include `stream_type`, `stream_percent`, `speed_str`, `eta_str`.

## Verification Results
- `cd frontend && pnpm build`:
  - Compiled successfully with Turbopack in 780ms.
  - Next.js TypeScript compilation finished with **0 errors**.
  - All 14 static/dynamic routes generated cleanly.
- `cd frontend && pnpm test`:
  - Ran Vitest test suite (`toast.test.ts`, `utils.test.ts`, `validations.test.ts`, `components.test.tsx`).
  - **4 test files passed, 14 tests passed (100%)**.
