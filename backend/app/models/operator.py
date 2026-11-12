"""
Operator Authentication & Session Models (Module 16 & System Security).
Provides secure local operator credential storage, salted password hashing,
and active session/token management for administrative authorization.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Index
from backend.app.core.database import Base


class OperatorUser(Base):
    """Local operator account for administrative access control."""

    __tablename__ = "operator_users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(50), unique=True, nullable=False, index=True)
    password_hash = Column(String(128), nullable=False)
    salt = Column(String(64), nullable=False)
    role = Column(String(30), default="OPERATOR", nullable=False)  # ADMIN, RISK_OFFICER, OPERATOR
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class OperatorSession(Base):
    """Active operator authorization session token."""

    __tablename__ = "operator_sessions"

    id = Column(Integer, primary_key=True, index=True)
    token = Column(String(64), unique=True, nullable=False, index=True)
    operator_id = Column(Integer, nullable=False, index=True)
    username = Column(String(50), nullable=False, index=True)
    role = Column(String(30), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    is_revoked = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("idx_op_token_revoked", "token", "is_revoked"),
    )
