"""
Pydantic Schemas for Operator Authentication & Authorization (Module 16 & System Security).
"""

from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field


class OperatorLoginRequest(BaseModel):
    """Credentials submitted for operator authentication."""

    username: str = Field(..., min_length=3, max_length=50, description="Operator username")
    password: str = Field(..., min_length=8, description="Operator password")


class OperatorUserSummary(BaseModel):
    """Public administrator user details."""

    id: int
    username: str
    role: str = "ADMIN"
    is_active: bool
    created_at: datetime


class OperatorLoginResponse(BaseModel):
    """Response returned upon successful operator authentication."""

    token: str = Field(..., description="Active session token (Bearer)")
    token_type: str = "bearer"
    expires_at: datetime = Field(..., description="UTC expiration timestamp of session token")
    operator: OperatorUserSummary


class OperatorLogoutResponse(BaseModel):
    """Response returned upon session termination."""

    status: str = "SUCCESS"
    message: str = "Operator session revoked successfully."
