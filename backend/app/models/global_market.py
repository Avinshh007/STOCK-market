"""
ORM models for Global Market Instruments, Snapshots, Institutional Flows (FII/DII),
Global Cue Snapshots, and Synchronization Telemetry Logs.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Date,
    Float,
    Text,
    Index,
    ForeignKey,
    UniqueConstraint,
)
from backend.app.core.database import Base


class GlobalMarketInstrument(Base):
    """Registry of monitored international equity indices, commodities, currencies, and volatility gauges."""

    __tablename__ = "global_market_instruments"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(50), unique=True, nullable=False, index=True)  # e.g., SPX, IXIC, DJI, BRENT, WTI, GOLD, USDINR, INDIA_VIX, GIFT_NIFTY
    display_name = Column(String(100), nullable=False)
    category = Column(String(50), nullable=False, index=True)  # US_EQUITY, COMMODITY, CURRENCY, VOLATILITY, INDEX_DERIVATIVE
    exchange = Column(String(50), nullable=True)  # NYSE, NASDAQ, CBOE, ICE, NYMEX, NSE, NSE_IX
    currency = Column(String(10), default="USD", nullable=False)
    provider_name = Column(String(100), nullable=True)
    is_enabled = Column(Boolean, default=True, nullable=False)
    is_simulated = Column(Boolean, default=False, nullable=False)
    license_required = Column(Boolean, default=False, nullable=False)
    license_notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )


class GlobalMarketSnapshot(Base):
    """Point-in-time quote and momentum metrics for a global instrument."""

    __tablename__ = "global_market_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    instrument_id = Column(Integer, ForeignKey("global_market_instruments.id", ondelete="CASCADE"), nullable=True, index=True)
    symbol = Column(String(50), nullable=False, index=True)
    price = Column(Float, nullable=False)
    previous_close = Column(Float, nullable=False)
    change = Column(Float, nullable=False)
    change_pct = Column(Float, nullable=False)
    market_timestamp = Column(DateTime, nullable=False, index=True)
    retrieval_timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    freshness = Column(String(30), default="FRESH", nullable=False)  # FRESH, STALE, DELAYED
    data_source = Column(String(100), nullable=False, index=True)
    is_simulated = Column(Boolean, default=False, nullable=False)
    raw_metadata = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_global_snap_sym_time", "symbol", "market_timestamp"),
        Index("ix_global_snap_sym_src", "symbol", "data_source"),
        UniqueConstraint("symbol", "data_source", "market_timestamp", name="uq_global_snapshot_entry"),
    )


class InstitutionalFlow(Base):
    """Daily institutional investment figures (FII & DII cash segment and derivative flows)."""

    __tablename__ = "institutional_flows"

    id = Column(Integer, primary_key=True, index=True)
    trading_date = Column(Date, unique=True, nullable=False, index=True)
    fii_buy_value = Column(Float, default=0.0, nullable=False)  # in ₹ Crores
    fii_sell_value = Column(Float, default=0.0, nullable=False)
    fii_net_value = Column(Float, default=0.0, nullable=False)
    dii_buy_value = Column(Float, default=0.0, nullable=False)
    dii_sell_value = Column(Float, default=0.0, nullable=False)
    dii_net_value = Column(Float, default=0.0, nullable=False)
    combined_net_value = Column(Float, default=0.0, nullable=False)  # fii_net + dii_net
    market_segment = Column(String(30), default="CASH", nullable=False, index=True)  # CASH, DERIVATIVES
    publication_timestamp = Column(DateTime, nullable=False)
    retrieval_timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    source_name = Column(String(100), default="NSE_OFFICIAL", nullable=False)
    is_simulated = Column(Boolean, default=False, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_inst_flows_date_seg", "trading_date", "market_segment"),
    )


class GlobalCueSnapshot(Base):
    """Synthesized multi-asset external risk environment and directional bias assessment."""

    __tablename__ = "global_cue_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    snapshot_timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    risk_environment = Column(String(30), default="MIXED", nullable=False, index=True)  # RISK_ON, RISK_OFF, MIXED
    external_bias = Column(String(30), default="MIXED", nullable=False, index=True)  # POSITIVE, NEGATIVE, MIXED, INSUFFICIENT_DATA
    confidence_score = Column(Float, default=0.5, nullable=False)  # 0.0 to 1.0 (heuristic conviction score)
    supporting_observations = Column(Text, nullable=True)  # JSON-encoded array of rationale strings
    conflicting_observations = Column(Text, nullable=True)  # JSON-encoded array of conflicting evidence
    stale_warnings = Column(Text, nullable=True)  # JSON-encoded array of data freshness warnings
    us_market_bias = Column(String(30), default="NEUTRAL", nullable=False)
    crude_oil_bias = Column(String(30), default="NEUTRAL", nullable=False)
    currency_bias = Column(String(30), default="NEUTRAL", nullable=False)
    vix_bias = Column(String(30), default="NEUTRAL", nullable=False)
    fii_dii_bias = Column(String(30), default="NEUTRAL", nullable=False)
    gift_nifty_bias = Column(String(30), default="NEUTRAL", nullable=False)
    is_simulated = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class GlobalDataSyncLog(Base):
    """Audit log of individual global data provider sync attempts."""

    __tablename__ = "global_data_sync_logs"

    id = Column(Integer, primary_key=True, index=True)
    provider_name = Column(String(100), nullable=False, index=True)
    sync_timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    status = Column(String(30), nullable=False)  # SUCCESS, PARTIAL, ERROR, LICENSE_REQUIRED
    http_status = Column(Integer, nullable=True)
    items_fetched = Column(Integer, default=0, nullable=False)
    items_stored = Column(Integer, default=0, nullable=False)
    duration_ms = Column(Float, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_global_sync_prov_time", "provider_name", "sync_timestamp"),
    )
