"""
Streamlit dashboard configuration.
"""

import os

BACKEND_API_BASE_URL = os.getenv("BACKEND_API_BASE_URL", "http://127.0.0.1:8000/api/v1")
REQUEST_TIMEOUT_SECONDS = int(os.getenv("REQUEST_TIMEOUT_SECONDS", "5"))
REFRESH_INTERVAL_SECONDS = 30
APP_TITLE = "Market Analyzer — Trading Intelligence"
PAGE_ICON = "📈"
