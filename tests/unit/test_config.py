"""
Unit tests for application configuration and network independence.
"""

import os
import re
from backend.app.core.config import settings, Settings
from frontend.streamlit.config import BACKEND_API_BASE_URL, BACKEND_WS_URL


def test_settings_load_defaults():
    """Verify that core settings load properly with valid types."""
    assert settings.PROJECT_NAME == "Market Analyzer"
    assert settings.VERSION == "0.1.0"
    assert settings.API_V1_STR == "/api/v1"
    assert isinstance(settings.ALLOWED_ORIGINS, list)
    assert len(settings.ALLOWED_ORIGINS) > 0
    assert "sqlite" in settings.DATABASE_URL or "postgresql" in settings.DATABASE_URL


def test_cors_origins_parsing():
    """Verify that CORS origins list includes localhost and Streamlit defaults."""
    origins = settings.ALLOWED_ORIGINS
    assert any("8501" in origin for origin in origins)
    assert any("8000" in origin for origin in origins)


def test_cors_origins_json_and_comma_parsing():
    """Verify that assemble_cors_origins parses JSON array strings and comma-separated lists."""
    # JSON array string
    json_str = '["http://localhost:8501", "http://127.0.0.1:8501", "http://192.168.1.100:8501"]'
    parsed_json = Settings.assemble_cors_origins(json_str)
    assert len(parsed_json) == 3
    assert "http://192.168.1.100:8501" in parsed_json

    # Comma-separated string
    comma_str = "http://localhost:8501, http://10.0.0.5:8501"
    parsed_comma = Settings.assemble_cors_origins(comma_str)
    assert len(parsed_comma) == 2
    assert "http://10.0.0.5:8501" in parsed_comma

    # Fallback list
    assert len(Settings.assemble_cors_origins([])) == 0


def test_cors_origins_regex():
    """Verify that ALLOWED_ORIGINS_REGEX permits localhost and 127.0.0.1 on any port."""
    pattern = re.compile(settings.ALLOWED_ORIGINS_REGEX)
    assert pattern.match("http://localhost:8501") is not None
    assert pattern.match("http://127.0.0.1:8000") is not None
    assert pattern.match("http://localhost:3000") is not None
    assert pattern.match("http://evil-attacker.com") is None


def test_frontend_network_independence():
    """Verify that frontend API base URL defaults to localhost and is configurable."""
    assert "localhost" in BACKEND_API_BASE_URL or "127.0.0.1" in BACKEND_API_BASE_URL
    assert BACKEND_API_BASE_URL.endswith("/api/v1")
    assert "market/ws" in BACKEND_WS_URL

