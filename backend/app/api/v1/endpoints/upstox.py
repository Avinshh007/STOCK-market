"""
Upstox Authentication REST endpoints.
Exposes status, dialog URL generation, OAuth callback exchange, and logout.
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.services.upstox_service import UpstoxAuthService
from backend.app.schemas.upstox import (
    UpstoxAuthUrlResponse,
    UpstoxAuthStatusResponse,
    UpstoxAuthCallbackResponse,
    UpstoxLogoutResponse,
)

router = APIRouter(prefix="/upstox", tags=["Upstox Authentication"])


@router.get(
    "/status",
    response_model=UpstoxAuthStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Upstox Auth Status",
    description="Reports connection state, expiry countdown, user details, and masked token.",
)
def get_auth_status(db: Session = Depends(get_db)) -> UpstoxAuthStatusResponse:
    return UpstoxAuthService.get_auth_status(db)


@router.get(
    "/auth/url",
    response_model=UpstoxAuthUrlResponse,
    status_code=status.HTTP_200_OK,
    summary="Generate Upstox Authorization URL",
    description="Constructs official Upstox OAuth2 dialog link with configured client_id and redirect_uri.",
)
def get_auth_url(
    state: Optional[str] = Query("market_analyzer_auth", description="Optional state parameter"),
) -> UpstoxAuthUrlResponse:
    return UpstoxAuthService.get_authorization_url(state=state)


@router.get(
    "/auth/callback",
    response_model=UpstoxAuthCallbackResponse,
    status_code=status.HTTP_200_OK,
    summary="Upstox OAuth Callback Handler",
    description="Receives authorization code from Upstox redirect and exchanges it for access token.",
)
def auth_callback(
    code: str = Query(..., description="Authorization code from Upstox redirect dialog"),
    db: Session = Depends(get_db),
) -> UpstoxAuthCallbackResponse:
    return UpstoxAuthService.exchange_code_for_token(db=db, code=code)


@router.post(
    "/auth/logout",
    response_model=UpstoxLogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Terminate Upstox Session",
    description="Deactivates stored token session.",
)
def logout(db: Session = Depends(get_db)) -> UpstoxLogoutResponse:
    return UpstoxAuthService.logout(db=db)
