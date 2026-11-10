@echo off
setlocal EnableExtensions EnableDelayedExpansion
title Stopping Julius Services...

echo ====================================================================
echo                 STOPPING ALL JULIUS SERVICES                        
echo ====================================================================
echo.

REM 1. Terminate Frontend on port 3000
echo [*] Stopping Next.js Frontend (Port 3000)...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":3000 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)

REM 2. Terminate Backend API on port 8000
echo [*] Stopping FastAPI Backend (Port 8000)...
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000 " ^| findstr "LISTENING"') do (
    taskkill /F /PID %%a >nul 2>&1
)

REM 3. Terminate Julius Worker & Python service processes
echo [*] Stopping Background Worker Pool and API processes...
taskkill /F /FI "WINDOWTITLE eq [Julius 3/4]*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq *julius worker*" >nul 2>&1
powershell -NoProfile -Command "Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like '*julius*worker*' -or $_.CommandLine -like '*uvicorn*julius.api.main*' } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }" >nul 2>&1

REM 4. Close associated command windows
echo [*] Closing service console windows...
taskkill /F /FI "WINDOWTITLE eq [Julius 1/4]*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq [Julius 2/4]*" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq [Julius 4/4]*" >nul 2>&1

echo.
echo ====================================================================
echo                 ALL JULIUS SERVICES STOPPED                         
echo ====================================================================
echo.
ping 127.0.0.1 -n 3 >nul
