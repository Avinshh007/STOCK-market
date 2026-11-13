"""
Security and cryptography utilities for Market Analyzer.
Provides at-rest token encryption, decryption, and secure masking.
"""

import base64
import hashlib
from typing import Optional
from cryptography.fernet import Fernet
from backend.app.core.config import settings


def _get_fernet() -> Fernet:
    """Derives a deterministic 32-byte Fernet key from SECRET_KEY."""
    raw_key = hashlib.sha256(settings.SECRET_KEY.encode("utf-8")).digest()
    b64_key = base64.urlsafe_b64encode(raw_key)
    return Fernet(b64_key)


def encrypt_token(plain_token: str) -> str:
    """Encrypts access token before storing in database."""
    if not plain_token:
        return ""
    fernet = _get_fernet()
    return fernet.encrypt(plain_token.encode("utf-8")).decode("utf-8")


def decrypt_token(encrypted_token: str) -> str:
    """Decrypts stored token for internal authorized API requests."""
    if not encrypted_token:
        return ""
    fernet = _get_fernet()
    return fernet.decrypt(encrypted_token.encode("utf-8")).decode("utf-8")


def mask_token(token: Optional[str]) -> str:
    """
    Returns safely masked token representation for UI/logs.
    Example: 'eyJhbGciOiJ...dGhpcy'
    Never returns the full plain token.
    """
    if not token:
        return "None"
    token_str = str(token).strip()
    if len(token_str) <= 10:
        return "********"
    return f"{token_str[:6]}...{token_str[-4:]}"


# =========================================================================
# OPERATOR AUTHENTICATION & ACCESS CONTROL DEPENDENCIES
# =========================================================================

from typing import List, Callable
from fastapi import Depends, HTTPException, Header, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from backend.app.core.database import get_db
from backend.app.models.operator import OperatorUser
from backend.app.services.auth.operator_auth_service import OperatorAuthService

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_operator(
    db: Session = Depends(get_db),
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    x_operator_token: Optional[str] = Header(None, alias="X-Operator-Token"),
) -> OperatorUser:
    """
    Validates operator session token provided via Bearer Authorization header
    or X-Operator-Token header.
    Rejects unauthorized requests with HTTP 401.
    Never accepts forged or unauthenticated identity claims.
    """
    token = None
    if credentials and credentials.scheme.lower() == "bearer" and credentials.credentials:
        token = credentials.credentials.strip()
    elif x_operator_token and x_operator_token.strip():
        token = x_operator_token.strip()

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: Valid operator authentication token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    operator = OperatorAuthService.verify_session_token(db=db, token=token)
    if not operator:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized: Session token is invalid, expired, or revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return operator


def require_operator_role(allowed_roles: Optional[List[str]] = None) -> Callable:
    """
    Dependency factory restricting endpoint access to administrative roles.
    Under the simplified single-role model, ensures the authenticated operator has role ADMIN.
    """
    target_roles = allowed_roles or ["ADMIN"]

    def role_checker(operator: OperatorUser = Depends(get_current_operator)) -> OperatorUser:
        if operator.role != "ADMIN" or (allowed_roles and operator.role not in target_roles):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Forbidden: Administrative role 'ADMIN' required (got '{operator.role}').",
            )
        return operator

    return role_checker


# Single administrative role dependency
require_admin = require_operator_role(["ADMIN"])

