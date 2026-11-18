@echo off
title Julius AI Video Launcher
cd /d "%~dp0"

echo ========================================================
echo               JULIUS LAUNCHER SELECTOR
echo ========================================================
echo.
echo Choose launch mode:
echo   [1] Local Full-Stack (Frontend localhost:3000 + Backend + Worker)
echo   [2] Vercel Tunnel Mode (Backend + Worker + ngrok for Vercel app)
echo.
set /p choice="Enter choice [1 or 2, default: 1]: "
if "%choice%"=="2" (
    call "%~dp0start_julius_vercel_tunnel.bat"
) else (
    call "%~dp0start_julius_local.bat"
)
