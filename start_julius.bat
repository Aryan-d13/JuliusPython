@echo off
setlocal enabledelayedexpansion
title Julius Full-Stack Launcher

cd /d "%~dp0"

echo ====================================================================
echo                 STARTING JULIUS AI VIDEO PLATFORM                   
echo ====================================================================
echo.

:: 1. Verify Python virtual environment
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment (.venv) not found!
    echo Please make sure .venv exists in this directory before launching.
    pause
    exit /b 1
)

:: 2. Verify Node / pnpm
where pnpm >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [ERROR] pnpm is not installed or not in PATH!
    pause
    exit /b 1
)

:: 3. Start Redis Server
echo [*] Checking Redis Server on port 6379...
set REDIS_RUNNING=0
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":6379 " ^| findstr "LISTENING"') do (
    set REDIS_RUNNING=1
)
if "!REDIS_RUNNING!"=="1" (
    echo [+] Redis is already active on port 6379.
) else (
    echo [+] Starting Redis server...
    if exist "C:\Program Files\Redis\redis-server.exe" (
        start "[Julius 1/4] Redis Server" /min "C:\Program Files\Redis\redis-server.exe"
    ) else (
        where redis-server >nul 2>nul
        if %ERRORLEVEL% equ 0 (
            start "[Julius 1/4] Redis Server" /min redis-server
        ) else (
            net start Redis >nul 2>nul
        )
    )
    timeout /t 2 /nobreak >nul
)

:: 4. Start FastAPI Backend API
echo [*] Starting FastAPI Backend on http://127.0.0.1:8000...
start "[Julius 2/4] Backend API (Port 8000)" cmd /k "cd /d "%~dp0" && call .venv\Scripts\activate.bat && python -m uvicorn julius.api.main:app --host 127.0.0.1 --port 8000"
timeout /t 3 /nobreak >nul

:: 5. Start Background Worker Pool
echo [*] Starting Background Worker Pool (Whisper + NVENC)...
start "[Julius 3/4] Worker Pool" cmd /k "cd /d "%~dp0" && call .venv\Scripts\activate.bat && julius worker start --concurrency 2 --gpu-concurrency 1"
timeout /t 2 /nobreak >nul

:: 6. Start Next.js Frontend
echo [*] Starting Next.js Frontend on http://127.0.0.1:3000...
if exist "frontend\.next" (
    start "[Julius 4/4] Frontend (Port 3000)" cmd /k "cd /d "%~dp0\frontend" && pnpm start"
) else (
    start "[Julius 4/4] Frontend (Port 3000)" cmd /k "cd /d "%~dp0\frontend" && pnpm dev"
)
timeout /t 3 /nobreak >nul

:: 7. Open Browser
echo [*] Opening Julius Dashboard in your default browser...
start http://localhost:3000

echo.
echo ====================================================================
echo                   JULIUS SERVICES ARE NOW RUNNING                    
echo ====================================================================
echo   [+] Frontend Dashboard:  http://localhost:3000
echo   [+] Backend REST API:    http://127.0.0.1:8000
echo   [+] Interactive Docs:    http://127.0.0.1:8000/docs
echo   [+] Health Check:        http://127.0.0.1:8000/api/v1/health
echo   [+] Redis Broker:        localhost:6379
echo ====================================================================
echo   Keep the service windows open while using Julius.
echo   To stop all services in one go, double-click: stop_julius.bat
echo ====================================================================
echo.
pause
