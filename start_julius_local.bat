@echo off
title Julius AI Video - Full Local Stack
echo ========================================================
echo        STARTING JULIUS LOCAL FULL-STACK ENGINE
echo ========================================================

cd /d "%~dp0"

REM 1. Check Python virtual environment
if not exist "%~dp0.venv\Scripts\python.exe" goto :no_venv

REM 2. Ensure Redis is running
tasklist /fi "imagename eq redis-server.exe" 2>NUL | find /i "redis-server.exe" >NUL
if errorlevel 1 (
    echo [1/4] Starting Redis server on port 6379...
    if exist "C:\Program Files\Redis\redis-server.exe" (
        start "Redis Server" /min "C:\Program Files\Redis\redis-server.exe"
    ) else (
        start "Redis Server" /min redis-server
    )
) else (
    echo [1/4] Redis server is already running.
)

REM 3. Start FastAPI Backend
echo [2/4] Starting FastAPI Backend on http://127.0.0.1:8000...
start "Julius API" /min /D "%~dp0" "%~dp0.venv\Scripts\python.exe" -m uvicorn julius.api.main:app --host 127.0.0.1 --port 8000

REM 4. Start Julius Background Worker Pool
echo [3/4] Starting Julius Background Worker Pool...
start "Julius Worker" /min /D "%~dp0" "%~dp0.venv\Scripts\python.exe" -m julius.cli.main worker start

REM 5. Start Next.js Frontend
echo [4/4] Starting Next.js Frontend on http://localhost:3000...
start "Julius Frontend" /min /D "%~dp0frontend" cmd /c "pnpm dev"

REM 6. Wait briefly for services to initialize
ping 127.0.0.1 -n 4 >nul

REM 7. Launch browser
echo [*] Opening Julius Dashboard in default browser...
start http://localhost:3000

echo.
echo ========================================================
echo        JULIUS LOCAL FULL-STACK SERVICES ARE RUNNING!
echo ========================================================
echo   [+] Frontend Dashboard:  http://localhost:3000
echo   [+] Backend REST API:    http://127.0.0.1:8000
echo   [+] Interactive Docs:    http://127.0.0.1:8000/docs
echo   [+] Health Telemetry:    http://127.0.0.1:8000/api/v1/health
echo   [+] Redis Task Broker:   127.0.0.1:6379
echo ========================================================
echo   To stop all running services, run: stop_julius_local.bat
echo ========================================================
echo.
pause
exit /b 0

:no_venv
echo [ERROR] Virtual environment not found at %~dp0.venv
echo Please run: python -m venv .venv
pause
exit /b 1
