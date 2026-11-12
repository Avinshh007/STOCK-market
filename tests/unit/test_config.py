"""
Unit tests for application configuration.
"""

from backend.app.core.config import settings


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
