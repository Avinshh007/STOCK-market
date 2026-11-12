"""
System-level ORM models for module health, system monitoring, and audit logging.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Text
from backend.app.core.database import Base


class ModuleStatus(Base):
    """Tracks initialization, health, and status of all 22 system modules."""

    __tablename__ = "module_statuses"

    id = Column(Integer, primary_key=True, index=True)
    module_number = Column(Integer, unique=True, nullable=False, index=True)
    module_name = Column(String(100), unique=True, nullable=False, index=True)
    category = Column(String(50), nullable=False)  # Core, Intelligence, Analytics, Execution, System
    is_enabled = Column(Boolean, default=True, nullable=False)
    status = Column(String(50), default="ready", nullable=False)  # ready, operational, degraded, offline
    version = Column(String(20), default="1.0.0", nullable=False)
    description = Column(String(255), nullable=True)
    last_heartbeat = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    details = Column(Text, nullable=True)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class SystemAuditLog(Base):
    """System-level event and audit trail."""

    __tablename__ = "system_audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    event_type = Column(String(50), nullable=False, index=True)  # STARTUP, SHUTDOWN, HEALTH_CHECK, ERROR
    source = Column(String(100), nullable=False)
    message = Column(Text, nullable=False)
    level = Column(String(20), default="INFO", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
