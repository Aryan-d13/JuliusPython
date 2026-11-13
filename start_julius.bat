@echo off
title Julius AI Video Automation Engine
echo ========================================================
echo Starting Julius Local Backend, Worker Pool & ngrok Tunnel
echo ========================================================

cd /d "%~dp0"

REM 0. Ensure Redis is running
tasklist /fi "imagename eq redis-server.exe" 2>NUL | find /i "redis-server.exe" >NUL
if errorlevel 1 (
    echo [0/3] Starting Redis server...
    if exist "C:\Program Files\Redis\redis-server.exe" (
        start "Redis Server" /min "C:\Program Files\Redis\redis-server.exe"
    )
) else (
    echo [0/3] Redis server is already running.
)

echo [1/3] Starting FastAPI Backend on 127.0.0.1:8000...
start "Julius API" /min "%~dp0.venv\Scripts\python.exe" -m uvicorn julius.api.main:app --host 127.0.0.1 --port 8000

echo [2/3] Starting Julius Background Worker Pool...
start "Julius Worker" /min "%~dp0.venv\Scripts\python.exe" -m julius.cli.main worker start

echo [3/3] Starting Permanent ngrok Tunnel (handcart-pranker-expire.ngrok-free.dev)...
start "ngrok Tunnel" /min ngrok http --url=handcart-pranker-expire.ngrok-free.dev 8000

echo ========================================================
echo Julius engine is online with static permanent domain!
echo Backend Static URL: https://handcart-pranker-expire.ngrok-free.dev
echo Production Web App : https://frontend-jade-eight-97.vercel.app
echo ========================================================

pause
