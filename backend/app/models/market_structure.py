"""
ORM database models for Market Structure levels, detected swing points,
and candlestick patterns.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Float, DateTime, Text, Index
from backend.app.core.database import Base


class MarketStructureLevel(Base):
    """
    Stores detected market structure reference points:
    - Swing Highs and Lows
    - Support and Resistance zones
    - Previous Day / Week Highs and Lows
    - Daily Pivot Points
    """

    __tablename__ = "market_structure_levels"

    id = Column(Integer, primary_key=True, index=True)
    instrument_key = Column(String(100), nullable=False, index=True)
    timeframe = Column(String(10), nullable=False, index=True)
    level_type = Column(
        String(50), nullable=False, index=True
    )  # SWING_HIGH, SWING_LOW, SUPPORT, RESISTANCE, PDH, PDL, PWH, PWL, PIVOT_P, PIVOT_R1, etc.
    price = Column(Float, nullable=False)
    timestamp = Column(DateTime, nullable=False, index=True)  # Bar timestamp where level occurred
    confirmed_at = Column(DateTime, nullable=False)          # Timestamp when confirmation candle closed (no look-ahead)
    strength = Column(Float, default=1.0)                     # Touch count or strength score
    details = Column(Text, nullable=True)                     # Calculation metadata
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_structure_lookup", "instrument_key", "timeframe", "level_type"),
    )


class DetectedCandlePattern(Base):
    """
    Stores detected candlestick patterns with strict confirmation timestamps.
    """

    __tablename__ = "detected_candle_patterns"

    id = Column(Integer, primary_key=True, index=True)
    instrument_key = Column(String(100), nullable=False, index=True)
    timeframe = Column(String(10), nullable=False, index=True)
    pattern_name = Column(String(100), nullable=False, index=True)  # DOJI, HAMMER, BULLISH_ENGULFING, etc.
    direction = Column(String(20), nullable=False)                  # BULLISH, BEARISH, NEUTRAL
    timestamp = Column(DateTime, nullable=False, index=True)        # Bar timestamp where pattern formed
    confirmed_at = Column(DateTime, nullable=False)                 # Close timestamp confirming pattern
    price = Column(Float, nullable=False)                           # Close price of pattern candle
    confidence = Column(Float, default=0.8)                         # Pattern strength / confidence score
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_pattern_lookup", "instrument_key", "timeframe", "pattern_name"),
    )
