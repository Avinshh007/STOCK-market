"""
REST API endpoints for Operator Authentication & Authorization (Module 16 & System Security).
"""

from fastapi import APIRouter, Depends, HTTPException, Header, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_operator, bearer_scheme
from backend.app.models.operator import OperatorUser
from backend.app.schemas.operator import (
    OperatorLoginRequest,
    OperatorLoginResponse,
    OperatorUserSummary,
    OperatorLogoutResponse,
)
from backend.app.services.auth.operator_auth_service import OperatorAuthService

router = APIRouter(prefix="/auth/operator", tags=["System Security - Operator Authentication"])


@router.post(
    "/login",
    response_model=OperatorLoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Operator Login",
    description="Authenticates operator credentials and returns a secure bearer session token.",
)
def login(
    payload: OperatorLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> OperatorLoginResponse:
    client_ip = request.client.host if request.client else "127.0.0.1"
    rate_limit_key = f"{client_ip}:{payload.username.strip()}"

    is_allowed, retry_after = OperatorAuthService.check_rate_limit(rate_limit_key)
    if not is_allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many failed login attempts. Please wait {retry_after} seconds before retrying.",
            headers={"Retry-After": str(retry_after)},
        )

    op = OperatorAuthService.authenticate(db, username=payload.username, password=payload.password)
    if not op:
        OperatorAuthService.record_failed_attempt(rate_limit_key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Successful login: reset rate limit tracking
    OperatorAuthService.reset_failed_attempts(rate_limit_key)

    session = OperatorAuthService.create_session(db, operator=op)
    return OperatorLoginResponse(
        token=session.token,
        token_type="bearer",
        expires_at=session.expires_at,
        operator=OperatorUserSummary(
            id=op.id,
            username=op.username,
            role=op.role,
            is_active=op.is_active,
            created_at=op.created_at,
        ),
    )


@router.post(
    "/logout",
    response_model=OperatorLogoutResponse,
    status_code=status.HTTP_200_OK,
    summary="Operator Logout",
    description="Revokes the active operator session token.",
)
def logout(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    x_operator_token: str = Header(None, alias="X-Operator-Token"),
    db: Session = Depends(get_db),
) -> OperatorLogoutResponse:
    token = None
    if credentials and credentials.scheme.lower() == "bearer" and credentials.credentials:
        token = credentials.credentials.strip()
    elif x_operator_token and x_operator_token.strip():
        token = x_operator_token.strip()

    if token:
        OperatorAuthService.revoke_session(db, token=token)

    return OperatorLogoutResponse()


@router.get(
    "/me",
    response_model=OperatorUserSummary,
    status_code=status.HTTP_200_OK,
    summary="Current Operator Profile",
    description="Returns identity and role profile of authenticated operator.",
)
def get_current_operator_profile(
    operator: OperatorUser = Depends(get_current_operator),
) -> OperatorUserSummary:
    return OperatorUserSummary(
        id=operator.id,
        username=operator.username,
        role=operator.role,
        is_active=operator.is_active,
        created_at=operator.created_at,
    )
