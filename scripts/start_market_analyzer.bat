@echo off
REM =========================================================================
REM Market Analyzer — Windows Production / Development Startup Script
REM =========================================================================
setlocal enabledelayedexpansion

echo ===============================================================================
echo Starting Market Analyzer (FastAPI Backend + Streamlit Frontend)
echo ===============================================================================

REM Navigate to project root
cd /d "%~dp0\.."

REM Check virtualenv
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment not found at .venv\Scripts\python.exe
    echo Please create virtualenv and install dependencies:
    echo   python -m venv .venv
    echo   .\.venv\Scripts\pip install -r requirements.txt
    pause
    exit /b 1
)

REM Ensure data, logs, and backups directories exist
if not exist "data" mkdir "data"
if not exist "logs" mkdir "logs"
if not exist "backups" mkdir "backups"

echo [1/3] Launching FastAPI Backend on http://127.0.0.1:8000 ...
start "Market Analyzer Backend" /min cmd /c ".\.venv\Scripts\python scripts\run_backend.py"

REM Wait 3 seconds for backend to initialize
timeout /t 3 /nobreak >nul

echo [2/3] Launching Streamlit Frontend on http://127.0.0.1:8501 ...
start "Market Analyzer Frontend" /min cmd /c ".\.venv\Scripts\python scripts\run_frontend.py"

REM Wait 2 seconds
timeout /t 2 /nobreak >nul

echo [3/3] Launching browser to http://localhost:8501 ...
start http://localhost:8501

echo.
echo ===============================================================================
echo Market Analyzer is running!
echo Backend API Docs: http://127.0.0.1:8000/docs
echo Frontend Portal:  http://127.0.0.1:8501
echo To shut down cleanly, run: scripts\stop_market_analyzer.bat
echo ===============================================================================
pause
