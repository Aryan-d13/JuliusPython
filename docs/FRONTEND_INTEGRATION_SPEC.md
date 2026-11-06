# Julius — Frontend Architecture & Backend Integration Specification

This document details the architectural discovery, backend inspection, missing capability analysis, exact API contracts, and the proposed Next.js frontend structure for the **Julius AI Video Automation Platform**.

---

## 1. Existing Backend & Repository Inspection

### 1.1 Repository Structure
```
JuliusPython/
├── src/julius/
│   ├── domain/                  # Entities (JobEntity, JobStatus, ClipCandidate, etc.)
│   ├── config/                  # pydantic-settings (Settings)
│   ├── core/                    # Logging, Security (SSRF protection, sanitization)
│   ├── application/             # Use cases (Ingest, Transcribe, Analyze, Render)
│   ├── infrastructure/          # Adapters (FFmpeg, Whisper, Redis, SQLite WAL)
│   ├── api/                     # FastAPI ASGI routes, schemas, services, middleware
│   └── workers/                 # Background JobWorker and WorkerPool
├── infrastructure/terraform/    # GCP IaC (asia-south1 / Mumbai)
├── docs/                        # Architecture, roadmap, runbooks
├── tests/                       # 200 automated pytest tests (199 passed, 1 skipped)
└── benchmarks/                  # Real measured performance benchmarks
```

### 1.2 Current Backend Routes (FastAPI OpenAPI)
The existing backend exposes the following versioned endpoints under `/api/v1`:

| Method | Endpoint | Description | Auth Requirement |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/jobs` | Submit video job via URL or multipart upload | Optional/API Key (`verify_api_key`) |
| `GET` | `/api/v1/jobs` | List & filter jobs with pagination (`limit`, `offset`, `status`) | Optional/API Key |
| `POST` | `/api/v1/jobs/upload` | Streaming video upload handler (64KB chunks) | Optional/API Key |
| `GET` | `/api/v1/jobs/{job_id}` | Retrieve job metadata, stage progress, and error details | Optional/API Key |
| `POST` | `/api/v1/jobs/{job_id}/cancel` | Request cancellation of in-flight or queued job | Optional/API Key |
| `POST` | `/api/v1/jobs/{job_id}/retry` | Reset failed job to `QUEUED` and re-enqueue | Optional/API Key |
| `GET` | `/api/v1/jobs/{job_id}/results` | Retrieve AI clip proposals, virality scores, and rendered outputs | Optional/API Key |
| `GET` | `/api/v1/jobs/{job_id}/clips/{clip_id}/video` | Stream rendered 9:16 vertical MP4 video | Optional/API Key |
| `GET` | `/api/v1/jobs/{job_id}/clips/{clip_id}/thumbnail` | Stream WebP clip thumbnail image | Optional/API Key |
| `GET` | `/api/v1/jobs/{job_id}/events` | Real-time SSE telemetry stream with `Last-Event-ID` replay | Optional/API Key |
| `GET` | `/api/v1/health` & `/queue` | System health and Redis queue telemetry | Public |
| `GET` | `/api/v1/metrics` | Prometheus metrics scrape target | Public |

---

## 2. Gap Analysis: Missing Backend Authentication Capabilities

While the backend has a robust machine-to-machine API Key system (`verify_api_key` via `X-API-Key` or `Authorization: Bearer <key>`), it currently **lacks multi-tenant user authentication**:

1. **No User Identity or Persistence:**
   - There is no `users` table or `UserEntity` in the domain or database schema.
   - There is no password hashing mechanism (e.g. `bcrypt` or `argon2`).
2. **Missing Auth Endpoints:**
   - No User Registration (`POST /api/v1/auth/signup`).
   - No User Login (`POST /api/v1/auth/signin`) or session cookie generation.
   - No User Logout (`POST /api/v1/auth/signout`) to clear sessions.
   - No Current User profile endpoint (`GET /api/v1/auth/me`).
   - No Password Reset workflow (`POST /api/v1/auth/forgot-password`, `POST /api/v1/auth/reset-password`).
   - No Email Verification workflow (`POST /api/v1/auth/verify-email`).
3. **Missing User-Level Authorization on Jobs:**
   - `JobModel` and `JobEntity` do not track a `user_id`.
   - `GET /api/v1/jobs` returns all jobs in the database globally.
   - To satisfy the security requirement: *"Ensure users can only access their own jobs and media"*, jobs must be scoped to an authenticated `user_id`.

---

## 3. Proposed Backend Authentication Architecture & Contracts

To maintain complete backward compatibility (ensuring all existing 200 backend tests continue to pass), we propose an **additive authentication subsystem**:

### 3.1 Persistence Models
```python
class UserModel(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    email: Mapped[str] = mapped_column(sa.String(255), unique=True, index=True, nullable=False)
    hashed_password: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    is_verified: Mapped[bool] = mapped_column(sa.Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), nullable=False)

