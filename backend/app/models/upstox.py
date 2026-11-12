"""
ORM models for Upstox OAuth session and token state.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from backend.app.core.database import Base


class UpstoxToken(Base):
    """Stores Upstox OAuth tokens securely at rest."""

    __tablename__ = "upstox_tokens"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(String(100), nullable=False, index=True)
    user_name = Column(String(200), nullable=True)
    email = Column(String(200), nullable=True)
    broker = Column(String(50), default="UPSTOX", nullable=False)
    access_token_encrypted = Column(Text, nullable=False)
    extended_token_encrypted = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, nullable=False, index=True)
    issued_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    products = Column(String(100), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
