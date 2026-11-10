@echo off
setlocal EnableExtensions EnableDelayedExpansion
title Julius Full-Stack Launcher

set SCRIPT_DIR=%~dp0
if "%SCRIPT_DIR:~-1%"=="\" set SCRIPT_DIR=%SCRIPT_DIR:~0,-1%
cd /d "%SCRIPT_DIR%"

echo ====================================================================
echo                 STARTING JULIUS AI VIDEO PLATFORM                   
echo ====================================================================
echo.

REM 1. Verify Python virtual environment
if not exist "%SCRIPT_DIR%\.venv\Scripts\python.exe" (
    echo [ERROR] Python virtual environment was not found at:
    echo %SCRIPT_DIR%\.venv\Scripts\python.exe
    echo.
    echo Please ensure the .venv folder is in the project root.
    echo.
    pause
    exit /b 1
)

REM 2. Verify pnpm
where pnpm >nul 2>&1
if %ERRORLEVEL% neq 0 (
    echo [ERROR] pnpm is not installed or not in system PATH!
    echo Please install pnpm or ensure it is in your PATH.
    echo.
    pause
    exit /b 1
)

REM 3. Check / Start Redis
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
        where redis-server >nul 2>&1
        if %ERRORLEVEL% equ 0 (
            start "[Julius 1/4] Redis Server" /min redis-server
        ) else (
            net start Redis >nul 2>&1
        )
    )
    ping 127.0.0.1 -n 3 >nul
)

REM 4. Start FastAPI Backend API
echo [*] Starting FastAPI Backend on http://127.0.0.1:8000...
start "[Julius 2/4] Backend API (Port 8000)" cmd /k "cd /d %SCRIPT_DIR% && call .venv\Scripts\activate.bat && python -m uvicorn julius.api.main:app --host 127.0.0.1 --port 8000"
ping 127.0.0.1 -n 4 >nul

REM 5. Start Background Worker Pool
echo [*] Starting Background Worker Pool (Whisper + NVENC)...
start "[Julius 3/4] Worker Pool (Staged SEDA)" cmd /k "cd /d %SCRIPT_DIR% && call .venv\Scripts\activate.bat && julius worker start --download-workers 2 --transcribe-workers 1 --analyze-workers 4 --render-workers 1"
ping 127.0.0.1 -n 3 >nul

REM 6. Start Next.js Frontend
echo [*] Starting Next.js Frontend on http://localhost:3000...
if exist "%SCRIPT_DIR%\frontend\.next" (
    start "[Julius 4/4] Frontend (Port 3000)" cmd /k "cd /d %SCRIPT_DIR%\frontend && pnpm start"
) else (
    start "[Julius 4/4] Frontend (Port 3000)" cmd /k "cd /d %SCRIPT_DIR%\frontend && pnpm dev"
)
ping 127.0.0.1 -n 4 >nul

REM 7. Open Browser
echo [*] Opening Julius Dashboard in your default browser...
start http://localhost:3000

echo.
echo ====================================================================
echo                   JULIUS SERVICES ARE NOW RUNNING                    
echo ====================================================================
echo   [+] Frontend Dashboard:  http://localhost:3000
echo   [+] Backend REST API:    http://127.0.0.1:8000
echo   [+] Interactive Docs:    http://127.0.0.1:8000/docs
echo   [+] Health Telemetry:    http://127.0.0.1:8000/api/v1/health
echo   [+] Redis Task Broker:   localhost:6379
echo ====================================================================
echo   Keep the service windows open while using Julius.
echo   To stop all services in one go, double-click: stop_julius.bat
echo ====================================================================
echo.
pause
