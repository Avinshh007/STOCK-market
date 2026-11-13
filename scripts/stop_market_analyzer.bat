@echo off
REM =========================================================================
REM Market Analyzer — Windows Shutdown Script
REM Gracefully stops processes listening on ports 8000 (Backend) and 8501 (Frontend)
REM =========================================================================
setlocal enabledelayedexpansion

echo ===============================================================================
echo Stopping Market Analyzer Services...
echo ===============================================================================

REM Stop port 8000 (FastAPI Backend)
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8000 ^| findstr LISTENING') do (
    echo Stopping Backend process PID: %%a ...
    taskkill /F /PID %%a >nul 2>&1
)

REM Stop port 8501 (Streamlit Frontend)
for /f "tokens=5" %%a in ('netstat -aon ^| findstr :8501 ^| findstr LISTENING') do (
    echo Stopping Frontend process PID: %%a ...
    taskkill /F /PID %%a >nul 2>&1
)

echo.
echo Market Analyzer services stopped cleanly.
echo ===============================================================================
pause
