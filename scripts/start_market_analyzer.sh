#!/usr/bin/env bash
# =========================================================================
# Market Analyzer — Linux Production / Development Startup Script
# =========================================================================

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

echo "==============================================================================="
echo " Starting Market Analyzer (FastAPI Backend + Streamlit Frontend)"
echo "==============================================================================="

# Virtualenv detection
PYTHON_BIN="$PROJECT_ROOT/.venv/bin/python"
if [ ! -f "$PYTHON_BIN" ]; then
    PYTHON_BIN="python3"
fi

# Ensure storage directories exist
mkdir -p data logs backups

# Start FastAPI Backend
echo "[1/2] Starting FastAPI Backend on port 8000..."
nohup "$PYTHON_BIN" scripts/run_backend.py > logs/backend.log 2>&1 &
BACKEND_PID=$!
echo $BACKEND_PID > logs/backend.pid
echo "FastAPI Backend started with PID $BACKEND_PID"

sleep 3

# Start Streamlit Frontend
echo "[2/2] Starting Streamlit Frontend on port 8501..."
nohup "$PYTHON_BIN" scripts/run_frontend.py > logs/frontend.log 2>&1 &
FRONTEND_PID=$!
echo $FRONTEND_PID > logs/frontend.pid
echo "Streamlit Frontend started with PID $FRONTEND_PID"

echo "==============================================================================="
echo " Market Analyzer successfully started!"
echo " Backend API:     http://localhost:8000/api/v1/health"
echo " Streamlit Portal: http://localhost:8501"
echo " Stop with:       ./scripts/stop_market_analyzer.sh"
echo "==============================================================================="
