"""
ORM models for Options Analytics & Derivative Intelligence.
Stores option contracts, chain snapshots, strike-level OI history, Greeks, and aggregate analytics.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    DateTime,
    Boolean,
    Index,
    ForeignKey,
    Text,
)
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


class OptionContract(Base):
    """Catalog of options contracts for supported underlyings."""

    __tablename__ = "option_contracts"

    id = Column(Integer, primary_key=True, index=True)
    instrument_key = Column(String(100), unique=True, nullable=False, index=True)
    underlying_key = Column(String(100), nullable=False, index=True)
    underlying_symbol = Column(String(50), nullable=False, index=True)
    expiry = Column(DateTime, nullable=False, index=True)
    strike = Column(Float, nullable=False, index=True)
    option_type = Column(String(10), nullable=False, index=True)  # 'CE' or 'PE'
    lot_size = Column(Integer, default=25, nullable=False)
    tick_size = Column(Float, default=0.05, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_opt_contracts_search", "underlying_key", "expiry", "strike", "option_type"),
    )


class OptionChainSnapshot(Base):
    """Header record for an option-chain point-in-time snapshot."""

    __tablename__ = "option_chain_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    snapshot_id = Column(String(64), unique=True, nullable=False, index=True)
    underlying_key = Column(String(100), nullable=False, index=True)
    underlying_symbol = Column(String(50), nullable=False, index=True)
    underlying_price = Column(Float, nullable=False)
    expiry = Column(DateTime, nullable=False, index=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    total_call_oi = Column(Integer, default=0, nullable=False)
    total_put_oi = Column(Integer, default=0, nullable=False)
    total_call_vol = Column(Integer, default=0, nullable=False)
    total_put_vol = Column(Integer, default=0, nullable=False)

    pcr_oi = Column(Float, nullable=True)
    pcr_volume = Column(Float, nullable=True)
    max_pain = Column(Float, nullable=True)
    atm_strike = Column(Float, nullable=True)

    is_simulated = Column(Boolean, default=True, nullable=False)
    source = Column(String(50), default="SIMULATED_OPTIONS_ENGINE", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Relationships
    oi_records = relationship("OptionOIHistory", back_populates="snapshot", cascade="all, delete-orphan")
    greeks_records = relationship("OptionGreek", back_populates="snapshot", cascade="all, delete-orphan")

    __table_args__ = (
        Index("ix_opt_snapshots_query", "underlying_key", "expiry", "timestamp"),
    )


class OptionOIHistory(Base):
    """Detailed strike-level contract pricing, OI, volume, and buildup classification."""

    __tablename__ = "option_oi_history"

    id = Column(Integer, primary_key=True, index=True)
    snapshot_id = Column(String(64), ForeignKey("option_chain_snapshots.snapshot_id"), nullable=False, index=True)
    contract_key = Column(String(100), nullable=False, index=True)
    strike = Column(Float, nullable=False, index=True)
    option_type = Column(String(10), nullable=False, index=True)  # 'CE' or 'PE'

    ltp = Column(Float, nullable=False)
    open_interest = Column(Integer, default=0, nullable=False)
    change_oi = Column(Integer, default=0, nullable=False)
    volume = Column(Integer, default=0, nullable=False)
    iv = Column(Float, nullable=True)
    bid_price = Column(Float, nullable=True)
    ask_price = Column(Float, nullable=True)
    buildup = Column(String(30), default="NEUTRAL", nullable=False)  # LONG_BUILDUP, SHORT_BUILDUP, etc.

    snapshot = relationship("OptionChainSnapshot", back_populates="oi_records")

    __table_args__ = (
        Index("ix_opt_oi_lookup", "snapshot_id", "strike", "option_type"),
    )


class OptionGreek(Base):
    """Option Greek values calculated using Black-Scholes."""

    __tablename__ = "option_greeks"

    id = Column(Integer, primary_key=True, index=True)
    snapshot_id = Column(String(64), ForeignKey("option_chain_snapshots.snapshot_id"), nullable=False, index=True)
    contract_key = Column(String(100), nullable=False, index=True)
    strike = Column(Float, nullable=False, index=True)
    option_type = Column(String(10), nullable=False, index=True)

    delta = Column(Float, nullable=False)
    gamma = Column(Float, nullable=False)
    theta = Column(Float, nullable=False)  # Per calendar day
    vega = Column(Float, nullable=False)   # Per 1% vol change
    rho = Column(Float, nullable=False)    # Per 1% rate change
    iv = Column(Float, nullable=False)
    theoretical_price = Column(Float, nullable=False)

    snapshot = relationship("OptionChainSnapshot", back_populates="greeks_records")

    __table_args__ = (
        Index("ix_opt_greeks_lookup", "snapshot_id", "strike", "option_type"),
    )


class OptionsAnalyticsSnapshot(Base):
    """Aggregate analytics summary for an underlying across expiries."""

    __tablename__ = "options_analytics_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    underlying_key = Column(String(100), nullable=False, index=True)
    underlying_symbol = Column(String(50), nullable=False, index=True)
    expiry = Column(DateTime, nullable=False, index=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    atm_strike = Column(Float, nullable=False)
    max_pain = Column(Float, nullable=False)
    pcr_oi = Column(Float, nullable=False)
    pcr_volume = Column(Float, nullable=False)

    call_wall_strike = Column(Float, nullable=False)
    call_wall_oi = Column(Integer, nullable=False)
    put_wall_strike = Column(Float, nullable=False)
    put_wall_oi = Column(Integer, nullable=False)

    atm_iv = Column(Float, nullable=True)
    iv_skew = Column(Float, nullable=True)
    iv_percentile = Column(Float, nullable=True)
    is_simulated = Column(Boolean, default=True, nullable=False)

    __table_args__ = (
        Index("ix_opt_analytics_summary", "underlying_key", "expiry", "timestamp"),
    )
