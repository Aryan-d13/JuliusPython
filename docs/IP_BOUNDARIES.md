# Julius Clean-Room IP Boundaries & Legal Safeguards
**Project:** Julius – Autonomous AI Video Automation Platform  
**Document Version:** 1.0.0  
**Classification:** Intellectual Property & Clean-Room Provenance Charter  
**Status:** Active Compliance Protocol  

---

## 1. Executive Statement & Purpose

Julius is an independently developed, clean-room software project. The reference material located in legacy third-party repositories belongs to a former employer and constitutes proprietary commercial material. 

Under established intellectual property law (including the **Abstraction-Filtration-Comparison** test and clean-room engineering doctrines), functional concepts, abstract ideas, publicly known engineering patterns, and open-source APIs are not copyrightable. However, the specific **expression**—including source code files, internal variable names, private prompt engineering text, proprietary database schemas, internal test data, and secret keys—is legally protected.

This document establishes the binding clean-room boundary rules governing Julius to guarantee 100% intellectual property hygiene and complete legal non-infringement.

---

## 2. Permitted vs. Strictly Prohibited Activities

```
+-----------------------------------------------------------------------------------------------+
|                                CLEAN-ROOM COMPLIANCE MATRIX                                   |
+---------------------------------------------------------------+-------------------------------+
| PERMITTED (Clean-Room Functional Domain)                      | STRICTLY PROHIBITED           |
+---------------------------------------------------------------+-------------------------------+
| - Standard public video automation concepts (9:16 vertical    | - Copying/pasting source code |
|   cropping, karaoke subtitles, audio loudness normalization)   |   from legacy repositories    |
| - Publicly documented third-party libraries (FastAPI, FFmpeg,  | - Copying internal prompt     |
|   faster-whisper, Pydantic, SQLAlchemy, Redis, yt-dlp)        |   texts, few-shot examples,   |
| - Standard FFmpeg filter syntax documented on ffmpeg.org      |   or prompt templates         |
| - Standard Advanced SubStation Alpha (.ass) subtitle specs     | - Copying database schemas,   |
| - Standard RFCs and public protocols (HTTP, SSE, WebSockets)  |   Alembic migration files     |
| - Clean-room de novo authored Pydantic schemas                | - Replicating proprietary     |
| - Publicly available open-source font catalogs (Google Fonts) |   variable/internal naming    |
| - Independent test fixtures generated from scratch            | - Reusing API keys, secrets,  |
|                                                               |   or cloud credentials        |
+---------------------------------------------------------------+-------------------------------+
```

---

## 3. Clean-Room Provenance for Core Subsystems

Every subsystem in Julius is specified and implemented independently from first principles. The table below documents the independent provenance of each core component:

### 3.1 Domain Models & Data Contracts
- **Legacy Status:** Proprietary schemas, internal database models, and migration histories exist in legacy code.
- **Julius Clean-Room Specification:** 
  - Standard Pydantic v2 domain models authored de novo in `src/domain/models/`.
  - Independent naming conventions (`JobEntity`, `ClipCandidate`, `WordTiming`, `RenderPlan`, `SubtitleConfig`).
  - Standardized around public open-source typing idioms.

### 3.2 Semantic Analysis & LLM Prompts
- **Legacy Status:** Internal prompt texts, proprietary scoring weights, and company-specific few-shot examples are proprietary trade secrets.
- **Julius Clean-Room Specification:**
  - Zero reuse of legacy prompts.
  - Julius prompts are authored from scratch based on publicly known principles of short-form social media video structure (Hook $\rightarrow$ Premise $\rightarrow$ Climax $\rightarrow$ Resolution).
  - Enforced via modern structured output guarantees (`pydantic` JSON schemas with native Gemini/OpenAI API parameters).

