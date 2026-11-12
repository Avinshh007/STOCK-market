"""
Streamlit dashboard configuration.
Ensures network-independent communication with backend via localhost or environment variables.
"""

import os

# API Base URL: configurable via BACKEND_API_BASE_URL or API_BASE_URL; defaults to localhost for development
BACKEND_API_BASE_URL = (
    os.getenv("BACKEND_API_BASE_URL")
    or os.getenv("API_BASE_URL")
    or "http://localhost:8000/api/v1"
).rstrip("/")

# WebSocket URL for real-time market data streaming
BACKEND_WS_URL = (
    os.getenv("BACKEND_WS_URL")
    or os.getenv("WS_BASE_URL")
    or BACKEND_API_BASE_URL.replace("https://", "wss://").replace("http://", "ws://") + "/market/ws"
)

REQUEST_TIMEOUT_SECONDS = int(os.getenv("REQUEST_TIMEOUT_SECONDS", "10"))
REFRESH_INTERVAL_SECONDS = 30
APP_TITLE = "Market Analyzer — Trading Intelligence"
PAGE_ICON = "📈"