# Add nullable user_id to JobModel for multi-tenant isolation:
class JobModel(Base):
    ...
    user_id: Mapped[str | None] = mapped_column(sa.String(64), index=True, nullable=True)
```

### 3.2 Security & Session Model
- **Password Hashing:** `pwdlib` / `passlib` with `bcrypt`.
- **Session Tokens:** Signed JWT tokens with 7-day expiration (`HS256`).
- **Cookie Security:** Issued via `HttpOnly`, `Secure` (in production), `SameSite=Lax` cookie `julius_session`.
- **Bearer Token Support:** Also returns token in response JSON so API/mobile clients can authenticate via `Authorization: Bearer <token>`.
- **Dual Authentication Dependency:**
  - `get_current_user`: Inspects `julius_session` cookie or `Authorization: Bearer <token>`.
  - If API key is used, or in development mode when auth is disabled, defaults to system administrator identity.

### 3.3 Auth API Endpoints (`/api/v1/auth`)

| Endpoint | Method | Request Payload | Response / Action |
| :--- | :--- | :--- | :--- |
| `/api/v1/auth/signup` | `POST` | `{ email, password, full_name }` | `201 Created`: `{ user: UserResponse, message: "Verification link sent" }` |
| `/api/v1/auth/signin` | `POST` | `{ email, password }` | `200 OK`: Sets `julius_session` cookie; returns `{ user: UserResponse, token: string }` |
| `/api/v1/auth/signout` | `POST` | None | `200 OK`: Clears `julius_session` cookie; `{ message: "Signed out" }` |
| `/api/v1/auth/me` | `GET` | Cookie or Bearer token | `200 OK`: `{ user: UserResponse }` |
| `/api/v1/auth/forgot-password` | `POST` | `{ email }` | `200 OK`: Generates signed reset token (logged in dev) |
| `/api/v1/auth/reset-password` | `POST` | `{ token, new_password }` | `200 OK`: Updates password hash, invalidates old sessions |
| `/api/v1/auth/verify-email` | `POST` | `{ token }` | `200 OK`: Marks `is_verified = true` |
| `/api/v1/auth/profile` | `PUT` | `{ full_name }` | `200 OK`: Updates profile |
| `/api/v1/auth/password` | `PUT` | `{ current_password, new_password }` | `200 OK`: Changes password |

### 3.4 Multi-Tenant Scoping on Existing Endpoints
- When a user submits a job via `POST /api/v1/jobs` or `POST /api/v1/jobs/upload`, the job record is tagged with `user_id = current_user.id`.
- `GET /api/v1/jobs` filters by `user_id == current_user.id` when called by an authenticated user.
- `GET /api/v1/jobs/{job_id}`, `/results`, `/clips/*` verifies that the requesting user owns the job.

---

## 4. Next.js SaaS Frontend Architecture

### 4.1 Technology Stack
- **Framework:** Next.js 15+ (App Router)
- **Language:** TypeScript 5+ (Strict Mode)
- **Styling:** Tailwind CSS with custom design tokens (Dark-first, deep charcoal `#0A0D14`, subtle violet `#6366F1`)
- **UI Components:** shadcn/ui primitives (Radix UI) + Lucide React icons
- **Server State:** TanStack Query v5 (`@tanstack/react-query`) with automatic background refetching and cache invalidation
- **Client State:** Zustand (for lightweight UI state: drawer toggle, active preview clip)
- **Forms & Validation:** React Hook Form + Zod schemas
- **HTTP Client:** Centralized typed Fetch / Axios API client with automatic cookie forwarding and 401 handling
- **Real-Time Telemetry:** Native `EventSource` with exponential reconnection, `Last-Event-ID` tracking, and fallback status polling

### 4.2 Proposed Directory Structure
```
frontend/
├── package.json
├── tsconfig.json
├── tailwind.config.ts
├── postcss.config.mjs
├── next.config.ts
├── .env.example
├── README.md
└── src/
    ├── app/
    │   ├── layout.tsx                                 # Root layout with QueryClientProvider & Toaster
    │   ├── page.tsx                                   # Hero / landing redirect
    │   ├── (auth)/                                    # Authentication Route Group
    │   │   ├── layout.tsx                             # Auth Shell with branding card
    │   │   ├── signin/page.tsx                        # Login form
    │   │   ├── signup/page.tsx                        # Registration form
    │   │   ├── forgot-password/page.tsx               # Password reset request
    │   │   ├── reset-password/page.tsx                # Password reset token entry
    │   │   └── verify-email/page.tsx                  # Email confirmation handler
    │   ├── (dashboard)/                               # Authenticated SaaS Shell Group
    │   │   ├── layout.tsx                             # App shell with Sidebar, TopNav, UserNav
    │   │   ├── dashboard/page.tsx                     # Overview stats (total, active, completed, failed) & quick submit
    │   │   ├── projects/                              # All Projects listing, search, status filters, pagination
    │   │   │   ├── page.tsx
    │   │   │   ├── new/page.tsx                       # Drag-and-drop video upload & URL submission
    │   │   │   └── [id]/page.tsx                      # Live project detail, SSE stage timeline & clip results
    │   │   └── settings/page.tsx                      # Profile, password change, preferences
    │   └── api/
    │       └── proxy/[...path]/route.ts               # Secure server-side proxy for API & SSE cookie relay
    ├── components/
    │   ├── ui/                                        # shadcn/ui components (button, input, card, badge, dialog, progress, etc.)
    │   ├── layout/                                    # Sidebar, TopNav, UserMenu, Breadcrumbs
    │   ├── dashboard/                                 # MetricCards, RecentProjects, QuickAction
    │   ├── projects/                                  # ProjectsTable, StatusBadge, ProjectFilters
    │   ├── upload/                                    # DropzoneUploader, UrlSubmitForm, UploadProgress
    │   ├── processing/                                # StageTimeline, LiveProgressCircle, SseStatusIndicator
    │   └── clips/                                     # ClipCard, VideoPlayerModal, ViralityScoreBadge, DownloadButton
    ├── hooks/
    │   ├── use-auth.ts                                # Auth state, login, logout, current user
    │   ├── use-jobs.ts                                # TanStack queries for list, get, cancel, retry
    │   ├── use-job-events.ts                          # Resilient SSE hook with Last-Event-ID & fallback polling
    │   └── use-upload.ts                              # Streaming upload with progress tracking
    ├── lib/
    │   ├── api/
    │   │   ├── client.ts                              # Centralized API fetcher with error normalization
    │   │   ├── auth.ts                                # Auth API calls
    │   │   ├── jobs.ts                                # Job submission, listing, cancel, retry, results
    │   │   └── types.ts                               # TypeScript types matching FastAPI schemas
    │   ├── validations/                               # Zod schemas for auth, submit, profile forms
    │   └── utils.ts                                   # cn, formatDuration, formatBytes, formatRelativeTime
    └── stores/
        └── use-ui-store.ts                            # Sidebar state, active modal state
```

---

## 5. Implementation Roadmap & Manageable Stages

| Stage | Scope | Deliverables |
| :--- | :--- | :--- |
| **Stage 1** | **Backend Auth & Multi-Tenancy** | Add `UserModel`, password hashing (`bcrypt`), JWT token & cookie authentication, `/api/v1/auth/*` routes, `user_id` scoping on jobs, and unit tests. Verify zero regressions on existing 200 backend tests. |
| **Stage 2** | **Next.js Project Initialization** | Initialize Next.js App Router in `frontend/`, configure TypeScript strict mode, Tailwind CSS dark palette, Lucide icons, and base UI components. |
| **Stage 3** | **API Layer & Typed Client** | Implement `src/lib/api/client.ts`, typed API functions, Zod validation schemas, and TanStack Query setup. |
| **Stage 4** | **Authentication Pages** | Implement Sign In, Sign Up, Forgot Password, Reset Password, and Verify Email with form validation, error banners, and cookie session handling. |
| **Stage 5** | **Application Shell & Dashboard** | Build Sidebar, Top Navigation, User Profile menu, and the Overview Dashboard with real statistics from `GET /api/v1/jobs`. |
| **Stage 6** | **New Project & Video Ingestion** | Drag-and-drop video file uploader with chunk progress bar, YouTube/web URL submission form, and submission confirmation. |
| **Stage 7** | **Real-Time Project Monitoring** | Project detail page integrating `GET /api/v1/jobs/{job_id}/events` via SSE with stage timeline (Ingest -> Transcribe -> Analyze -> Render), connection indicator, and reconnection recovery. |
| **Stage 8** | **Clip Results & Video Playback** | Grid of generated vertical clips displaying virality score, hook, summary, duration, and in-browser MP4 player modal with download action. |
| **Stage 9** | **Projects Management** | Searchable, paginated project list with status filter pills (`QUEUED`, `PROCESSING`, `COMPLETED`, `FAILED`), job cancel, and retry actions. |
| **Stage 10** | **Settings & Profile** | User profile update, password change form, and account security preferences. |
| **Stage 11** | **Testing, Verification & Polish** | Component tests, API integration tests, responsive layout verification, and end-to-end user journey verification. |

