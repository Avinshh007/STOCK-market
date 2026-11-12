"""
ORM models for Real-Time Alerting, Trade Opportunity Notifications & Lifecycle (Module 15).
Stores configurable alert rules, detected alert events, state transitions,
and notification delivery records with complete audit immutability.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Float,
    Text,
    Index,
)
from backend.app.core.database import Base


class AlertRule(Base):
    """
    Configurable detection rule template.
    Defines trigger parameters, target symbol, severity, and cooldown.
    """

    __tablename__ = "alert_rules"

    id = Column(Integer, primary_key=True, index=True)
    rule_name = Column(String(100), unique=True, nullable=False, index=True)
    symbol = Column(String(50), nullable=True, index=True)  # Null indicates rule applies to all symbols
    category = Column(String(50), nullable=False, index=True)  # MARKET_BIAS, TECHNICAL, MARKET_STRUCTURE, OPTIONS, NEWS_EVENT, OPPORTUNITY
    trigger_type = Column(String(50), nullable=False, index=True)
    description = Column(String(255), nullable=True)
    threshold_parameters_json = Column(Text, default="{}", nullable=False)
    severity = Column(String(20), default="MEDIUM", nullable=False)  # LOW, MEDIUM, HIGH, CRITICAL
    is_enabled = Column(Boolean, default=True, nullable=False)
    cooldown_minutes = Column(Integer, default=15, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class AlertEvent(Base):
    """
    Recorded point-in-time alert or qualified opportunity instance.
    Maintains complete provenance, indicators, supporting evidence, and lifecycle state.
    """

    __tablename__ = "alert_events"

    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(String(50), unique=True, nullable=False, index=True)
    rule_id = Column(Integer, nullable=True, index=True)
    fingerprint = Column(String(64), nullable=False, index=True)
    symbol = Column(String(50), nullable=False, index=True)
    category = Column(String(50), nullable=False, index=True)
    trigger_type = Column(String(50), nullable=False, index=True)
    direction = Column(String(20), nullable=True)  # BULLISH, BEARISH, NEUTRAL
    severity = Column(String(20), default="MEDIUM", nullable=False)
    state = Column(String(30), default="DETECTED", nullable=False, index=True)  # DETECTED, PENDING_CONFIRMATION, CONFIRMED_ALERT, ACKNOWLEDGED, SNOOZED, INVALIDATED, RESOLVED, EXPIRED
    trigger_description = Column(Text, nullable=False)
    reference_price = Column(Float, nullable=False)
    market_timestamp = Column(DateTime, nullable=False)
    detection_timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    indicator_values_json = Column(Text, default="{}", nullable=False)
    supporting_evidence_json = Column(Text, default="[]", nullable=False)
    invalidation_condition = Column(Text, nullable=True)
    confidence_label = Column(String(30), default="MODERATE_CONVICTION", nullable=False)
    data_provenance = Column(String(20), default="SIMULATED", nullable=False)
    is_simulated = Column(Boolean, default=True, nullable=False)
    snoozed_until = Column(DateTime, nullable=True)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("idx_alert_fingerprint_state", "fingerprint", "state"),
        Index("idx_alert_symbol_cat", "symbol", "category"),
    )


class AlertLifecycleLog(Base):
    """
    Immutable audit trail tracking state transitions of an AlertEvent.
    """

    __tablename__ = "alert_lifecycle_logs"

    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(String(50), nullable=False, index=True)
    from_state = Column(String(30), nullable=False)
    to_state = Column(String(30), nullable=False)
    reason = Column(Text, nullable=False)
    operator = Column(String(50), default="SYSTEM", nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class NotificationDeliveryLog(Base):
    """
    Persistent log of notification deliveries across UI, system logs, and extensible providers.
    """

    __tablename__ = "notification_delivery_logs"

    id = Column(Integer, primary_key=True, index=True)
    alert_id = Column(String(50), nullable=False, index=True)
    channel = Column(String(30), nullable=False)  # IN_APP, CONSOLE_LOG, SYSTEM_LOG, PUSH_SIMULATED
    recipient = Column(String(100), default="ALL_OPERATORS", nullable=False)
    status = Column(String(20), default="DELIVERED", nullable=False)  # DELIVERED, RETRYING, FAILED
    attempts = Column(Integer, default=1, nullable=False)
    payload_preview = Column(Text, nullable=False)
    error_message = Column(Text, nullable=True)
    delivered_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class SchedulerProcessLock(Base):
    """
    Database-backed distributed lock for background alert evaluations.
    Guarantees only one worker process can execute scheduled market scans,
    preventing duplicate execution across multiple processes/workers.
    """

    __tablename__ = "scheduler_process_locks"

    lock_name = Column(String(50), primary_key=True)
    holder_id = Column(String(100), nullable=False)
    acquired_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    expires_at = Column(DateTime, nullable=False)
    heartbeat_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

