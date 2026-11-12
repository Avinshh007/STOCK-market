"""
Pydantic schemas for Technical Indicators and Market Structure Analytics.
"""

from typing import Dict, List, Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class IndicatorPointSchema(BaseModel):
    """Timestamped indicator value snapshot."""

    timestamp: datetime
    close: float
    ema_9: Optional[float] = None
    ema_20: Optional[float] = None
    ema_50: Optional[float] = None
    ema_200: Optional[float] = None
    sma_20: Optional[float] = None
    sma_50: Optional[float] = None
    sma_200: Optional[float] = None
    rsi_14: Optional[float] = None
    macd: Optional[float] = None
    macd_signal: Optional[float] = None
    macd_hist: Optional[float] = None
    roc_14: Optional[float] = None
    atr_14: Optional[float] = None
    bb_upper: Optional[float] = None
    bb_middle: Optional[float] = None
    bb_lower: Optional[float] = None
    bb_percent_b: Optional[float] = None
    bb_bandwidth: Optional[float] = None
    hv_20: Optional[float] = None
    vwap: Optional[float] = None
    volume_sma_20: Optional[float] = None
    rvol: Optional[float] = None
    supertrend: Optional[float] = None
    supertrend_direction: Optional[float] = None


class IndicatorsQueryResponse(BaseModel):
    """Response containing calculated technical indicators."""

    instrument_key: str
    timeframe: str
    candles_count: int
    is_simulated: bool = True
    label: str = Field(
        "SIMULATED TEST DATA - NOT REAL MARKET PRICES",
        examples=["SIMULATED TEST DATA - NOT REAL MARKET PRICES"],
    )
    latest_indicators: Dict[str, Any]
    series: List[IndicatorPointSchema]


class PivotsResponse(BaseModel):
    """Daily Floor Trader and Fibonacci Pivot levels."""

    instrument_key: str
    timeframe: str = "1d"
    is_simulated: bool = True
    pdh: Optional[float] = None
    pdl: Optional[float] = None
    pdc: Optional[float] = None
    pivot: Optional[float] = None
    r1: Optional[float] = None
    s1: Optional[float] = None
    r2: Optional[float] = None
    s2: Optional[float] = None
    r3: Optional[float] = None
    s3: Optional[float] = None
    fib_r1: Optional[float] = None
    fib_s1: Optional[float] = None
    fib_r2: Optional[float] = None
    fib_s2: Optional[float] = None
    fib_r3: Optional[float] = None
    fib_s3: Optional[float] = None


class SupportResistanceZone(BaseModel):
    """Consolidated support or resistance level zone."""

    level_type: str  # SUPPORT or RESISTANCE
    price: float
    touch_count: int
    first_touch: datetime
    last_touch: datetime
    strength: float


class SwingPoint(BaseModel):
    """Individual confirmed swing high or low."""

    price: float
    timestamp: datetime
    confirmed_at: datetime
    type: str  # SWING_HIGH or SWING_LOW


class SupportResistanceResponse(BaseModel):
    """Support and resistance clusters derived from confirmed swing points."""

    instrument_key: str
    timeframe: str
    is_simulated: bool = True
    supports: List[SupportResistanceZone]
    resistances: List[SupportResistanceZone]
    recent_swings: List[SwingPoint]


class CandlePatternItem(BaseModel):
    """Individual detected candlestick pattern."""

    pattern_name: str
    direction: str  # BULLISH, BEARISH, NEUTRAL
    timestamp: datetime
    confirmed_at: datetime
    price: float
    confidence: float
    details: str


class CandlePatternsResponse(BaseModel):
    """List of detected candlestick patterns."""

    instrument_key: str
    timeframe: str
    is_simulated: bool = True
    total_patterns: int
    patterns: List[CandlePatternItem]


class TrendClassificationResponse(BaseModel):
    """Multi-factor trend classification."""

    instrument_key: str
    timeframe: str
    is_simulated: bool = True
    trend: str  # BULLISH, BEARISH, SIDEWAYS
    conviction: float
    score: int
    reasons: List[str]
    current_price: Optional[float] = None
    ema_20: Optional[float] = None
    ema_50: Optional[float] = None
    rsi_14: Optional[float] = None


class MarketStructureOverviewResponse(BaseModel):
    """Comprehensive market structure diagnostic report."""

    instrument_key: str
    timeframe: str
    is_simulated: bool = True
    label: str = "SIMULATED TEST DATA - NOT REAL MARKET PRICES"
    previous_day: Dict[str, Optional[float]]
    previous_week: Dict[str, Optional[float]]
    opening_range: Dict[str, Optional[float]]
    gap: Dict[str, Any]
    trend: TrendClassificationResponse
    pivots: PivotsResponse
    key_supports: List[SupportResistanceZone]
    key_resistances: List[SupportResistanceZone]
    recent_patterns: List[CandlePatternItem]
