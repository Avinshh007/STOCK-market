"""
ORM models for the Instrument Master.
Stores equities, indices, futures, and options with comprehensive search indexes.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, Index
from backend.app.core.database import Base


class Instrument(Base):
    """Normalized master record for tradable instruments."""

    __tablename__ = "instruments"

    id = Column(Integer, primary_key=True, index=True)
    instrument_key = Column(String(100), unique=True, nullable=False, index=True)
    exchange_token = Column(String(50), nullable=True, index=True)
    tradingsymbol = Column(String(100), nullable=False, index=True)
    name = Column(String(255), nullable=True, index=True)
    exchange = Column(String(20), nullable=False, index=True)  # NSE, BSE, MCX
    segment = Column(String(30), nullable=False, index=True)   # NSE_EQ, NSE_FO, etc.
    instrument_type = Column(String(30), nullable=False, index=True)  # EQ, FUTIDX, OPTIDX, OPTSTK, etc.
    asset_type = Column(String(30), nullable=False, index=True)       # STOCK, INDEX, FUTURE, OPTION
    expiry = Column(DateTime, nullable=True, index=True)
    strike = Column(Float, nullable=True, index=True)
    tick_size = Column(Float, default=0.05, nullable=False)
    lot_size = Column(Integer, default=1, nullable=False)
    freeze_quantity = Column(Integer, nullable=True)
    underlying_key = Column(String(100), nullable=True, index=True)
    underlying_symbol = Column(String(100), nullable=True, index=True)
    last_price = Column(Float, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_instruments_search", "tradingsymbol", "exchange", "asset_type"),
        Index("ix_instruments_expiry_strike", "underlying_symbol", "expiry", "strike"),
    )


class InstrumentSyncMeta(Base):
    """Tracks metadata and telemetry for instrument master synchronization."""

    __tablename__ = "instrument_sync_meta"

    id = Column(Integer, primary_key=True, index=True)
    last_refreshed_at = Column(DateTime, nullable=True)
    status = Column(String(50), default="idle", nullable=False)  # idle, running, completed, failed
    total_instruments = Column(Integer, default=0, nullable=False)
    stocks_count = Column(Integer, default=0, nullable=False)
    indices_count = Column(Integer, default=0, nullable=False)
    futures_count = Column(Integer, default=0, nullable=False)
    options_count = Column(Integer, default=0, nullable=False)
    source_url = Column(String(500), nullable=True)
    error_message = Column(Text, nullable=True)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
