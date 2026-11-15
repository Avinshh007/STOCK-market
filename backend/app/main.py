"""
Market Analyzer — FastAPI Master Application.
Main entrypoint for the trading intelligence backend service.
"""

import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.app.core.config import settings
from backend.app.core.logging import setup_logging, app_logger
from backend.app.core.exceptions import register_exception_handlers
from backend.app.db.init_db import init_database
from backend.app.api.v1.api import api_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle management."""
    # Setup structured logging
    setup_logging()
    app_logger.info("Initializing Market Analyzer Backend (v{})...", settings.VERSION)

    # Initialize SQLite database and seed initial catalog
    init_database()
    app_logger.info("Database and subsystem registries initialized successfully.")

    # Paper trading startup recovery (preserves valid states and lapses orders past session hours)
    try:
        from backend.app.core.database import SessionLocal
        from backend.app.services.paper_trading.execution_engine import SimulatedExecutionEngine
        with SessionLocal() as db:
            SimulatedExecutionEngine.recover_on_startup(db)
    except Exception as exc:
        app_logger.warning("Paper trading startup recovery encountered an issue: {}", exc)

    # Start background alert scheduler
    try:
        from backend.app.services.alerts.alert_scheduler_service import alert_scheduler
        alert_scheduler.start_scheduler()
    except Exception as exc:
        app_logger.error("Failed to start background alert scheduler: {}", exc)

    # Start automated intraday options monitoring service (Stage 2.5)
    try:
        from backend.app.services.paper_trading.options_monitor_service import options_monitor
        options_monitor.start_monitoring()
    except Exception as exc:
        app_logger.error("Failed to start automated intraday options monitor: {}", exc)

    yield

    # Shutdown automated intraday options monitor
    try:
        from backend.app.services.paper_trading.options_monitor_service import options_monitor
        options_monitor.stop_monitoring()
    except Exception as exc:
        app_logger.error("Failed to cleanly stop options monitor: {}", exc)

    # Shutdown background alert scheduler
    try:
        from backend.app.services.alerts.alert_scheduler_service import alert_scheduler
        alert_scheduler.shutdown_scheduler()
    except Exception as exc:
        app_logger.error("Failed to cleanly shut down alert scheduler: {}", exc)

    app_logger.info("Market Analyzer Backend shutting down gracefully.")


def create_application() -> FastAPI:
    """Builds and configures the FastAPI application instance."""
    app = FastAPI(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description="Professional Personal Trading Intelligence Backend Service",
        openapi_url=f"{settings.API_V1_STR}/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    # CORS Middleware
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_origin_regex=settings.ALLOWED_ORIGINS_REGEX,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Request Timing and Logging Middleware
    @app.middleware("http")
    async def log_requests_middleware(request: Request, call_next):
        start_time = time.perf_counter()
        response = await call_next(request)
        process_time_ms = round((time.perf_counter() - start_time) * 1000, 2)
        app_logger.info(
            "{} {} | Status: {} | Latency: {}ms",
            request.method,
            request.url.path,
            response.status_code,
            process_time_ms,
        )
        response.headers["X-Process-Time-Ms"] = str(process_time_ms)
        return response

    # Register custom domain and validation exception handlers
    register_exception_handlers(app)

    # Mount API v1 router
    app.include_router(api_router, prefix=settings.API_V1_STR)

    # Root endpoint
    @app.get("/", tags=["Root"])
    def root():
        return JSONResponse(
            content={
                "project": settings.PROJECT_NAME,
                "version": settings.VERSION,
                "status": "operational",
                "docs_url": "/docs",
                "health_check": f"{settings.API_V1_STR}/health",
                "system_overview": f"{settings.API_V1_STR}/system/overview",
                "intelligence_sources": f"{settings.API_V1_STR}/intelligence/sources",
            }
        )

    return app


app = create_application()
