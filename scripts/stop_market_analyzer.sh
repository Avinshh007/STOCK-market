#!/usr/bin/env bash
# =========================================================================
# Market Analyzer — Linux Shutdown Script
# =========================================================================

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
cd "$PROJECT_ROOT"

echo "Stopping Market Analyzer Services..."

if [ -f logs/backend.pid ]; then
    PID=$(cat logs/backend.pid)
    echo "Stopping Backend PID: $PID"
    kill "$PID" 2>/dev/null || true
    rm -f logs/backend.pid
fi

if [ -f logs/frontend.pid ]; then
    PID=$(cat logs/frontend.pid)
    echo "Stopping Frontend PID: $PID"
    kill "$PID" 2>/dev/null || true
    rm -f logs/frontend.pid
fi

# Fallback: kill by port if still listening
fuser -k 8000/tcp 2>/dev/null || true
fuser -k 8501/tcp 2>/dev/null || true

echo "Market Analyzer services stopped."
