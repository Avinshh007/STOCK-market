"""
Resilient API Client for communicating with the FastAPI backend.
"""

from typing import Any, Dict, List, Optional
import requests
from frontend.streamlit.config import BACKEND_API_BASE_URL, REQUEST_TIMEOUT_SECONDS


class BackendAPIClient:
    """Client for querying the Market Analyzer backend REST endpoints."""

    def __init__(self, base_url: str = BACKEND_API_BASE_URL, timeout: int = REQUEST_TIMEOUT_SECONDS):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def check_connection(self) -> bool:
        """Verifies whether the backend server is reachable."""
        try:
            res = requests.get(f"{self.base_url}/health", timeout=self.timeout)
            return res.status_code == 200
        except Exception:
            return False

    def get_health(self) -> Optional[Dict[str, Any]]:
        """Queries basic health status."""
        try:
            res = requests.get(f"{self.base_url}/health", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_detailed_health(self) -> Optional[Dict[str, Any]]:
        """Queries detailed system and database health."""
        try:
            res = requests.get(f"{self.base_url}/health/detailed", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_system_overview(self) -> Optional[Dict[str, Any]]:
        """Queries system overview and module health."""
        try:
            res = requests.get(f"{self.base_url}/system/overview", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_modules(self) -> List[Dict[str, Any]]:
        """Queries all registered system modules."""
        try:
            res = requests.get(f"{self.base_url}/system/modules", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def get_intelligence_sources(self, category: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Queries Market Intelligence Hub sources."""
        params = {}
        if category and category != "All":
            params["category"] = category
        try:
            res = requests.get(f"{self.base_url}/intelligence/sources", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def toggle_source(self, source_id: int, is_enabled: bool) -> bool:
        """Toggles an intelligence source status."""
        try:
            res = requests.post(
                f"{self.base_url}/intelligence/sources/{source_id}/toggle",
                json={"is_enabled": is_enabled},
                timeout=self.timeout,
            )
            return res.status_code == 200
        except Exception:
            return False


# Singleton client instance
api_client = BackendAPIClient()
