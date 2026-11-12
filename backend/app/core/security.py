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
