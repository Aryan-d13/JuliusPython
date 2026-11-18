@echo off
setlocal EnableExtensions
title Stopping Julius Cloud Hybrid Worker...

echo ====================================================================
echo             STOPPING JULIUS CLOUD HYBRID WORKER                     
echo ====================================================================
echo.

taskkill /F /FI "WINDOWTITLE eq Julius AI Video - Cloud Hybrid Worker (Laptop GPU)" >nul 2>&1

echo [*] Julius Cloud Hybrid Worker stopped.
echo ====================================================================
echo.
