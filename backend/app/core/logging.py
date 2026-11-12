"""
Structured logging infrastructure for Market Analyzer.
Provides unified Loguru logger with rotation, standard library interception,
and contextual formatting.
"""

import sys
import logging
from pathlib import Path
from loguru import logger
from backend.app.core.config import settings


class InterceptHandler(logging.Handler):
    """
    Default handler from examples in loguru documentation.
    Intercepts standard library logging records and passes them to Loguru.
    """

    def emit(self, record: logging.LogRecord) -> None:
        try:
            level = logger.level(record.levelname).name
        except ValueError:
            level = record.levelno

        frame, depth = logging.currentframe(), 2
        while frame and frame.f_code.co_filename == logging.__file__:
            frame = frame.f_back
            depth += 1

        logger.opt(depth=depth, exception=record.exc_info).log(
            level, record.getMessage()
        )


def setup_logging() -> None:
    """Configures application-wide logging handlers and formats."""
    # Ensure logs directory exists
    log_dir = Path(settings.LOG_DIR)
    log_dir.mkdir(parents=True, exist_ok=True)

    # Remove all existing handlers
    logger.remove()

    # Console Handler (Human-readable, colored)
    logger.add(
        sys.stdout,
        level=settings.LOG_LEVEL,
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - "
            "<level>{message}</level>"
        ),
        colorize=True,
    )

    # File Handler (Rotated daily or per size limit, structured retention)
    file_path = log_dir / "market_analyzer_{time:YYYY-MM-DD}.log"
    logger.add(
        str(file_path),
        level=settings.LOG_LEVEL,
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation=settings.LOG_ROTATION,
        retention=settings.LOG_RETENTION,
        compression="zip",
        enqueue=True,
        backtrace=True,
        diagnose=settings.DEBUG,
    )

    # Intercept standard library logging (uvicorn, fastapi, sqlalchemy)
    logging.root.handlers = [InterceptHandler()]
    logging.root.setLevel(settings.LOG_LEVEL)

    for name in ("uvicorn", "uvicorn.error", "uvicorn.access", "fastapi", "sqlalchemy.engine"):
        _logger = logging.getLogger(name)
        _logger.handlers = [InterceptHandler()]
        _logger.propagate = False

    logger.info(
        "Market Analyzer logging initialized | Environment: {} | Level: {}",
        settings.ENVIRONMENT,
        settings.LOG_LEVEL,
    )


# Export logger instance
app_logger = logger
