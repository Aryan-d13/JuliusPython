@echo off
title Julius AI Video - Vercel Tunnel Mode
echo ========================================================
echo Starting Julius Backend, Worker Pool and ngrok Tunnel
echo Linked to Vercel: https://julius-video.vercel.app
echo ========================================================

cd /d "%~dp0"

REM 0. Ensure Redis is running
tasklist /fi "imagename eq redis-server.exe" 2>NUL | find /i "redis-server.exe" >NUL
if errorlevel 1 (
    echo [0/3] Starting Redis server...
    if exist "C:\Program Files\Redis\redis-server.exe" (
        start "Redis Server" /min "C:\Program Files\Redis\redis-server.exe"
    ) else (
        start "Redis Server" /min redis-server
    )
) else (
    echo [0/3] Redis server is already running.
)

echo [1/3] Starting FastAPI Backend on 127.0.0.1:8000...
start "Julius API" /min /D "%~dp0" "%~dp0.venv\Scripts\python.exe" -m uvicorn julius.api.main:app --host 127.0.0.1 --port 8000

echo [2/3] Starting Julius Background Worker Pool...
start "Julius Worker" /min /D "%~dp0" "%~dp0.venv\Scripts\python.exe" -m julius.cli.main worker start

echo [3/3] Starting Permanent ngrok Tunnel (handcart-pranker-expire.ngrok-free.dev)...
start "ngrok Tunnel" /min /D "%~dp0" ngrok http --url=handcart-pranker-expire.ngrok-free.dev 8000

echo ========================================================
echo Julius engine is online with static permanent domain!
echo Backend Static URL: https://handcart-pranker-expire.ngrok-free.dev
echo Production Web App : https://julius-video.vercel.app
echo ========================================================

pause
