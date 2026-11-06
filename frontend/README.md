# Julius SaaS Frontend Application

A production-grade, dark-first Next.js SaaS interface for the **Julius Autonomous AI Video Automation & Viral Clip Engine**.

---

## 1. Architectural Highlights

- **Framework:** Next.js 16+ (App Router, Server Components by default, Client Components for interactivity).
- **Styling & Aesthetics:** Luxury dark palette (`#0A0D14` canvas, `#0F131D` card surfaces, subtle indigo/violet `#6366F1` accents, clean `#1E2638` borders) with Tailwind CSS v4.
- **State Management:**
  - **Server State:** TanStack Query v5 with real-time optimistic cache mutation and cache invalidation.
  - **Client State:** Zustand for lightweight UI state and toast notifications.
- **Real-Time Telemetry:**
  - Native `EventSource` subscribing to `GET /api/v1/jobs/{job_id}/events`.
  - Resilient `Last-Event-ID` stream recovery, exponential backoff reconnection, and fallback status polling.
- **Authentication & Multi-Tenancy:**
  - Secure HttpOnly, SameSite=Lax session cookies (`julius_session`).
  - Next.js route protection middleware ensuring isolated tenant workspace boundaries.
  - Full authentication lifecycle: Sign Up, Sign In, Sign Out, Forgot Password, Reset Password, and Email Verification.
- **Video Ingestion & Processing:**
  - Chunked multipart file uploader with real-time percentage progress bar and abort cancellation.
  - YouTube / Remote URL ingestion form with SSRF validation.
  - 5-stage live execution timeline (Ingest -> Audio Normalization -> Whisper Turbo -> Gemini AI -> ASS Video Render).
  - In-browser HTML5 vertical 9:16 video playback dialog and one-click MP4 download.

---

## 2. Directory Structure

```
frontend/
├── src/
│   ├── app/
│   │   ├── (auth)/                    # Authentication route group
│   │   │   ├── layout.tsx             # Centered auth shell with ambient glow
│   │   │   ├── signin/page.tsx        # Login with email & password
│   │   │   ├── signup/page.tsx        # Registration with password complexity checker
│   │   │   ├── forgot-password/page.tsx # Password recovery request
│   │   │   ├── reset-password/page.tsx  # Token-based password reset
│   │   │   └── verify-email/page.tsx  # Email confirmation screen
│   │   ├── (dashboard)/               # Authenticated SaaS shell group
│   │   │   ├── layout.tsx             # Sidebar, TopNav, Breadcrumbs, Auth Guard
│   │   │   ├── dashboard/page.tsx     # Overview metrics & recent projects
│   │   │   ├── projects/              # Projects management & live monitoring
│   │   │   │   ├── page.tsx           # Search, status filter pills & pagination
│   │   │   │   ├── new/page.tsx       # Drag-and-drop file uploader & URL form
│   │   │   │   └── [id]/page.tsx      # Real-time SSE timeline & clip results
│   │   │   └── settings/page.tsx      # Profile editing & password change
│   │   ├── globals.css                # Luxury dark design tokens & scrollbar
│   │   ├── layout.tsx                 # Root layout with QueryProvider & Toaster
│   │   └── page.tsx                   # High-converting landing & platform hero
│   ├── components/
│   │   ├── layout/                    # Sidebar, TopNav
│   │   ├── providers/                 # QueryProvider
│   │   └── ui/                        # Button, Input, Card, Badge, Dialog, Progress, Tabs, Toaster
│   ├── hooks/
│   │   ├── use-auth.ts                # Auth state and session methods
│   │   ├── use-jobs.ts                # React Query hooks for video jobs
│   │   └── use-job-events.ts          # Resilient SSE telemetry hook
│   ├── lib/
│   │   ├── api/
│   │   │   ├── client.ts              # Centralized Axios client with error normalization
│   │   │   ├── auth.ts                # Authentication API calls
│   │   │   ├── jobs.ts                # Video jobs, upload, results & stream endpoints
│   │   │   └── types.ts               # TypeScript DTOs matching FastAPI schemas
│   │   ├── validations/               # Zod validation schemas
│   │   └── utils.ts                   # Formatting helpers (duration, bytes, relative time, cn)
│   ├── stores/                        # Zustand stores (toast)
│   └── middleware.ts                  # Edge route protection & redirect handler
├── package.json
├── tsconfig.json
└── vitest.config.ts
```

---

## 3. Quick Start

### 3.1 Prerequisites
- Node.js `v20+` or `v24+`
- pnpm `v10+`
- Julius FastAPI backend running on `http://localhost:8000`

### 3.2 Installation
```bash
cd frontend
pnpm install
```

### 3.3 Development Server
```bash
pnpm dev
```
Open [http://localhost:3000](http://localhost:3000) in your browser.

### 3.4 Production Build
```bash
pnpm build
pnpm start
```

### 3.5 Unit & Component Testing
```bash
pnpm test
```
Runs 14 automated Vitest unit tests verifying utility functions, validation schemas, Zustand stores, and UI component rendering.
