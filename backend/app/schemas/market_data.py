"""
Pydantic schemas for Market Data (historical candles, simulated live feeds, and data quality).
Enforces simulation labels across all request and response structures.
"""

from typing import Dict, List, Optional
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class CandleSchema(BaseModel):
    """Schema for an individual OHLCV candle."""

    model_config = ConfigDict(from_attributes=True)

    instrument_key: str = Field(..., examples=["NSE_INDEX|Nifty 50"])
    timeframe: str = Field(..., examples=["1m"])
    timestamp: datetime
    open: float = Field(..., examples=[24500.50])
    high: float = Field(..., examples=[24530.00])
    low: float = Field(..., examples=[24480.25])
    close: float = Field(..., examples=[24515.10])
    volume: float = Field(0.0, examples=[150240.0])
    open_interest: Optional[float] = None
    is_simulated: bool = Field(True, examples=[True])
    source: str = Field("SIMULATED_FEED", examples=["SIMULATED_FEED"])


class CandlesQueryResponse(BaseModel):
    """Paginated response containing OHLCV candle series."""

    instrument_key: str
    timeframe: str
    total_candles: int
    page: int
    page_size: int
    total_pages: int
    is_simulated: bool
    label: str = Field(
        "SIMULATED TEST DATA - NOT REAL MARKET PRICES",
        examples=["SIMULATED TEST DATA - NOT REAL MARKET PRICES"],
    )
    candles: List[CandleSchema]


class LatestQuoteSchema(BaseModel):
    """Real-time / simulated tick and latest quote snapshot."""

    instrument_key: str = Field(..., examples=["NSE_INDEX|Nifty 50"])
    tradingsymbol: str = Field(..., examples=["NIFTY"])
    last_price: float = Field(..., examples=[24515.10])
    change: float = Field(0.0, examples=[15.10])
    change_percent: float = Field(0.0, examples=[0.06])
    open: float = Field(..., examples=[24500.0])
    high: float = Field(..., examples=[24535.0])
    low: float = Field(..., examples=[24475.0])
    close: float = Field(..., examples=[24500.0])
    volume: float = Field(0.0, examples=[1250000.0])
    timestamp: datetime
    is_simulated: bool = Field(True, examples=[True])
    source: str = Field("SIMULATED_FEED", examples=["SIMULATED_FEED"])


class MarketFeedStatusResponse(BaseModel):
    """Status telemetry for the live/simulated market data feed."""

    model_config = ConfigDict(from_attributes=True)

    is_simulating: bool = Field(..., examples=[True])
    connection_status: str = Field(..., examples=["connected"])
    active_instruments: List[str]
    last_tick_at: Optional[datetime] = None
    error_count: int = Field(0, examples=[0])
    last_error: Optional[str] = None
    is_stale: bool = Field(False, examples=[False])
    stale_seconds: float = Field(0.0, examples=[1.2])
    feed_provider: str = Field("SimulatedWebSocketFeedProvider", examples=["SimulatedWebSocketFeedProvider"])
    is_simulated: bool = Field(True, examples=[True])


class DataQualityLogSchema(BaseModel):
    """Schema for data quality anomaly records."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    instrument_key: str
    timeframe: Optional[str] = None
    timestamp: Optional[datetime] = None
    anomaly_type: str
    severity: str
    details: str
    action_taken: str
    created_at: datetime


class DataQualitySummaryResponse(BaseModel):
    """Summary of data quality checks, anomaly breakdown, and audit records."""

    total_anomalies: int = Field(..., examples=[0])
    anomalies_by_type: Dict[str, int]
    freshness_status: str = Field(..., examples=["HEALTHY"])
    is_feed_stale: bool = Field(..., examples=[False])
    recent_logs: List[DataQualityLogSchema]


class SimulationControlResponse(BaseModel):
    """Response returned upon starting or stopping market data simulation."""

    success: bool = Field(..., examples=[True])
    message: str = Field(..., examples=["Simulated market feed started successfully"])
    is_simulating: bool
    connection_status: str
