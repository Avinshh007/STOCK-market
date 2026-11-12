"""
Market Intelligence Source Registry schemas.
"""

from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class IntelligenceSourceSchema(BaseModel):
    """Schema for individual intelligence data sources."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    source_name: str = Field(..., examples=["Moneycontrol"])
    category: str = Field(..., examples=["Indian financial news"])
    access_method: str = Field(..., examples=["RSS"])
    endpoint_or_feed_url: Optional[str] = None
    source_url: Optional[str] = None
    is_enabled: bool = Field(..., examples=[True])
    auth_required: bool = False
    auth_type: str = "None"
    license_notes: Optional[str] = None
    sync_interval_minutes: int = Field(..., examples=[15])
    last_successful_sync: Optional[datetime] = None
    last_error_message: Optional[str] = None
    reliability_score: float = Field(..., examples=[0.98])
    articles_count: int = 0
    health_status: str = "IDLE"
    operational_status: str = "DISCONNECTED"
    notes: Optional[str] = None


class SourceRegistryResponse(BaseModel):
    """Response containing list of registered intelligence sources."""

    total_sources: int
    enabled_sources: int
    operational_sources: int
    categories: List[str]
    sources: List[IntelligenceSourceSchema]
    timestamp: datetime


class SourceToggleRequest(BaseModel):
    """Request payload for enabling or disabling a source."""

    is_enabled: bool
