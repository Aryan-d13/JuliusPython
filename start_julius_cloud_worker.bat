@echo off
setlocal EnableDelayedExpansion
title Julius AI Video - Cloud Hybrid Worker (Laptop GPU)
echo ====================================================================
echo        JULIUS HYBRID CLOUD WORKER ENGINE (LAPTOP HARDWARE)          
echo ====================================================================
echo.
echo   [+] Frontend:     https://julius-video.vercel.app
echo   [+] Alternate:    https://julius-clips.vercel.app
echo   [+] API Backend:  https://julius-api-s9a1.onrender.com
echo   [+] Database:     Neon Serverless PostgreSQL (Cloud)
echo   [+] Task Broker:  Upstash Serverless Redis (Cloud)
echo   [+] Media CDN:    Cloudflare R2 Bucket 'julius-media' (Cloud)
echo   [+] Compute Engine: LOCAL LAPTOP (NVIDIA GPU / CUDA / FFmpeg)
echo ====================================================================
echo.

cd /d "%~dp0"

REM 1. Verify Virtual Environment
if not exist "%~dp0.venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found at %~dp0.venv
    echo Please make sure your .venv is configured.
    pause
    exit /b 1
)

REM 2. Load Cloud Infrastructure Variables from .env.cloud_worker
if exist "%~dp0.env.cloud_worker" (
    for /f "usebackq eol=# tokens=1,* delims==" %%A in ("%~dp0.env.cloud_worker") do (
        set "%%A=%%B"
    )
) else (
    echo [ERROR] .env.cloud_worker file not found!
    pause
    exit /b 1
)

echo [*] Connecting to Upstash Cloud Redis Queue...
echo [*] Worker is listening for incoming jobs from julius-video.vercel.app...
echo [*] Press Ctrl+C at any time to stop the worker.
echo.

"%~dp0.venv\Scripts\python.exe" -m julius.cli.main worker start

pause
