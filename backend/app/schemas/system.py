"""
System and module tracking Pydantic schemas.
"""

from typing import List, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class ModuleStatusSchema(BaseModel):
    """Schema representing an individual system module."""

    model_config = ConfigDict(from_attributes=True)

    module_number: int = Field(..., examples=[1])
    module_name: str = Field(..., examples=["Upstox authentication"])
    category: str = Field(..., examples=["Core"])
    is_enabled: bool = Field(..., examples=[True])
    status: str = Field(..., examples=["operational"])
    version: str = Field(..., examples=["1.0.0"])
    description: Optional[str] = None
    last_heartbeat: datetime


class SystemOverviewSchema(BaseModel):
    """Overall system architecture overview."""

    total_modules: int = Field(..., examples=[22])
    operational_modules: int = Field(..., examples=[22])
    system_status: str = Field(..., examples=["healthy"])
    modules: List[ModuleStatusSchema]
    timestamp: datetime
