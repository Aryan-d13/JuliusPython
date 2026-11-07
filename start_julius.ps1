# Julius Autonomous AI Video Automation - Full-Stack PowerShell Launcher
$ErrorActionPreference = "Continue"

Write-Host "====================================================================" -ForegroundColor Cyan
Write-Host "              STARTING JULIUS AI VIDEO PLATFORM                     " -ForegroundColor Cyan
Write-Host "====================================================================" -ForegroundColor Cyan
Write-Host ""

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

# 1. Check Python virtual environment
$VenvPython = Join-Path $ScriptDir ".venv\Scripts\python.exe"
$JuliusCli  = Join-Path $ScriptDir ".venv\Scripts\julius.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Host "[ERROR] Virtual environment (.venv) not found at: $VenvPython" -ForegroundColor Red
    Write-Host "Please create the Python virtual environment before launching." -ForegroundColor Yellow
    pause
    exit 1
}

# 2. Check pnpm
if (-not (Get-Command pnpm -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] pnpm is not found in PATH." -ForegroundColor Red
    pause
    exit 1
}

# 3. Check / Start Redis
Write-Host "[*] Checking Redis server on port 6379..." -ForegroundColor Yellow
$RedisConn = Test-NetConnection -ComputerName 127.0.0.1 -Port 6379 -WarningAction SilentlyContinue
if ($RedisConn.TcpTestSucceeded) {
    Write-Host "[+] Redis is already running on port 6379." -ForegroundColor Green
} else {
    Write-Host "[+] Starting Redis server..." -ForegroundColor Yellow
    $RedisPath = "C:\Program Files\Redis\redis-server.exe"
    if (Test-Path $RedisPath) {
        Start-Process -FilePath $RedisPath -WindowStyle Minimized
    } else {
        Start-Process -FilePath "redis-server" -WindowStyle Minimized -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 2
}

# 4. Start FastAPI Backend API
Write-Host "[*] Starting FastAPI Backend on http://127.0.0.1:8000..." -ForegroundColor Yellow
Start-Process -FilePath "cmd.exe" -ArgumentList "/k title [Julius 2/4] Backend API (Port 8000) && `"$VenvPython`" -m uvicorn julius.api.main:app --host 127.0.0.1 --port 8000" -WorkingDirectory $ScriptDir
Start-Sleep -Seconds 3

# 5. Start Background Worker Pool
Write-Host "[*] Starting Background Worker Pool (Whisper + NVENC)..." -ForegroundColor Yellow
Start-Process -FilePath "cmd.exe" -ArgumentList "/k title [Julius 3/4] Worker Pool && `"$JuliusCli`" worker start --concurrency 2 --gpu-concurrency 1" -WorkingDirectory $ScriptDir
Start-Sleep -Seconds 2

# 6. Start Next.js Frontend
Write-Host "[*] Starting Next.js Frontend on http://localhost:3000..." -ForegroundColor Yellow
$FrontendDir = Join-Path $ScriptDir "frontend"
if (Test-Path (Join-Path $FrontendDir ".next")) {
    Start-Process -FilePath "cmd.exe" -ArgumentList "/k title [Julius 4/4] Frontend (Port 3000) && pnpm start" -WorkingDirectory $FrontendDir
} else {
    Start-Process -FilePath "cmd.exe" -ArgumentList "/k title [Julius 4/4] Frontend (Port 3000) && pnpm dev" -WorkingDirectory $FrontendDir
}
Start-Sleep -Seconds 3

# 7. Open Browser
Write-Host "[*] Opening Julius Dashboard in default browser..." -ForegroundColor Green
Start-Process "http://localhost:3000"

Write-Host ""
Write-Host "====================================================================" -ForegroundColor Green
Write-Host "                 JULIUS SERVICES ARE NOW RUNNING                    " -ForegroundColor Green
Write-Host "====================================================================" -ForegroundColor Green
Write-Host "  [+] Frontend Dashboard:  http://localhost:3000" -ForegroundColor White
Write-Host "  [+] Backend REST API:    http://127.0.0.1:8000" -ForegroundColor White
Write-Host "  [+] Interactive Docs:    http://127.0.0.1:8000/docs" -ForegroundColor White
Write-Host "  [+] Health Telemetry:    http://127.0.0.1:8000/api/v1/health" -ForegroundColor White
Write-Host "  [+] Redis Task Broker:   127.0.0.1:6379" -ForegroundColor White
Write-Host "====================================================================" -ForegroundColor Green
Write-Host "  Keep the service windows open while using Julius." -ForegroundColor Yellow
Write-Host "  To stop all services in one go, run: .\stop_julius.ps1" -ForegroundColor Yellow
Write-Host "====================================================================" -ForegroundColor Green
Write-Host ""

