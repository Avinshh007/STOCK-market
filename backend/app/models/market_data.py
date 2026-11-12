"""
ORM database models for historical candle data, simulated live market feeds,
and data quality audit logs.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Float,
    Boolean,
    DateTime,
    Text,
    Index,
    UniqueConstraint,
)
from backend.app.core.database import Base


class MarketCandle(Base):
    """
    Standardized multi-timeframe OHLCV candle storage.
    Supports 1m, 5m, 15m, 30m, 1h, and 1d timeframes.
    Enforces strict simulation labelling to guarantee financial data integrity.
    """

    __tablename__ = "market_candles"

    id = Column(Integer, primary_key=True, index=True)
    instrument_key = Column(String(100), nullable=False, index=True)
    timeframe = Column(String(10), nullable=False, index=True)  # 1m, 5m, 15m, 30m, 1h, 1d
    timestamp = Column(DateTime, nullable=False, index=True)
    open = Column(Float, nullable=False)
    high = Column(Float, nullable=False)
    low = Column(Float, nullable=False)
    close = Column(Float, nullable=False)
    volume = Column(Float, default=0.0, nullable=False)
    open_interest = Column(Float, nullable=True)
    is_simulated = Column(Boolean, default=True, nullable=False, index=True)
    source = Column(String(50), default="SIMULATED_FEED", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        UniqueConstraint("instrument_key", "timeframe", "timestamp", name="uq_candle_key_tf_ts"),
        Index("ix_candle_query", "instrument_key", "timeframe", "timestamp"),
    )


class DataQualityLog(Base):
    """
    Audit log tracking data anomalies, gaps, out-of-order ticks, and repairs.
    Ensures that no financial data is silently repaired or suppressed.
    """

    __tablename__ = "data_quality_logs"

    id = Column(Integer, primary_key=True, index=True)
    instrument_key = Column(String(100), nullable=False, index=True)
    timeframe = Column(String(10), nullable=True)
    timestamp = Column(DateTime, nullable=True)
    anomaly_type = Column(
        String(50), nullable=False, index=True
    )  # INVALID_OHLC, DUPLICATE_TIMESTAMP, MISSING_CANDLE_GAP, OUT_OF_ORDER, STALE_FEED
    severity = Column(String(20), default="WARNING", nullable=False)  # INFO, WARNING, ERROR, CRITICAL
    details = Column(Text, nullable=False)
    action_taken = Column(String(100), default="FLAGGED", nullable=False)  # REJECTED, LOGGED, FLAGGED, REPAIRED
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)


class MarketFeedState(Base):
    """Tracks state and health of the live/simulated market feed provider."""

    __tablename__ = "market_feed_states"

    id = Column(Integer, primary_key=True, index=True)
    feed_name = Column(String(50), default="SIMULATED_WEBSOCKET", nullable=False, unique=True)
    is_simulating = Column(Boolean, default=False, nullable=False)
    connection_status = Column(
        String(50), default="disconnected", nullable=False
    )  # connected, disconnected, reconnecting, error
    active_instruments = Column(Text, default="[]", nullable=False)
    last_tick_at = Column(DateTime, nullable=True)
    error_count = Column(Integer, default=0, nullable=False)
    last_error = Column(Text, nullable=True)
    stale_threshold_seconds = Column(Integer, default=10, nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
