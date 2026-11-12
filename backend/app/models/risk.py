"""
ORM models for Independent Risk Management & Safety Guardrails (Module 16).
Stores configurable risk profiles, pre-trade risk evaluations, daily limit usage,
safety control states, and immutable kill-switch trip logs.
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


class RiskProfile(Base):
    """
    Configurable risk parameters and safety constraints.
    Enforces risk per trade, daily loss caps, position limits, and trading hours.
    """

    __tablename__ = "risk_profiles"

    id = Column(Integer, primary_key=True, index=True)
    profile_name = Column(String(50), default="DEFAULT_CONSERVATIVE", unique=True, nullable=False, index=True)
    simulated_capital = Column(Float, default=100000.0, nullable=False)
    risk_per_trade_pct = Column(Float, default=0.5, nullable=False)  # 0.5% default max risk per trade
    max_daily_loss_pct = Column(Float, default=2.0, nullable=False)  # 2.0% default daily loss threshold
    max_open_positions = Column(Integer, default=3, nullable=False)
    min_reward_to_risk = Column(Float, default=1.50, nullable=False)
    max_consecutive_losses = Column(Integer, default=3, nullable=False)
    loss_cooldown_minutes = Column(Integer, default=60, nullable=False)
    max_position_exposure_pct = Column(Float, default=25.0, nullable=False)
    max_total_exposure_pct = Column(Float, default=75.0, nullable=False)
    max_spread_bps = Column(Float, default=10.0, nullable=False)
    min_daily_volume = Column(Integer, default=50000, nullable=False)
    permitted_hours_start_utc = Column(String(10), default="03:45", nullable=False)  # 09:15 IST
    permitted_hours_end_utc = Column(String(10), default="09:45", nullable=False)    # 15:15 IST
    event_blackout_minutes = Column(Integer, default=15, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class RiskAssessment(Base):
    """
    Immutable historical audit record of an independently evaluated hypothetical trade proposal.
    Records gate outcome (approved vs blocked reason), lot-sized quantities, and simulated costs.
    """

    __tablename__ = "risk_assessments"

    id = Column(Integer, primary_key=True, index=True)
    assessment_id = Column(String(50), unique=True, nullable=False, index=True)
    symbol = Column(String(50), nullable=False, index=True)
    market_segment = Column(String(50), default="NSE_EQUITY_INTRADAY", nullable=False)
    direction = Column(String(20), nullable=False)  # BUY, SELL
    proposed_entry_price = Column(Float, nullable=False)
    stop_loss_price = Column(Float, nullable=False)
    target_price = Column(Float, nullable=False)
    calculated_quantity = Column(Integer, nullable=False)
    lot_size = Column(Integer, default=1, nullable=False)
    max_monetary_loss = Column(Float, nullable=False)
    reward_to_risk_ratio = Column(Float, nullable=False)
    estimated_costs = Column(Float, default=0.0, nullable=False)
    estimated_slippage = Column(Float, default=0.0, nullable=False)
    current_simulated_exposure = Column(Float, default=0.0, nullable=False)
    remaining_daily_risk_allowance = Column(Float, default=0.0, nullable=False)
    gate_decision = Column(String(50), nullable=False, index=True)  # APPROVED_FOR_PAPER_REVIEW, REJECTED, BLOCKED_*
    rejection_reasons_json = Column(Text, default="[]", nullable=False)
    is_approved = Column(Boolean, default=False, nullable=False)
    data_provenance = Column(String(20), default="SIMULATED", nullable=False)
    is_simulated = Column(Boolean, default=True, nullable=False)
    assessed_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class RiskLimitUsage(Base):
    """
    Real-time tracking of daily simulated loss, open exposure, and consecutive losing runs.
    """

    __tablename__ = "risk_limit_usage"

    id = Column(Integer, primary_key=True, index=True)
    session_date = Column(String(10), unique=True, nullable=False, index=True)  # YYYY-MM-DD
    simulated_realized_pnl = Column(Float, default=0.0, nullable=False)
    simulated_unrealized_pnl = Column(Float, default=0.0, nullable=False)
    total_trades_count = Column(Integer, default=0, nullable=False)
    losing_trades_count = Column(Integer, default=0, nullable=False)
    consecutive_losses = Column(Integer, default=0, nullable=False)
    current_open_positions_count = Column(Integer, default=0, nullable=False)
    current_total_exposure = Column(Float, default=0.0, nullable=False)
    is_loss_limit_reached = Column(Boolean, default=False, nullable=False)
    is_lockout_active = Column(Boolean, default=False, nullable=False)
    lockout_until = Column(DateTime, nullable=True)
    last_loss_timestamp = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class SafetyControlState(Base):
    """
    Global safety flags, emergency kill switch status, and pause controls.
    """

    __tablename__ = "safety_control_state"

    id = Column(Integer, primary_key=True, index=True)
    is_kill_switch_active = Column(Boolean, default=False, nullable=False)
    pause_all_alerts = Column(Boolean, default=False, nullable=False)
    pause_opportunity_alerts = Column(Boolean, default=False, nullable=False)
    pause_risk_assessment = Column(Boolean, default=False, nullable=False)
    auto_lockout_active = Column(Boolean, default=False, nullable=False)
    last_tripped_at = Column(DateTime, nullable=True)
    tripped_by = Column(String(50), nullable=True)
    trip_reason = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class KillSwitchEvent(Base):
    """
    Immutable audit log recording engagement and deactivation of the emergency kill switch.
    """

    __tablename__ = "kill_switch_events"

    id = Column(Integer, primary_key=True, index=True)
    action = Column(String(20), nullable=False)  # ACTIVATED, RESUMED, AUTO_LOCKED
    operator = Column(String(50), default="OPERATOR", nullable=False)
    reason = Column(Text, nullable=False)
    active_safety_state_json = Column(Text, default="{}", nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
