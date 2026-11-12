"""
Pydantic schemas for Upstox OAuth authentication.
Ensures tokens and secrets are never exposed in responses.
"""

from typing import Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class UpstoxAuthUrlResponse(BaseModel):
    """Response containing the official Upstox OAuth authorization dialog URL."""

    auth_url: str = Field(..., examples=["https://api.upstox.com/v2/login/authorization/dialog?..."])
    client_id_configured: bool = Field(..., examples=[True])
    redirect_uri: str = Field(..., examples=["http://127.0.0.1:8000/api/v1/upstox/auth/callback"])


class UpstoxAuthStatusResponse(BaseModel):
    """Safe authentication status report without plaintext secrets or tokens."""

    is_authenticated: bool = Field(..., examples=[True])
    is_expired: bool = Field(..., examples=[False])
    user_id: Optional[str] = Field(None, examples=["UP123456"])
    user_name: Optional[str] = Field(None, examples=["Rohan Sharma"])
    email: Optional[str] = Field(None, examples=["rohan@example.com"])
    broker: str = Field("UPSTOX", examples=["UPSTOX"])
    issued_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    seconds_remaining: Optional[int] = Field(None, examples=[28800])
    token_masked: Optional[str] = Field(None, examples=["eyJhbG...9a8f"])
    message: str = Field(..., examples=["Authenticated and token valid."])


class UpstoxAuthCallbackResponse(BaseModel):
    """Callback authorization exchange outcome."""

    success: bool = Field(..., examples=[True])
    message: str = Field(..., examples=["Upstox authentication successful"])
    user_id: Optional[str] = None
    user_name: Optional[str] = None
    expires_at: Optional[datetime] = None


class UpstoxLogoutResponse(BaseModel):
    """Logout outcome schema."""

    success: bool = Field(..., examples=[True])
    message: str = Field(..., examples=["Upstox session terminated successfully"])
