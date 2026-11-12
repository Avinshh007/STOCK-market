"""
Health check Pydantic response models.
"""

from typing import Dict, Any, Optional
from datetime import datetime
from pydantic import BaseModel, Field


class DatabaseHealthStatus(BaseModel):
    """Database connectivity status schema."""

    status: str = Field(..., examples=["healthy"])
    dialect: str = Field(..., examples=["sqlite"])
    connected: bool = Field(..., examples=[True])
    latency_ms: float = Field(..., examples=[1.25])
    database_name: str = Field(..., examples=["market_analyzer.db"])


class HealthCheckResponse(BaseModel):
    """Lightweight health check response."""

    status: str = Field(..., examples=["healthy"])
    project_name: str = Field(..., examples=["Market Analyzer"])
    version: str = Field(..., examples=["0.1.0"])
    environment: str = Field(..., examples=["development"])
    timestamp: datetime


class DetailedHealthResponse(BaseModel):
    """Detailed health check response with subsystem diagnostics."""

    status: str = Field(..., examples=["healthy"])
    project_name: str = Field(..., examples=["Market Analyzer"])
    version: str = Field(..., examples=["0.1.0"])
    environment: str = Field(..., examples=["development"])
    uptime_seconds: float = Field(..., examples=[120.5])
    database: DatabaseHealthStatus
    active_modules_count: int = Field(..., examples=[22])
    timestamp: datetime
    details: Optional[Dict[str, Any]] = None
