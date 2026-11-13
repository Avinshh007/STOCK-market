# =========================================================================
# Market Analyzer — PowerShell Startup Script
# =========================================================================

$ErrorActionPreference = "Stop"
$ProjectRoot = Resolve-Path "$PSScriptRoot\.."
Set-Location $ProjectRoot

Write-Host "===============================================================================" -ForegroundColor Cyan
Write-Host " Starting Market Analyzer (FastAPI Backend + Streamlit Frontend)" -ForegroundColor Cyan
Write-Host "===============================================================================" -ForegroundColor Cyan

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $VenvPython)) {
    Write-Error "Virtual environment not found at $VenvPython. Run: python -m venv .venv; .\.venv\Scripts\pip install -r requirements.txt"
}

# Ensure storage directories exist
@("data", "logs", "backups") | ForEach-Object {
    $dir = Join-Path $ProjectRoot $_
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir | Out-Null }
}

Write-Host "[1/3] Starting FastAPI Backend on http://127.0.0.1:8000 ..." -ForegroundColor Yellow
$BackendProcess = Start-Process -FilePath $VenvPython -ArgumentList "scripts\run_backend.py" -WorkingDirectory $ProjectRoot -PassThru -WindowStyle Minimized

Start-Sleep -Seconds 3

Write-Host "[2/3] Starting Streamlit Frontend on http://127.0.0.1:8501 ..." -ForegroundColor Yellow
$FrontendProcess = Start-Process -FilePath $VenvPython -ArgumentList "scripts\run_frontend.py" -WorkingDirectory $ProjectRoot -PassThru -WindowStyle Minimized

Start-Sleep -Seconds 2

Write-Host "[3/3] Opening Browser..." -ForegroundColor Yellow
Start-Process "http://localhost:8501"

Write-Host ""
Write-Host "===============================================================================" -ForegroundColor Green
Write-Host " Market Analyzer is running!" -ForegroundColor Green
Write-Host " Backend PID: $($BackendProcess.Id) | Frontend PID: $($FrontendProcess.Id)" -ForegroundColor Green
Write-Host " Backend Docs: http://127.0.0.1:8000/docs" -ForegroundColor Green
Write-Host " Frontend Portal: http://127.0.0.1:8501" -ForegroundColor Green
Write-Host " To stop, run scripts\stop_market_analyzer.bat" -ForegroundColor Green
Write-Host "===============================================================================" -ForegroundColor Green
