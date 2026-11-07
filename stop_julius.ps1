# Julius Autonomous AI Video Automation - Shutdown Script
$ErrorActionPreference = "SilentlyContinue"

Write-Host "====================================================================" -ForegroundColor Red
Write-Host "                STOPPING ALL JULIUS SERVICES                        " -ForegroundColor Red
Write-Host "====================================================================" -ForegroundColor Red
Write-Host ""

# 1. Stop Frontend on Port 3000
Write-Host "[*] Stopping Next.js Frontend (Port 3000)..." -ForegroundColor Yellow
$Port3000 = Get-NetTCPConnection -LocalPort 3000 -ErrorAction SilentlyContinue
if ($Port3000) {
    $Port3000 | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
}

# 2. Stop Backend on Port 8000
Write-Host "[*] Stopping FastAPI Backend (Port 8000)..." -ForegroundColor Yellow
$Port8000 = Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue
if ($Port8000) {
    $Port8000 | ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }
}

# 3. Stop Worker & Service Windows
Write-Host "[*] Stopping Worker Pool and Service Windows..." -ForegroundColor Yellow
Get-Process | Where-Object { 
    $_.MainWindowTitle -like "*[Julius *" -or 
    $_.MainWindowTitle -like "*julius worker*"
} | Stop-Process -Force -ErrorAction SilentlyContinue

Write-Host ""
Write-Host "====================================================================" -ForegroundColor Green
Write-Host "                ALL JULIUS SERVICES STOPPED                         " -ForegroundColor Green
Write-Host "====================================================================" -ForegroundColor Green
Write-Host ""
Start-Sleep -Seconds 2