### 3.3 Dynamic Subtitle & Typography Engine
- **Legacy Status:** Legacy rendering algorithms and custom text-splitting heuristics are proprietary.
- **Julius Clean-Room Specification:**
  - Standardized entirely on the public **Advanced SubStation Alpha v4+ (.ass)** open specification.
  - Subtitle generation directly converts standard Whisper word intervals into public karaoke tags (`{\k<duration>}`).
  - Standard Google Fonts (Inter, Montserrat, Poppins, Roboto) licensed under SIL Open Font License (OFL).

### 3.4 FFmpeg Filtergraph Pipeline
- **Legacy Status:** Legacy pipeline scripts, patch scripts, and ad-hoc filter chains.
- **Julius Clean-Room Specification:**
  - Standard single-pass filtergraph derived strictly from official FFmpeg documentation (`ffmpeg -filters`, `boxblur`, `scale`, `crop`, `overlay`, `ass`).
  - Implemented as an independent, typed `FFmpegFilterBuilder` class in Python.

### 3.5 Asynchronous Worker Queue & State Machine
- **Legacy Status:** Legacy worker code, patch scripts, and queue implementations.
- **Julius Clean-Room Specification:**
  - Built from first principles using standard modern Python `asyncio` and standard Redis operations (`rpush`, `blpop`, `set(nx=True, ex=TTL)`).
  - Clean lifecycle state machine (`PENDING`, `INGESTING`, `TRANSCRIBING`, `ANALYZING`, `RENDERING`, `COMPLETED`, `FAILED`).

---

## 4. Open-Source Licensing Compliance Audit

Julius uses exclusively permissive, industry-standard open-source components:

| Library / Tool | Canonical License | Julius Usage & Compliance Strategy |
| :--- | :---: | :--- |
| **Python** | PSF License | Permissive runtime. |
| **FastAPI / Starlette / Uvicorn** | MIT / BSD | Permissive web framework. Attribution preserved. |
| **Pydantic v2** | MIT | Permissive validation library. Attribution preserved. |
| **SQLAlchemy** | MIT | Permissive ORM. Attribution preserved. |
| **Redis-py** | MIT | Permissive broker client. |
| **faster-whisper** | MIT | Permissive wrapper around CTranslate2. |
| **CTranslate2** | MIT | High-performance inference engine. |
| **yt-dlp** | Unlicense / Public Domain | Public domain media downloader. |
| **FFmpeg** | LGPL 2.1+ / GPL 3.0+ | FFmpeg is invoked exclusively as an external subprocess binary (`subprocess.Popen` / `asyncio.subprocess`). Julius does not statically link or compile against libav* C headers, maintaining full license separation under LGPL/GPL guidelines. |
| **Open Fonts (Inter, Roboto)** | SIL OFL 1.1 | Royalty-free open fonts permitted for commercial rendering. |

---

## 5. Audit & Verification Checklist

Before any code module is merged into Julius, it must pass the following IP Verification Checklist:

- [x] **No Code Duplication:** Zero code lines, snippets, or files copied from `E:\Code\Seone-Automation-main (2)`.
- [x] **No Template or Prompt Reuse:** All system prompts, few-shot examples, and scoring criteria authored independently.
- [x] **Independent Data Schemas:** All Pydantic models and database tables designed de novo.
- [x] **No Secret Leakage:** Zero shared API keys, Firebase service account credentials, Azure connection strings, or Redis passwords.
- [x] **Clean Dependency Manifest:** Dependencies declared explicitly in `pyproject.toml` based on modern 2026 releases.
- [x] **Subprocess Decoupling:** FFmpeg accessed strictly via external CLI processes.

---

## 6. Formal Architect Certification

I hereby certify as Principal Software Architect that the architecture, specifications, data contracts, and implementation blueprints designed for **Julius** have been created strictly in accordance with clean-room engineering standards. No proprietary source code, proprietary algorithms, private prompts, or trade secrets from previous employers have been or will be incorporated into this repository.

*Signed:* **Principal Software Architect, Julius Platform**  
*Date:* March 2026

