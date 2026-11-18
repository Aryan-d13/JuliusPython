@echo off
setlocal EnableExtensions
title Stopping Julius Local Services...

echo ====================================================================
echo             STOPPING JULIUS LOCAL FULL-STACK SERVICES               
echo ====================================================================
echo.

REM 1. Terminate Local Frontend on port 3000
echo [*] Stopping Next.js Local Frontend (Port 3000)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":3000"') do (
    taskkill /F /PID %%a >nul 2>&1
)

REM 2. Terminate Backend API on port 8000
echo [*] Stopping FastAPI Backend (Port 8000)...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr ":8000"') do (
    taskkill /F /PID %%a >nul 2>&1
)

REM 3. Close specific Julius service windows
echo [*] Stopping Background Worker Pool and Service Windows...
taskkill /F /FI "WINDOWTITLE eq Julius Worker" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq Julius API" >nul 2>&1
taskkill /F /FI "WINDOWTITLE eq Julius Frontend" >nul 2>&1

echo.
echo ====================================================================
echo             ALL LOCAL JULIUS SERVICES STOPPED                       
echo ====================================================================
echo.
