"""
Health check endpoints for Market Analyzer.
Provides liveness, readiness, and detailed subsystem diagnostics.
"""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.schemas.health import (
    HealthCheckResponse,
    DetailedHealthResponse,
    DatabaseHealthStatus,
)
from backend.app.services.health_service import HealthService

router = APIRouter(prefix="/health", tags=["Health & Diagnostics"])


@router.get(
    "",
    response_model=HealthCheckResponse,
    status_code=status.HTTP_200_OK,
    summary="Lightweight Health Ping",
    description="Returns immediate service liveness confirmation without hitting database.",
)
def ping_health() -> HealthCheckResponse:
    return HealthService.get_basic_health()


@router.get(
    "/detailed",
    response_model=DetailedHealthResponse,
    status_code=status.HTTP_200_OK,
    summary="Comprehensive Diagnostics",
    description="Inspects database connectivity, measures query latency, uptime, and module availability.",
)
def detailed_health(db: Session = Depends(get_db)) -> DetailedHealthResponse:
    return HealthService.get_detailed_health(db)


@router.get(
    "/db",
    response_model=DatabaseHealthStatus,
    status_code=status.HTTP_200_OK,
    summary="Database Connectivity Check",
    description="Performs an isolated ping query against the active database.",
)
def check_db(db: Session = Depends(get_db)) -> DatabaseHealthStatus:
    return HealthService.check_database(db)
