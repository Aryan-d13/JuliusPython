@echo off
setlocal enabledelayedexpansion
title Stopping Julius Services...

echo ====================================================================
echo                 STOPPING ALL JULIUS SERVICES                        
echo ====================================================================
echo.

:: 1. Terminate Frontend on port 3000
echo [*] Stopping Next.js Frontend (Port 3000)...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":3000 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>nul
)

:: 2. Terminate Backend API on port 8000
echo [*] Stopping FastAPI Backend (Port 8000)...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>nul
)

:: 3. Terminate Julius Worker processes
echo [*] Stopping Background Worker Pool...
taskkill /F /FI "WINDOWTITLE eq [Julius 3/4]*" >nul 2>nul
taskkill /F /FI "WINDOWTITLE eq *julius worker*" >nul 2>nul

:: 4. Close associated command windows
echo [*] Closing service console windows...
taskkill /F /FI "WINDOWTITLE eq [Julius 1/4]*" >nul 2>nul
taskkill /F /FI "WINDOWTITLE eq [Julius 2/4]*" >nul 2>nul
taskkill /F /FI "WINDOWTITLE eq [Julius 4/4]*" >nul 2>nul

echo.
echo ====================================================================
echo                 ALL JULIUS SERVICES STOPPED                         
echo ====================================================================
echo.
timeout /t 3 >nul
