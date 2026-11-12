"""
Unit tests for structured logging infrastructure.
"""

from pathlib import Path
from backend.app.core.logging import app_logger, setup_logging
from backend.app.core.config import settings


def test_logger_setup():
    """Verify that logger setup creates log directory without errors."""
    setup_logging()
    log_dir = Path(settings.LOG_DIR)
    assert log_dir.exists()
    assert log_dir.is_dir()


def test_logger_emits_message():
    """Verify logger accepts calls without raising exceptions."""
    try:
        app_logger.info("Unit test logging message | status=OK")
        assert True
    except Exception as exc:
        pytest.fail(f"Logger failed to emit message: {exc}")
