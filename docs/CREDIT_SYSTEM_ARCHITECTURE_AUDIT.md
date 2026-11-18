# Julius Credit System Architecture & Implementation Strategy
**Technical Audit, Billing Engine Architecture, and Implementation Blueprint**

**Author:** Principal Software Architect, Senior Backend Engineer, FinTech Integration Specialist  
**Target Repository:** `JuliusPython` (Autonomous AI Video Automation Engine)  
**Document Status:** Architecture Review & Planning  
**Target Implementation Date:** Q4 2026 / Q1 2027  
**Document Version:** 1.0.0  

---

## Table of Contents
1. [Executive Summary](#1-executive-summary)
2. [Julius: Existing Architecture & Current State](#2-julius-existing-architecture--current-state)
3. [Complete Video Processing Lifecycle](#3-complete-video-processing-lifecycle)
4. [Current Architectural Gaps](#4-current-architectural-gaps)
5. [Recommended Credit System Architecture](#5-recommended-credit-system-architecture)
6. [Database Schema & Entity Relationships](#6-database-schema--entity-relationships)
7. [Credit Reservation, Deduction & Refund Lifecycle](#7-credit-reservation-deduction--refund-lifecycle)
8. [Payment Gateway Comparison](#8-payment-gateway-comparison)
9. [Final Payment Provider Recommendation](#9-final-payment-provider-recommendation)
10. [Payment Integration Architecture](#10-payment-integration-architecture)
11. [API Specification](#11-api-specification)
12. [Frontend Integration Strategy](#12-frontend-integration-strategy)
13. [Security & Threat Model](#13-security--threat-model)
14. [Edge Cases & Failure Scenarios](#14-edge-cases--failure-scenarios)
15. [Implementation Roadmap](#15-implementation-roadmap)
16. [Testing Strategy](#16-testing-strategy)
17. [Production Deployment Considerations](#17-production-deployment-considerations)
18. [Open Questions & Business Decisions](#18-open-questions--business-decisions)
19. [Final Architectural Recommendation](#19-final-architectural-recommendation)

---

## 1. Executive Summary

### 1.1 Mission & Purpose
Julius is an autonomous, AI-powered video automation platform designed to transform long-form video content (YouTube URLs or direct file uploads) into viral short-form 9:16 vertical reels with animated karaoke subtitles and hook framing. 

To transition Julius from a free internal tool into a scalable, self-sustaining SaaS business, we must implement a **prepaid credit-based billing system**. This document presents a comprehensive technical audit of the current codebase and an exhaustive architectural blueprint for introducing prepaid credit accounting, payment processing, transaction ledgers, fraud prevention, and pipeline synchronization.

### 1.2 Core Business Model Assumptions & Pricing Mechanics
* **Currency:** Digital Prepaid Credits.
* **Unit Cost:** **10 credits** per successfully rendered short-form reel.
* **Pre-requisite:** Users must purchase credits in advance via credit bundles (e.g., 100, 500, 1,500, 5,000 credits).
* **Billing Trigger:** Charges are incurred strictly for **successfully generated and delivered reels**. If a user requests 5 reels and only 3 can be generated or rendered due to transcript brevity, audio errors, or worker failures, the user is charged strictly $3 \times 10 = 30$ credits, and the remaining 20 credits are released back to their balance.
* **Zero Negative Balances:** Users cannot initiate a job unless their available balance covers the maximum potential charge for the job (`target_clip_count * 10`).

### 1.3 Key Architectural Findings
1. **Clean Clean-Architecture Foundation:** The Julius backend is organized into distinct domain entities (`JobEntity`, `UserEntity`), interfaces (`IJobRepository`, `ITaskQueue`), application use cases (`IngestAndPrepareAudioUseCase`, `TranscribeAudioUseCase`, `AnalyzeTranscriptUseCase`, `RenderClipUseCase`), and infrastructure adapters (SQLAlchemy 2.0, Redis Streams, FFmpeg, Whisper, Gemini/Groq).
2. **Strict Multi-Tenant Scoping Already Enforced:** All jobs are scoped by `user_id`, and all API endpoints verify ownership (`_check_job_access`). Authentication is handled cleanly via Google OAuth ID tokens and HMAC-SHA256 JWT sessions.
3. **Absence of Billing Infrastructure:** There are currently **no** credit models, wallets, payment tables, gateway webhooks, or credit checks in either the backend or frontend.
4. **Staged Pipeline Asynchrony:** Video processing is multi-staged and distributed across Redis Streams (`download`, `transcribe`, `analyze`, `render`) with distributed lease locks. Credit charging cannot be a monolithic synchronous call; it requires a **Two-Phase Reservation and Incremental Settlement Lifecycle**.
5. **Payment Gateway Regulatory Constraints:** Stripe direct onboarding in India is currently strictly **invite-only** due to Reserve Bank of India (RBI) Payment Aggregator regulations. For an Indian entity serving international customers, choosing a **Merchant of Record (MoR)** such as **Paddle**, **Lemon Squeezy**, or **Dodo Payments** eliminates cross-border sales tax registration (US State Nexus, EU VAT, UK VAT) and bypasses gateway onboarding blocks.

---

## 2. Julius: Existing Architecture & Current State

### 2.1 Backend Architecture
The backend is built with Python 3.12 and FastAPI, adhering to clean DDD (Domain-Driven Design) separation:

```
src/julius/
├── api/
│   ├── dependencies.py      # Dependency injection singletons (repo, queue, user, settings)
│   ├── main.py              # FastAPI application factory, CORS, exception handlers, lifespan
│   ├── middleware.py        # Request timing, logging, security headers
│   ├── routes/
│   │   ├── auth.py          # Google OAuth, JWT cookies, profile updates
│   │   ├── events.py        # Server-Sent Events (SSE) streaming for jobs
│   │   ├── health.py        # Health, readiness, and storage probes
│   │   ├── jobs.py          # Job creation, listing, status, video streaming
│   │   └── metrics.py       # Prometheus telemetry metrics
│   ├── schemas/             # Pydantic request/response schemas
│   └── services/            # Upload service and Event service
├── application/use_cases/   # Pure pipeline stage logic
│   ├── ingest_and_prepare_audio.py
│   ├── transcribe_audio.py
│   ├── analyze_transcript.py
│   └── render_clip.py
├── config/settings.py       # Pydantic-settings centralized configuration
├── core/                    # Logging and security utilities
├── domain/
│   ├── interfaces/          # Contracts: IJobRepository, IUserRepository, ITaskQueue
│   └── models/              # Pure domain entities: JobEntity, UserEntity, ClipCandidate
├── infrastructure/
│   ├── audio/               # faster-whisper engine and audio extraction
│   ├── llm/                 # Gemini, Groq, OpenRouter LLM adapters & rankers
│   ├── media/               # yt-dlp downloader, FFmpeg render engine, subtitle builder
│   ├── queue/               # RedisTaskQueue with Redis Streams and consumer groups
│   └── storage/             # SqliteJobRepository and SqliteUserRepository (SQLAlchemy 2.0)
└── workers/
    ├── worker.py            # JobWorker executing pipeline stages
    └── worker_pool.py       # Multi-process / multi-task worker orchestration
```

### 2.2 Database Layer & Persistence
* **Current Storage Engine:** Async SQLAlchemy 2.0 (`src/julius/infrastructure/storage/sqlite_repository.py`).
  * In development: SQLite via `aiosqlite` (`sqlite+aiosqlite:///julius.db`) with Write-Ahead Logging (WAL) enabled (`PRAGMA journal_mode=WAL`).
  * In production: Designed for PostgreSQL 16 on Google Cloud SQL (`asyncpg`), provisioned via Terraform in `infrastructure/terraform/modules/cloud_sql/main.tf`.
* **Current Models:**
  * `UserModel`: Fields include `id` (VARCHAR 64), `email` (VARCHAR 255), `google_sub` (VARCHAR 255), `hashed_password`, `full_name`, `avatar_url`, `is_verified`, `is_active`, `created_at`, `updated_at`.
  * `JobModel`: Fields include `id`, `user_id`, `source_url`, `local_source_path`, `video_language`, `target_clip_count`, `min_clip_duration`, `max_clip_duration`, `copy_language`, `status`, `current_stage`, `stage_progress`, `error_message`, `error_details`, `retry_count`, `max_retries`, `cancellation_requested`, `media_metadata`, `transcript_path`, `clip_candidates` (JSON), `rendered_clips` (JSON), `clips` (JSON), `created_at`, `updated_at`, `completed_at`.

### 2.3 Queue & Distributed Orchestration
* **Broker:** Redis Streams (`julius:stream:jobs`, `julius:stream:download`, `julius:stream:transcribe`, `julius:stream:analyze`, `julius:stream:render`).
* **Consumer Groups:** `julius:group:workers`, `julius:group:download`, etc.
* **Distributed Leases:** Redis key-value leases (`job:{stage}:{job_id}`) locked with Lua scripts (`RELEASE_LEASE_SCRIPT`, `RENEW_LEASE_SCRIPT`) to prevent duplicate stage execution across concurrent workers.
* **Dead-Letter Queue:** Failed tasks exceeding maximum retries are forwarded to `julius:stream:dead_letter`.

### 2.4 Frontend Architecture
* **Framework:** Next.js 16 (App Router, Turbopack, React 19, TypeScript).
* **State Management:** 
  * `zustand` for authentication (`frontend/src/hooks/use-auth.ts`).
  * `@tanstack/react-query` for job queries, polling, and cache management (`frontend/src/hooks/use-jobs.ts`).
  * Native Server-Sent Events (`EventSource`) for real-time progress streaming (`frontend/src/hooks/use-job-events.ts`).
* **Design System:** Tailwind CSS, Lucide icons, Dark/Crimson cinematic design system (`frontend/src/components/layout/`).
* **Production Deployment:** Vercel (`https://julius-video.vercel.app` and `https://julius-clips.vercel.app`).

---

## 3. Complete Video Processing Lifecycle

To identify exactly where credit checks, reservations, deductions, and refunds must occur, we trace a video job from inception to final clip delivery:

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Frontend
    participant API as FastAPI (routes/jobs.py)
    participant Wallet as Credit Wallet Service
    participant DB as Database (SQLAlchemy)
    participant Queue as Redis Streams
    participant Worker as JobWorker (workers/worker.py)
    participant Storage as File / Cloud Storage

    User->>API: POST /api/v1/jobs (source_url, target_clip_count=5)
    Note over API,Wallet: HOOK 1: Pre-flight Credit Validation & Upfront Reservation
    API->>Wallet: Reserve Credits (user_id, count=5 * 10 = 50 credits)
    alt Insufficient Balance
        Wallet-->>API: InsufficientFundsError (available < 50)
        API-->>User: HTTP 402 Payment Required (Prompt Upgrade)
    else Sufficient Balance
        Wallet->>DB: Atomically reserve 50 credits in Wallet & Ledger
        Wallet-->>API: Reservation Confirmed (reservation_id)
        API->>DB: Persist JobEntity (status=PENDING, reservation_id)
        API->>Queue: Enqueue Job to julius:stream:download
        API-->>User: HTTP 201 Created (job_id)
    end

    Queue->>Worker: Dequeue Job (stage=download)
    Worker->>Worker: yt-dlp Download & Probe
    Worker->>Queue: Enqueue Job to julius:stream:transcribe

    Queue->>Worker: Dequeue Job (stage=transcribe)
    Worker->>Worker: faster-whisper transcription (word timestamps)
    Worker->>Queue: Enqueue Job to julius:stream:analyze

    Queue->>Worker: Dequeue Job (stage=analyze)
    Worker->>Worker: Gemini LLM Hook Ranking (identifies viral clips)
    Worker->>Queue: Enqueue Job to julius:stream:render

    Queue->>Worker: Dequeue Job (stage=render)
    loop For each candidate clip (e.g. 1 to 5)
        Worker->>Worker: Render 9:16 Video + Subtitles (FFmpeg)
        Worker->>Storage: Save clip-XXXX.mp4
        Note over Worker,Wallet: HOOK 2: Incremental Capture per Reel
        Worker->>Wallet: Capture Reel (job_id, clip_id, 10 credits)
        Wallet->>DB: Ledger: CAPTURE (-10 reserved), Wallet: reserved -= 10
        Worker->>User: SSE Event: CLIP_RENDERED
    end

    alt All 5 clips rendered successfully
        Worker->>DB: Update Job status=COMPLETED
        Worker->>User: SSE Event: COMPLETED
    else Partial Success (e.g. 3 rendered, 2 failed/missing)
        Note over Worker,Wallet: HOOK 3: Release Unused Reserved Credits
        Worker->>Wallet: Release Unused Reservation (job_id, 20 credits)
        Wallet->>DB: Ledger: RELEASE (+20 available, -20 reserved)
        Worker->>DB: Update Job status=COMPLETED (rendered_clips=3)
    else Full Pipeline Failure (e.g. Download or Whisper error)
        Note over Worker,Wallet: HOOK 4: Full Refund / Release
        Worker->>Wallet: Release All Reserved Credits (job_id, 50 credits)
        Wallet->>DB: Ledger: RELEASE (+50 available, -50 reserved)
        Worker->>DB: Update Job status=FAILED
    end
```

### Exact Hook Points Identified in Existing Code:
1. **Hook 1 (Reservation):** In [src/julius/api/routes/jobs.py](file:///e:/Code/JuliusPython/src/julius/api/routes/jobs.py) inside `submit_job()`, lines 160–165, immediately before `repo.create(job)`. Must execute in an atomic transaction.
2. **Hook 2 (Incremental Capture):** In [src/julius/workers/worker.py](file:///e:/Code/JuliusPython/src/julius/workers/worker.py) inside `_execute_render_stage()`, lines 671–682, immediately after `render_result = await self.render_use_case.execute(...)` succeeds. Deducts 10 credits per individual clip.
3. **Hook 3 (Partial Settlement / Release):** In [src/julius/workers/worker.py](file:///e:/Code/JuliusPython/src/julius/workers/worker.py) at the end of `_execute_render_stage()`, line 693. If `len(rendered_outputs) < job.target_clip_count`, releases the difference `(target_clip_count - len(rendered_outputs)) * 10` credits.
4. **Hook 4 (Failure / Cancellation Release):** In [src/julius/workers/worker.py](file:///e:/Code/JuliusPython/src/julius/workers/worker.py) inside `process_stage_job()` exception blocks (lines 292–318). Releases all uncaptured reserved credits for the job.

---

## 4. Current Architectural Gaps

| Architectural Area | Current State in Julius | Production Requirement for Credit System | Gap Severity |
| :--- | :--- | :--- | :--- |
| **User Wallet Entity** | `UserModel` only stores basic profile and OAuth data (`email`, `google_sub`). | Dedicated `CreditWalletModel` tracking settled balance and reserved in-flight balance. | **Critical** |
| **Transaction Ledger** | None. Zero financial record-keeping exists. | Immutable, append-only double-entry ledger (`credit_ledger`) recording every credit event with balance snapshots. | **Critical** |
| **Pipeline Cost Awareness** | `submit_job` accepts any `target_clip_count` without validation. | Pre-flight validation verifying `wallet.balance >= target_clip_count * 10`. | **Critical** |
| **Database Concurrency** | SQLite file lock in local development. No row-level locking. | PostgreSQL with row-level locks (`SELECT ... FOR UPDATE`) or atomic compare-and-swap SQL expressions. | **High** |
| **Partial Failure Accounting** | Pipeline treats failures as binary (`FAILED` status marks the whole job dead). | Fine-grained per-reel accounting: only charge for rendered clips; auto-refund unused reservations. | **High** |
| **Payment Gateway Integration** | No payment SDK, webhook routes, or checkout session logic. | Production MoR / Payment Gateway integration with signature verification and replay defense. | **Critical** |
| **Frontend Visibility** | UI has no balance indicator, cost estimate, or credit store. | Top-nav balance pill, checkout modal, pre-submission cost estimator, and insufficient credit blocking dialogs. | **High** |

---

## 5. Recommended Credit System Architecture

### 5.1 Architectural Principles

#### Principle 1: Separation of Cached Balance and Immutable Ledger
* The **Credit Wallet** maintains current materialized balances (`balance`, `reserved_balance`) for fast $O(1)$ reads and atomic lock checks during job submissions.
* The **Credit Ledger** is an **append-only, immutable transaction log**. Rows are never updated or deleted. Every credit movement (purchase, reservation, capture, release, refund, adjustment) produces an explicit ledger transaction containing the delta, the reason, the associated job/clip/payment ID, and the running balance snapshot.
* **Audit Reconciliation:** The materialized wallet balance must always equal the mathematical sum of settled ledger entries:
$$\text{Wallet Balance} = \sum_{\text{settled}} \Delta_{\text{amount}} - \text{Reserved Balance}$$

#### Principle 2: Two-Phase Reservation and Settlement (Authorize & Capture)
Charging users upfront before processing is dangerous because video pipelines have high failure and variance rates (invalid YouTube video, non-speech audio, LLM output truncated, FFmpeg GPU out-of-memory). Conversely, charging users strictly *after* processing risks unpaid usage (users spending the same credits in concurrent tabs).

Therefore, we mandate a **Two-Phase Reservation Pattern**:
1. **Phase 1: Reservation (Hold):** At job submission, `target_clip_count * 10` credits are transferred from `balance` to `reserved_balance`. Available credits decrease immediately, preventing double-spending.
2. **Phase 2: Incremental Settlement (Capture & Release):** As each reel renders successfully, 10 credits are captured (deducted from `reserved_balance`). Once the job concludes, any remaining reserved credits are immediately released back to `balance`.

#### Principle 3: Idempotency by Design
Distributed systems experience duplicate message delivery, worker retries, and network timeouts. Julius must enforce exactly-once credit operations using unique idempotency keys in the database:
* Reservation key: `reserve:job:{job_id}`
* Capture key: `capture:job:{job_id}:clip:{clip_id}`
* Release key: `release:job:{job_id}`
* Purchase key: `purchase:payment:{payment_id}`

If an operation with the same idempotency key is re-attempted, the database enforces a unique constraint violation, guaranteeing that a user can **never be charged twice for the same clip**.

---

## 6. Database Schema & Entity Relationships

### 6.1 Entity Relationship Diagram

```mermaid
erDiagram
    USERS ||--|| CREDIT_WALLETS : "owns"
    CREDIT_WALLETS ||--o{ CREDIT_LEDGER : "records transactions for"
    CREDIT_WALLETS ||--o{ PAYMENT_TRANSACTIONS : "receives top-ups via"
    CREDIT_PACKAGES ||--o{ PAYMENT_TRANSACTIONS : "purchased via"
    JOBS ||--o{ CREDIT_LEDGER : "triggers"
    USERS ||--o{ JOBS : "submits"

    USERS {
        string id PK
        string email
        string full_name
        datetime created_at
    }

    CREDIT_WALLETS {
        string id PK
        string user_id FK, UK
        int balance "Available credits"
        int reserved_balance "Locked in-flight credits"
        int lifetime_purchased
        int lifetime_consumed
        int version "Optimistic lock counter"
        datetime updated_at
    }

    CREDIT_LEDGER {
        string id PK
        string wallet_id FK
        string user_id FK
        string transaction_type "PURCHASE|RESERVE|CAPTURE|RELEASE|REFUND|ADJUST"
        int amount "Signed credit delta"
        int balance_after "Snapshot"
        int reserved_balance_after "Snapshot"
        string job_id FK "Nullable"
        string clip_id "Nullable"
        string payment_id FK "Nullable"
        string idempotency_key UK
        string description
        json metadata_json
        datetime created_at
    }

    CREDIT_PACKAGES {
        string id PK
        string slug UK "starter|creator|pro|studio"
        string name
        int credits
        int bonus_credits
        int price_cents "Price in lowest currency unit"
        string currency "USD|INR"
        string provider_price_id
        boolean is_active
        datetime created_at
    }

    PAYMENT_TRANSACTIONS {
        string id PK
        string user_id FK
        string wallet_id FK
        string package_id FK
        string provider "paddle|lemon_squeezy|razorpay|stripe"
        string provider_payment_id UK
        string provider_session_id
        int amount_cents
        string currency
        int credits_awarded
        string status "INITIATED|SUCCEEDED|FAILED|REFUNDED|DISPUTED"
        string idempotency_key UK
        json raw_webhook_payload
        datetime created_at
        datetime updated_at
    }

    JOBS {
        string id PK
        string user_id FK
        int target_clip_count
        string status
        json rendered_clips
    }
```

### 6.2 SQLAlchemy 2.0 Persistence Definitions

```python
"""Credit and Billing SQLAlchemy Declarative Models."""

import enum
from datetime import UTC, datetime
from typing import Any
import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship
from julius.infrastructure.storage.sqlite_repository import Base

class TransactionType(str, enum.Enum):
    PURCHASE = "PURCHASE"          # Credits added via payment
    RESERVATION = "RESERVATION"    # Credits placed on hold for active job
    CAPTURE = "CAPTURE"            # Reserved credits permanently consumed per reel
    RELEASE = "RELEASE"            # Unused reserved credits restored to balance
    REFUND = "REFUND"              # Credits returned due to customer support or dispute
    PROMOTION = "PROMOTION"        # Free signup/promotional credits
    ADJUSTMENT = "ADJUSTMENT"      # Manual administrative balance correction

class PaymentStatus(str, enum.Enum):
    INITIATED = "INITIATED"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"
    DISPUTED = "DISPUTED"

class CreditWalletModel(Base):
    """Materialized credit balance account for a user."""
    __tablename__ = "credit_wallets"
    __table_args__ = (
        sa.CheckConstraint("balance >= 0", name="chk_wallet_balance_positive"),
        sa.CheckConstraint("reserved_balance >= 0", name="chk_wallet_reserved_positive"),
    )

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(
        sa.String(64), sa.ForeignKey("users.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    balance: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    reserved_balance: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    lifetime_purchased: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    lifetime_consumed: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    version: Mapped[int] = mapped_column(sa.Integer, default=1, nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC), nullable=False)

class CreditLedgerModel(Base):
    """Append-only audit ledger recording every credit event."""
    __tablename__ = "credit_ledger"
    __table_args__ = (
        sa.Index("ix_credit_ledger_wallet_created", "wallet_id", "created_at"),
        sa.Index("ix_credit_ledger_user_created", "user_id", "created_at"),
        sa.Index("ix_credit_ledger_job_id", "job_id"),
    )

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    wallet_id: Mapped[str] = mapped_column(sa.String(64), sa.ForeignKey("credit_wallets.id"), nullable=False)
    user_id: Mapped[str] = mapped_column(sa.String(64), sa.ForeignKey("users.id"), nullable=False)
    transaction_type: Mapped[str] = mapped_column(sa.String(32), nullable=False, index=True)
    amount: Mapped[int] = mapped_column(sa.Integer, nullable=False)  # Delta: negative for deduct, positive for add
    balance_after: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    reserved_balance_after: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    job_id: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    clip_id: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    payment_id: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(sa.String(128), unique=True, index=True, nullable=False)
    description: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    metadata_json: Mapped[dict[str, Any] | None] = mapped_column(sa.JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False, index=True)

class CreditPackageModel(Base):
    """Configured credit bundles available for purchase."""
    __tablename__ = "credit_packages"

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    slug: Mapped[str] = mapped_column(sa.String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    credits: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    bonus_credits: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    price_cents: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(8), default="USD", nullable=False)
    provider_price_id: Mapped[str | None] = mapped_column(sa.String(128), nullable=True)
    is_active: Mapped[bool] = mapped_column(sa.Boolean, default=True, nullable=False)
    sort_order: Mapped[int] = mapped_column(sa.Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)

class PaymentTransactionModel(Base):
    """Durable record of external payment provider transactions."""
    __tablename__ = "payment_transactions"
    __table_args__ = (
        sa.Index("ix_payments_user_created", "user_id", "created_at"),
    )

    id: Mapped[str] = mapped_column(sa.String(64), primary_key=True)
    user_id: Mapped[str] = mapped_column(sa.String(64), sa.ForeignKey("users.id"), nullable=False)
    wallet_id: Mapped[str] = mapped_column(sa.String(64), sa.ForeignKey("credit_wallets.id"), nullable=False)
    package_id: Mapped[str] = mapped_column(sa.String(64), sa.ForeignKey("credit_packages.id"), nullable=False)
    provider: Mapped[str] = mapped_column(sa.String(32), nullable=False)  # paddle, lemon_squeezy, razorpay, stripe
    provider_payment_id: Mapped[str | None] = mapped_column(sa.String(128), unique=True, index=True, nullable=True)
    provider_session_id: Mapped[str | None] = mapped_column(sa.String(128), index=True, nullable=True)
    amount_cents: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    currency: Mapped[str] = mapped_column(sa.String(8), default="USD", nullable=False)
    credits_awarded: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    status: Mapped[str] = mapped_column(sa.String(32), default=PaymentStatus.INITIATED.value, nullable=False, index=True)
    idempotency_key: Mapped[str] = mapped_column(sa.String(128), unique=True, index=True, nullable=False)
    raw_webhook_payload: Mapped[dict[str, Any] | None] = mapped_column(sa.JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=lambda: datetime.now(UTC), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(sa.DateTime(timezone=True), default=lambda: datetime.now(UTC), onupdate=lambda: datetime.now(UTC), nullable=False)
```

---

## 7. Credit Reservation, Deduction & Refund Lifecycle

### 7.1 Detailed State Machine & Atomic Operations

```
   [ User Submits Job: target_clip_count = N ]
                       │
                       ▼
       ┌───────────────────────────────┐
       │ Check: balance >= N * 10 ?    │
       └───────────────┬───────────────┘
          No           │           Yes
     ┌─────────────────┴─────────────────┐
     ▼                                   ▼
[ HTTP 402 Reject ]           [ Atomic Reservation ]
(Payment Required)            balance -= (N * 10)
                              reserved += (N * 10)
                              Ledger: RESERVATION
                                         │
                                         ▼
                             [ Enqueue to Pipeline ]
                                         │
                 ┌───────────────────────┴───────────────────────┐
                 │                                               │
                 ▼ (Per Clip Rendered)                           ▼ (Pipeline Error/Empty)
      [ Render Result: SUCCESS ]                     [ Stage Failure / 0 Clips ]
      reserved -= 10                                 balance += remaining_reserved
      lifetime_consumed += 10                        reserved = 0
      Ledger: CAPTURE                                Ledger: RELEASE
                 │                                               │
                 ▼                                               ▼
      [ Check Remaining Target ]                         [ Update Job: FAILED ]
      rendered < N ?
          │           │
          │ Yes       │ All Done
          ▼           ▼
      (Loop next)   [ Job Concluded ]
                    remaining = (N - rendered) * 10
                    if remaining > 0:
                        balance += remaining
                        reserved -= remaining
                        Ledger: RELEASE
                    Update Job: COMPLETED
```

### 7.2 Atomic SQL Operations (Concurrency-Safe)

To prevent race conditions when a user opens 5 browser tabs and clicks "Create Job" simultaneously:
In **PostgreSQL**, we use row-level locking:
```sql
-- Step 1: Lock the wallet row exclusively for the duration of this transaction
SELECT id, balance, reserved_balance, version 
FROM credit_wallets 
WHERE user_id = :user_id 
FOR UPDATE;

-- Step 2: Validate balance and update
UPDATE credit_wallets 
SET balance = balance - :required_credits,
    reserved_balance = reserved_balance + :required_credits,
    version = version + 1,
    updated_at = NOW()
WHERE id = :wallet_id AND balance >= :required_credits;

-- Step 3: Insert audit ledger entry
INSERT INTO credit_ledger (
    id, wallet_id, user_id, transaction_type, amount, 
    balance_after, reserved_balance_after, job_id, idempotency_key, description, created_at
) VALUES (
    :txn_id, :wallet_id, :user_id, 'RESERVATION', -:required_credits,
    :new_balance, :new_reserved, :job_id, :idempotency_key, :desc, NOW()
);
```
If two requests execute concurrently, the second transaction blocks on `FOR UPDATE` until the first commits. When it acquires the lock, it reads the updated balance. If `balance < required_credits`, the condition fails immediately, preventing overdrafts.

---

## 8. Payment Gateway Comparison

Evaluating payment solutions for an Indian entity operating an AI SaaS platform catering to both domestic and international creators:

| Evaluation Dimension | Stripe | Razorpay | Paddle (MoR) | Lemon Squeezy (MoR) | Dodo Payments (MoR) | PayPal |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Merchant of Record (MoR)** | **No** (Direct PG) | **No** (Direct PG) | **Yes** | **Yes** | **Yes** | **No** (Direct PG) |
| **Indian Business Onboarding (2025/2026)** | **Blocked / Invite-Only** (RBI PA restrictions) | **Active & Fast** (Video KYC, PAN, GST) | **Active** (Pvt Ltd, LLP, Sole Prop) | **Active** (Payouts via Wise/Payoneer/Bank) | **Active** (Built for India/Global AI SaaS) | **Active** (High friction KYC) |
| **Global Sales Tax / VAT Handling** | Merchant must file in 50 US states & EU | Merchant must handle all global taxes | **Handled 100% by Paddle** | **Handled 100% by Lemon Squeezy** | **Handled 100% by Dodo** | Merchant must handle |
| **International Card Acceptance** | High (if invited) | Moderate (~70-85% success on US/EU cards) | **Very High (~95%+)** | **Very High (~95%+)** | **High (~92%+)** | Moderate (Requires PayPal login often) |
| **Domestic Indian UPI / RuPay** | No (Invite-only) | **Native, Instant, Ubiquitous** | Poor for domestic INR | Poor for domestic INR | **Native UPI + International Cards** | Unsupported for domestic P2M |
| **Base Transaction Fees** | 2% domestic (if active), 3%–4.3% international | ~2% domestic, ~3% + ₹3 intl cards | 5% + $0.50 | 5% + $0.50 + 1.5% intl | 5% + $0.40 | 4.4% + fixed fee + 3.5% FX spread |
| **FEMA / eFIRC Compliance** | Manual eFIRC tracking | Automated eFIRC via partner banks | Single B2B export payout to India | Single B2B export payout to India | Single B2B export payout to India | Difficult FIRC retrieval |
| **Selling Prepaid Credits** | Allowed | Allowed (under software services `P0802`) | Allowed (standard digital goods) | Allowed (standard digital goods) | Allowed (built for AI token/credits) | High dispute risk |

### Critical Deep-Dive Findings:
1. **The Stripe India Block:** As confirmed via official documentation in May 2024–2026, Stripe India operates strictly on an **invite-only** basis. Self-serve signups are disabled while Stripe aligns with RBI Payment Aggregator Cross-Border (PA-CB) guidelines. Relying on Stripe as the primary immediate gateway is an active launch blocker for a new Indian startup unless a US entity is formed via Stripe Atlas.
2. **The MoR Advantage for Global SaaS:** Selling directly via Razorpay or Stripe to international users creates legal liability for local sales tax:
   - In the US: Economic Nexus laws require registering and remitting state sales tax across over 30 states once thresholds ($100k or 200 transactions) are reached.
   - In the EU: Requires EU VAT MOSS / OSS registration and compliance.
   - A **Merchant of Record (Paddle or Lemon Squeezy)** acts as the legal reseller. Julius issues a single B2B export invoice to Paddle/Lemon Squeezy, and Paddle takes on 100% of global tax calculation, collection, and filing liability.

---

## 9. Final Payment Provider Recommendation

### Recommended Strategic Architecture: **The Hybrid Dual-Rail Approach**

```
                            [ User Selects Credit Package ]
                                           │
                        Is Billing Address in India (INR)?
                                    /             \
                             Yes   /               \  No (International)
                                  ▼                 ▼
                       [ Rail 1: Razorpay ]     [ Rail 2: Paddle (MoR) ]
                       - UPI (GooglePay/PhonePe)- International Cards (Visa/MC/Amex)
                       - Domestic RuPay / Netbank- Apple Pay / Google Pay
                       - 2% Fee, Instant INR    - Global Sales Tax & VAT Handled
                       - Full GST Compliance    - 5% + $0.50 Fee, USD Payout
```

### Why This Combination Wins:
1. **Immediate Execution Without Regulatory Delays:**
   - **Razorpay** is approved and actively onboarding Indian businesses. It provides conversion rates (>90%) for Indian creators through instant UPI QR and Intent.
   - **Paddle (or Lemon Squeezy)** provides global checkout with Apple Pay, Google Pay, and US/EU cards without requiring a US Delaware entity or waiting for a Stripe India invite.
2. **Simplified Tax Compliance:**
   - Indian sales via Razorpay are subject to domestic 18% GST (handled with standard GST invoicing).
   - International sales via Paddle are treated as a single B2B export of software services to Paddle (UK/US), which is zero-rated under Indian GST with a Letter of Undertaking (LUT). Julius never has to file taxes in 50 US states or Europe.
3. **Phase 1 Fast-Path:** If launching with a single provider first to minimize complexity: **Launch with Paddle or Dodo Payments**. Dodo Payments or Paddle allows global launch within days, accepting international cards seamlessly while paying out to an Indian bank account via SWIFT/Wire.

---

## 10. Payment Integration Architecture

### 10.1 Complete Payment Flow Sequence Diagram

```mermaid
sequenceDiagram
    autonumber
    actor User as User / Browser
    participant FE as Next.js Frontend
    participant API as FastAPI Backend
    participant DB as Database (SQLAlchemy)
    participant PG as Payment Gateway (Paddle / Razorpay)

    User->>FE: Clicks "Buy 500 Credits ($19.00)"
    FE->>API: POST /api/v1/credits/checkout (package_slug="creator", provider="paddle")
    API->>DB: Fetch CreditPackageModel (slug="creator", price=1900)
    API->>PG: Create Checkout Session / Order
    PG-->>API: checkout_session_id, hosted_checkout_url
    API->>DB: Insert PaymentTransactionModel (status="INITIATED", session_id)
    API-->>FE: Return checkout URL / session token

    FE->>PG: Redirect or Open Hosted Checkout Modal
    User->>PG: Enters Card / UPI & Completes Payment
    PG->>User: Display Provider Success Screen
    
    Note over PG,API: CRITICAL: Asynchronous Trusted Webhook Execution
    PG->>API: POST /api/v1/payments/webhook/{provider} (Signature Header, Event Payload)
    API->>API: Verify Cryptographic Webhook Signature (HMAC-SHA256 with raw body)
    alt Invalid Signature
        API-->>PG: HTTP 400 / 401 Unauthorized (Drop Request)
    else Valid Signature
        API->>DB: Check if provider_payment_id already processed (Idempotency)
        alt Already Processed
            API-->>PG: HTTP 200 OK (Acknowledge Duplicate)
        else Fresh Payment Event
            API->>DB: Begin Atomic DB Transaction:
            API->>DB: 1. Update PaymentTransactionModel status="SUCCEEDED"
            API->>DB: 2. Lock CreditWalletModel (FOR UPDATE)
            API->>DB: 3. CreditWallet.balance += 500
            API->>DB: 4. Insert CreditLedgerModel (type="PURCHASE", +500, idempotency_key)
            API->>DB: Commit Transaction
            API-->>PG: HTTP 200 OK (Acknowledged)
        end
    end

    User->>FE: Returns to Julius (/dashboard?checkout=success)
    FE->>API: GET /api/v1/credits/balance
    API-->>FE: Return updated balance (e.g. 520 credits)
    FE->>User: Show celebration toast & updated balance badge
```

### 10.2 Strict Security Rule: Never Trust Client Redirects
* The frontend success redirect (`/checkout/success?session_id=...`) is an unauthenticated client navigation. **It must NEVER credit the wallet.**
* The user's wallet is credited **exclusively** inside the server-side webhook handler after:
  1. Validating the cryptographic signature of the webhook payload using the provider's shared secret.
  2. Verifying that the event type is strictly a final success event (e.g., `transaction.completed` for Paddle, `payment.captured` for Razorpay, `checkout.session.completed` for Stripe).
  3. Verifying that the payment status is settled.

---

## 11. API Specification

All credit endpoints require authentication via the standard Julius session JWT (`Authorization: Bearer <token>` or `julius_session` cookie).

### 11.1 Endpoints Overview

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/credits/balance` | Returns the user's current settled, reserved, and available balance. | Yes |
| `GET` | `/api/v1/credits/packages` | Lists active credit bundles, prices, bonuses, and package slugs. | Public / Yes |
| `GET` | `/api/v1/credits/estimate` | Estimates credit cost for a potential job before submission. | Yes |
| `GET` | `/api/v1/credits/transactions` | Paginated ledger audit history for the authenticated user. | Yes |
| `POST` | `/api/v1/credits/checkout` | Initiates a payment session for a selected package. | Yes |
| `POST` | `/api/v1/payments/webhook/{provider}` | Ingests and processes asynchronous payment gateway webhooks. | Signature Only |

### 11.2 Detailed Request & Response Schemas

#### 1. `GET /api/v1/credits/balance`
**Response (HTTP 200 OK):**
```json
{
  "user_id": "b725c6b4eb9e4b1a8de8e679a6a980df",
  "balance": 150,
  "reserved_balance": 30,
  "available_balance": 120,
  "lifetime_purchased": 500,
  "lifetime_consumed": 380,
  "updated_at": "2026-11-16T08:30:00Z"
}
```

#### 2. `GET /api/v1/credits/packages`
**Response (HTTP 200 OK):**
```json
{
  "packages": [
    {
      "id": "pkg_starter_100",
      "slug": "starter",
      "name": "Starter Pack",
      "credits": 100,
      "bonus_credits": 0,
      "total_credits": 100,
      "price_cents": 900,
      "currency": "USD",
      "formatted_price": "$9.00",
      "cost_per_reel": "$0.90",
      "badge": null
    },
    {
      "id": "pkg_creator_500",
      "slug": "creator",
      "name": "Creator Pack",
      "credits": 500,
      "bonus_credits": 50,
      "total_credits": 550,
      "price_cents": 2900,
      "currency": "USD",
      "formatted_price": "$29.00",
      "cost_per_reel": "$0.52",
      "badge": "MOST POPULAR"
    },
    {
      "id": "pkg_pro_1500",
      "slug": "pro",
      "name": "Pro Studio",
      "credits": 1500,
      "bonus_credits": 300,
      "total_credits": 1800,
      "price_cents": 7900,
      "currency": "USD",
      "formatted_price": "$79.00",
      "cost_per_reel": "$0.43",
      "badge": "BEST VALUE"
    }
  ]
}
```

#### 3. `POST /api/v1/credits/checkout`
**Request Payload:**
```json
{
  "package_slug": "creator",
  "provider": "paddle",
  "success_url": "https://julius-video.vercel.app/active-jobs?payment=success",
  "cancel_url": "https://julius-video.vercel.app/create-job?payment=cancelled"
}
```
**Response (HTTP 200 OK):**
```json
{
  "transaction_id": "txn_89ab31f4",
  "provider": "paddle",
  "checkout_url": "https://buy.paddle.com/checkout/c891a27e...",
  "session_token": "chk_sess_9281928"
}
```

#### 4. `POST /api/v1/payments/webhook/{provider}`
* Must accept the raw binary request body for cryptographic signature verification:
  * Paddle: `Paddle-Signature` header (timestamped HMAC-SHA256).
  * Razorpay: `X-Razorpay-Signature` header.
  * Stripe: `Stripe-Signature` header.
* Must return HTTP 200 within 2 seconds.
* Must use a background task or immediate transaction to update wallet balances.

---

## 12. Frontend Integration Strategy

### 12.1 Visual Touchpoints & UX Enhancements

#### 1. Header & Navigation Credit Badge
* Add a persistent credit balance indicator in the dashboard top navigation bar (next to the server status indicator and user profile) and in the sidebar:
  * Visual: Pill badge with a coin/sparkle icon, displaying `XX Credits`.
  * Color States:
    * Crimson/Gold (`bg-red-500/10 border-red-500/30 text-red-400`): Normal positive balance.
    * Amber/Warning (`bg-amber-500/10 border-amber-500/30 text-amber-400`): Low balance (< 30 credits).
    * Gray/Disabled (`text-slate-500`): 0 credits.
  * Click Action: Opens the **Credit Store Modal**.

#### 2. Create Job Form Cost Preview
* Inside [frontend/src/components/create-job/create-job-form.tsx](file:///e:/Code/JuliusPython/frontend/src/components/create-job/create-job-form.tsx):
  * Next to the "Target Clip Count" slider/selector, render a dynamic real-time cost estimate:
    $$\text{Cost} = \text{clipCount} \times 10 \text{ credits}$$
  * Display:
    * `"This job will reserve 50 credits (5 reels × 10 credits)."`
    * Current Available Balance: `120 credits` (Sufficient).
  * If `available_balance < clipCount * 10`:
    * Disable the "Create Clipping Job" button.
    * Display an inline alert: `"Insufficient Credits: You need 50 credits but have only 20 available."`
    * Action button: `"Add Credits to Continue"` (opens purchase modal).

#### 3. Credit Store / Packages Modal
* Responsive, clean dark-mode modal presenting the 3–4 pricing tiers.
* Features:
  * Package highlight with "Most Popular" or "Best Value" badges.
  * Breakdown of base credits + bonus credits.
  * One-click checkout integration (opens Paddle hosted overlay or Razorpay checkout).
  * Real-time polling or SSE listener that automatically detects wallet replenishment and closes the modal with a success animation.

#### 4. Transaction History Page / Tab
* Add a "Billing & Credits" tab inside Settings (`/settings`) or a dedicated route (`/billing`):
  * Data Table displaying: Date, Event Type (`Purchase`, `Reel Rendered`, `Refund`), Amount (`+500`, `-10`, `+20`), Associated Job/Reel Link, and Resulting Balance.
  * Invoice download links for real money purchases.

---

## 13. Security & Threat Model

| Threat / Attack Vector | STRIDE Category | Potential Impact | Severity | Architecture Mitigation |
| :--- | :--- | :--- | :--- | :--- |
| **Forged Webhook Injection** | Spoofing | Attacker sends fake `payment_success` webhooks to credit arbitrary balances. | **Critical** | Verify cryptographic HMAC signature using the gateway's shared secret against the raw, unparsed request bytes. Drop unsigned requests immediately. |
| **Client-Side Balance Manipulation** | Tampering | User modifies JavaScript state or localStorage to fake credit count. | **High** | Zero trust in frontend state. The backend worker and API independently query the database wallet balance before creating or processing jobs. |
| **Replay Attacks** | Repudiation / Tampering | Attacker intercepts and replays a legitimate payment webhook multiple times to gain duplicate credits. | **Critical** | Database unique constraint on `payment_transactions.provider_payment_id` and `credit_ledger.idempotency_key`. Subsequent replays are rejected as no-ops with HTTP 200. |
| **Concurrent Spend Race Condition** | Tampering | User submits 5 jobs simultaneously across multiple tabs to spend 10 credits 5 times with only 10 credits in balance. | **Critical** | Row-level locking in PostgreSQL (`SELECT ... FOR UPDATE`) or atomic SQL decrement with condition `WHERE balance >= :cost`. The DB check constraint `CHECK (balance >= 0)` guarantees no overdraft. |
| **Cross-User Wallet Manipulation** | Elevation of Privilege | Attacker passes another user's `wallet_id` or `user_id` to drain their credits. | **Critical** | Wallet operations strictly resolve `user_id` from the authenticated JWT session claim (`current_user.id`). Client-provided user IDs in payloads are rejected. |
| **Duplicate Clip Capture** | Tampering | Redis stream redelivers a render completion event, charging the user twice for clip `clip-1234`. | **High** | Ledger idempotency key strictly formatted as `capture:job:{job_id}:clip:{clip_id}`. Duplicate captures throw a unique constraint violation and are safely skipped. |
| **Refund / Chargeback Exploits** | Fraud | User buys credits, generates reels, downloads them, and files a chargeback with their bank. | **High** | Webhook listener for `dispute.created` or `payment.refunded`. Automatically deducts refunded credits, locks the wallet if balance goes negative, and flags account for review. |

---

## 14. Edge Cases & Failure Scenarios

### 14.1 Analysis of 12 Critical Edge Cases

#### Case 1: Partial Clip Generation
* **Scenario:** User requests 5 clips (reserves 50 credits). LLM analysis or source video duration only allows 3 quality clips to be identified and rendered.
* **Resolution:** 3 clips render $\rightarrow$ 30 credits captured incrementally. At job completion, the pipeline calculates `remaining_reserved = 50 - 30 = 20`. A `RELEASE` ledger transaction restores 20 credits back to `balance`. The user is charged strictly 30 credits.

#### Case 2: Pipeline Fails Early (Download or Whisper Error)
* **Scenario:** The YouTube link is private/deleted, or audio transcription fails.
* **Resolution:** Zero clips rendered. Exception handler catches the failure, calls `release_all_reserved(job_id)`, records `RELEASE (+50)` in the ledger, and transitions job to `FAILED`. Zero net credits deducted.

#### Case 3: Worker Process Dies Mid-Render
* **Scenario:** Worker server crashes or machine restarts while rendering clip 4 of 5.
* **Resolution:**
  1. Distributed lease lock on `job:render:{job_id}` expires after TTL.
  2. The recovery supervisor or replacement worker re-reads the job entity.
  3. `job.rendered_clips` already contains clips 1, 2, and 3 (which were incrementally captured in the DB).
  4. The worker resumes rendering clip 4 and 5 without re-capturing clips 1, 2, and 3 because the idempotency key `capture:job:{id}:clip:{clip_id}` prevents duplicate charges.

#### Case 4: Webhook Arrives Before User Returns to Browser
* **Scenario:** User finishes payment; the gateway webhook hits the backend 300ms later; user's browser is still redirecting.
* **Resolution:** Normal and expected. Webhook immediately settles the transaction, credits the wallet, and commits to DB. When the user's browser lands on `/dashboard`, `GET /credits/balance` reads the newly updated balance immediately.

#### Case 5: Webhook Arrives AFTER User Returns
* **Scenario:** Network delay causes the webhook to take 3 seconds; user arrives at dashboard before webhook processes.
* **Resolution:** The frontend displays a short loading spinner with a message: `"Confirming your payment..."`. A lightweight polling hook or SSE event checks `/credits/balance` for 5 seconds until the balance updates.

#### Case 6: User Cancels Job While in Progress
* **Scenario:** User clicks "Cancel Job" while 2 of 5 clips have rendered.
* **Resolution:** Cancellation flag `cancellation_requested = True` is verified by the worker. Worker terminates FFmpeg, marks job `CANCELLED`, captures the 2 already rendered clips (20 credits), and releases the remaining 30 unrendered credits back to the user.

#### Case 7: Double Webhook Delivery (At-Least-Once Delivery)
* **Scenario:** Payment gateway sends the same `payment_succeeded` event twice due to a 504 gateway timeout on their end.
* **Resolution:** Handled idempotently. The second webhook finds `provider_payment_id` already exists with status `SUCCEEDED` in `payment_transactions`. It skips credit allocation and immediately returns `HTTP 200 OK`.

#### Case 8: Promotional Credits Expiration vs Purchased Credits
* **Scenario:** Julius awards 20 free signup credits. Should they expire?
* **Resolution:** Purchased credits (bought with fiat currency) **never expire** (complying with consumer protection guidelines). Free promotional credits can carry an expiration date (`expires_at`), and the deduction engine consumes promotional credits first (FIFO on expiring credits) before deducting purchased credits.

#### Case 9: Database Failure During Reservation
* **Scenario:** DB connection drops precisely when inserting the ledger reservation.
* **Resolution:** Handled inside an atomic database transaction. If the ledger insertion fails, the wallet update rolls back completely. The job is not enqueued, and the user receives an HTTP 500 error prompting a retry with zero lost credits.

#### Case 10: Chargeback Filed After Credits Spent
* **Scenario:** A user buys 1,500 credits, renders 150 reels, and initiates a fraudulent chargeback with their credit card issuer.
* **Resolution:** The payment gateway emits a `chargeback.created` webhook. The system inserts a negative adjustment in the ledger. If the wallet balance drops below 0, `balance` is set to negative (allowed only for administrative chargebacks) and the user's account status is set to `is_active = False` (suspended), terminating access.

#### Case 11: Currency Mismatch on Top-Up
* **Scenario:** An Indian user pays in INR (₹799) while international users pay in USD ($9.99).
* **Resolution:** The package model specifies the credit quantity independently of the localized currency. Both currencies map to the same `credits: 100` allocation in the user's wallet.

#### Case 12: Operator Manually Adjusts Credits
* **Scenario:** Customer support compensates a user with 50 credits due to video glitching.
* **Resolution:** Executed via an administrative service (`adjust_wallet_balance`), which creates a formal ledger row of type `ADJUSTMENT` with `metadata_json={"admin_user_id": "...", "reason": "Compensation for ticket #402"}`. The balance is never updated without a ledger entry.

---

## 15. Implementation Roadmap

A phased, surgical implementation plan organized to ensure zero downtime and continuous operation of existing features:

```
┌────────────────────────────────────────────────────────────────────────┐
│ Phase 1: Database & Persistence Layer                                   │
│ - Create models: CreditWallet, CreditLedger, CreditPackage, Payments   │
│ - Alembic migrations & repository interfaces                           │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Phase 2: Wallet & Accounting Domain Service                            │
│ - Atomic reserve_credits, capture_reel, release_reservation methods    │
│ - Idempotency key generators & check constraint validation            │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Phase 3: Pipeline Integration (Job Worker Lifecycle)                   │
│ - Hook 1: Upfront reservation in routes/jobs.py                        │
│ - Hook 2: Incremental capture per reel in workers/worker.py            │
│ - Hook 3 & 4: Partial success & failure unreserve handling             │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Phase 4: Payment Gateway & Webhook Infrastructure                      │
│ - Gateway adapter (Paddle / Lemon Squeezy / Razorpay)                  │
│ - Cryptographic webhook signature validator                            │
│ - Atomic top-up fulfillment service                                    │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Phase 5: REST API Endpoints                                            │
│ - GET /credits/balance, GET /credits/packages, POST /credits/checkout  │
│ - GET /credits/transactions, POST /payments/webhook                    │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Phase 6: Frontend UI & Experience                                      │
│ - Header credit balance badge & low-balance alerts                     │
│ - Create-job cost calculator & insufficient balance gating             │
│ - Credit purchase packages modal & checkout redirect                   │
│ - Billing transaction history table                                    │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Phase 7: Testing, Concurrency & Security Auditing                      │
│ - Parallel race-condition test suite (asyncio.gather 50x)              │
│ - Webhook signature forgery tests & replay tests                       │
│ - Worker crash & partial render failure simulation                     │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │
                                    ▼
┌────────────────────────────────────────────────────────────────────────┐
│ Phase 8: Production Rollout & Pilot                                    │
│ - Grant existing active accounts 50 grandfathered credits               │
│ - Enable payment checkout in production                                │
│ - Automated daily reconciliation cron job                              │
└────────────────────────────────────────────────────────────────────────┘
```

---

## 16. Testing Strategy

### 16.1 Testing Matrix

```
tests/
├── unit/
│   ├── test_credit_wallet.py          # Math invariant tests (no negative balance)
│   ├── test_credit_ledger.py          # Idempotency and audit snapshot checks
│   ├── test_package_pricing.py        # Price calculations & bonus credits
│   └── test_webhook_signatures.py     # HMAC-SHA256 signature verification tests
├── integration/
│   ├── test_api_credits.py            # REST endpoint validation & auth checks
│   ├── test_payment_webhooks.py       # Full simulated webhook -> wallet credit flow
│   └── test_pipeline_billing.py       # End-to-end pipeline reservation & capture
└── stress_concurrency/
    ├── test_wallet_race_conditions.py # 50 concurrent requests competing for 20 credits
    └── test_worker_crash_recovery.py  # Mid-flight crash and orphan reservation release
```

### 16.2 Critical Concurrency Test Example (Zero Overdraft Guarantee)
```python
@pytest.mark.asyncio
async def test_concurrent_spends_cannot_overdraft(wallet_service, test_user):
    """Verifies that 10 concurrent requests of 10 credits each on a 30-credit balance
    results in EXACTLY 3 successes and 7 rejections, with final balance = 0."""
    await wallet_service.add_credits(test_user.id, amount=30, reason="Initial top-up")

    async def attempt_reserve(i: int):
        try:
            return await wallet_service.reserve_credits(
                user_id=test_user.id,
                job_id=f"concurrent-job-{i}",
                amount=10,
            )
        except InsufficientCreditsError:
            return None

    # Run 10 reservations concurrently
    results = await asyncio.gather(*(attempt_reserve(i) for i in range(10)))
    successful = [r for r in results if r is not None]
    failed = [r for r in results if r is None]

    assert len(successful) == 3
    assert len(failed) == 7

    wallet = await wallet_service.get_wallet(test_user.id)
    assert wallet.balance == 0
    assert wallet.reserved_balance == 30
```

---

## 17. Production Deployment Considerations

### 17.1 Cloud SQL (PostgreSQL 16) Migration
* In development, Julius runs with SQLite WAL mode.
* In production on Google Cloud Platform, Julius deploys via Terraform to **Cloud SQL PostgreSQL 16**.
* PostgreSQL provides true enterprise row-level locking (`FOR UPDATE`) and table check constraints (`CHECK (balance >= 0)`), ensuring unbreakable consistency.

### 17.2 Automated Reconciliation Cron Job
A daily automated background worker job (`src/julius/workers/reconciler.py`) will audit every wallet:
```python
async def reconcile_all_wallets(session: AsyncSession):
    """Audits all wallets against their ledger entries."""
    query = sa.text("""
        SELECT w.id, w.balance, COALESCE(SUM(l.amount), 0) AS calculated_balance
        FROM credit_wallets w
        LEFT JOIN credit_ledger l ON w.id = l.wallet_id
        GROUP BY w.id, w.balance
        HAVING w.balance != COALESCE(SUM(l.amount), 0);
    """)
    discrepancies = await session.execute(query)
    for row in discrepancies:
        logger.critical(
            "WALLET_LEDGER_DISCREPANCY_DETECTED",
            wallet_id=row.id,
            stored=row.balance,
            calculated=row.calculated_balance,
        )
        # Trigger alert to Sentry / PagerDuty
```

---

## 18. Open Questions & Business Decisions

Before beginning code implementation in Phase 1, the product team must align on these commercial decisions:

1. **Free Welcome Credits:**
   * *Option A:* Grant **20 free credits** upon Google OAuth signup (allows generating 2 reels for free to experience the value).
   * *Option B:* Zero free credits (strictly pay-before-use).
   * *Recommendation:* **Option A**. Substantially increases conversion from visitor to activated creator.
2. **Reel Regeneration Policy:**
   * If a user dislikes a generated reel, do they pay again to regenerate it?
   * *Recommendation:* Yes, every render consumes GPU and LLM compute. However, provide a "1-click free retry" within 24 hours if the failure was caused by subtitle alignment or audio glitching.
3. **Credit Expiry:**
   * *Recommendation:* Purchased credits never expire. Promotional/free bonus credits expire after 30 days of inactivity.
4. **Subscription / Auto-Recharge:**
   * Should we introduce monthly recurring subscriptions (e.g. $29/mo for 600 credits) in Phase 1?
   * *Recommendation:* Defer to Phase 2. Launch with prepaid one-time bundles first. It simplifies compliance, eliminates RBI e-mandate friction in India, and lets us validate credit velocity before handling recurring subscription lifecycles.

---

## 19. Final Architectural Recommendation

The path to integrating a credit-based billing engine into Julius is clear, robust, and low-risk if executed in accordance with clean DDD boundaries:

1. **Adopt the Two-Phase Reservation Pattern:** Never charge blindly upfront or after delivery. Reserve on submission, capture incrementally per reel, and release unconsumed holds on completion.
2. **Build on an Append-Only Audit Ledger:** Treat wallet balances as a fast cache and the transaction ledger as the sacred financial truth. Every credit delta must have an immutable, idempotency-keyed ledger entry.
3. **Deploy with a Merchant of Record (Paddle or Lemon Squeezy / Dodo Payments):** For an Indian company targeting global AI creators, choosing an MoR sidesteps Stripe India's closed onboarding, eliminates global sales tax liabilities across 50 US states, and settles clean B2B software export payouts into your Indian bank account.
4. **Enforce Zero-Trust Webhook Security:** Webhook HMAC verification is the single authority for crediting wallets. Client redirects and frontend responses are treated as untrusted.

This report is now ready for formal review. Upon your approval, we can begin Phase 1 implementation without disrupting any active processing pipelines.

