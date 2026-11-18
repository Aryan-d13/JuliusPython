@echo off
setlocal EnableExtensions
title Stopping Julius Vercel Tunnel Services...

echo ====================================================================
echo             STOPPING JULIUS VERCEL TUNNEL SERVICES                  
echo ====================================================================
echo.

REM 1. Terminate ngrok Tunnel
echo [*] Stopping ngrok Tunnel (handcart-pranker-expire.ngrok-free.dev)...
taskkill /F /IM ngrok.exe >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq ngrok Tunnel" >nul 2>&1

REM 2. Terminate Backend API on port 8000
echo [*] Stopping FastAPI Backend (Port 8000)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000"') do (
    taskkill /F /PID %%a >nul 2>&1
)

REM 3. Close specific Julius service windows
echo [*] Stopping Background Worker Pool and Service Windows...
taskkill /F /FI "WINDOWTITLE eq Julius Worker" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq Julius API" >nul 2>&1

echo.
echo ====================================================================
echo          ALL VERCEL TUNNEL JULIUS SERVICES STOPPED                  
echo ====================================================================
echo.
