"""
Health diagnostics service.
Monitors database connectivity, query latency, system uptime, and component states.
"""

import time
from datetime import datetime, timezone
from sqlalchemy import text
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.core.logging import app_logger
from backend.app.schemas.health import (
    HealthCheckResponse,
    DetailedHealthResponse,
    DatabaseHealthStatus,
)
from backend.app.models.system import ModuleStatus

# Application start timestamp
APP_START_TIME = time.time()


class HealthService:
    """Provides methods to inspect system and database health."""

    @staticmethod
    def get_basic_health() -> HealthCheckResponse:
        """Returns lightweight application health ping."""
        return HealthCheckResponse(
            status="healthy",
            project_name=settings.PROJECT_NAME,
            version=settings.VERSION,
            environment=settings.ENVIRONMENT,
            timestamp=datetime.now(timezone.utc),
        )

    @staticmethod
    def check_database(db: Session) -> DatabaseHealthStatus:
        """Executes a diagnostic ping query to verify database health and measure latency."""
        start_time = time.perf_counter()
        dialect = db.bind.dialect.name if db.bind else "unknown"
        db_name = (
            settings.DATABASE_URL.split("/")[-1]
            if "sqlite" in settings.DATABASE_URL
            else "postgresql"
        )

        try:
            db.execute(text("SELECT 1"))
            latency_ms = round((time.perf_counter() - start_time) * 1000, 2)
            return DatabaseHealthStatus(
                status="healthy",
                dialect=dialect,
                connected=True,
                latency_ms=latency_ms,
                database_name=db_name,
            )
        except Exception as exc:
            app_logger.error("Database health check ping failed: {}", exc)
            return DatabaseHealthStatus(
                status="unhealthy",
                dialect=dialect,
                connected=False,
                latency_ms=-1.0,
                database_name=db_name,
            )

    @classmethod
    def get_detailed_health(cls, db: Session) -> DetailedHealthResponse:
        """Collects full diagnostic report including database connectivity and module statuses."""
        uptime_seconds = round(time.time() - APP_START_TIME, 2)
        db_status = cls.check_database(db)

        # Count active operational modules
        try:
            active_modules = (
                db.query(ModuleStatus)
                .filter(ModuleStatus.is_enabled == True)
                .count()
            )
        except Exception as exc:
            app_logger.warning("Failed to count active modules: {}", exc)
            active_modules = 0

        overall_status = "healthy" if db_status.connected else "degraded"

        return DetailedHealthResponse(
            status=overall_status,
            project_name=settings.PROJECT_NAME,
            version=settings.VERSION,
            environment=settings.ENVIRONMENT,
            uptime_seconds=uptime_seconds,
            database=db_status,
            active_modules_count=active_modules,
            timestamp=datetime.now(timezone.utc),
            details={
                "debug_mode": settings.DEBUG,
                "log_level": settings.LOG_LEVEL,
                "redis_configured": bool(settings.REDIS_URL),
                "upstox_configured": bool(settings.UPSTOX_API_KEY),
            },
        )
