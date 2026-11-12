"""
Pydantic schemas for Global Market Instruments, Snapshots, Institutional Flows (FII/DII),
Global Cue Analysis, and Provider Telemetry.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime, date
from pydantic import BaseModel, Field, ConfigDict


class GlobalInstrumentSchema(BaseModel):
    """Configuration and metadata for a global market instrument."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    display_name: str
    category: str  # US_EQUITY, COMMODITY, CURRENCY, VOLATILITY, INDEX_DERIVATIVE
    exchange: Optional[str] = None
    currency: str = "USD"
    provider_name: Optional[str] = None
    is_enabled: bool = True
    is_simulated: bool = False
    license_required: bool = False
    license_notes: Optional[str] = None


class GlobalInstrumentListResponse(BaseModel):
    """List of all registered global instruments."""

    total_instruments: int
    instruments: List[GlobalInstrumentSchema]
    timestamp: datetime


class GlobalSnapshotSchema(BaseModel):
    """Single point-in-time quote and percentage change for an instrument."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    price: float
    previous_close: float
    change: float
    change_pct: float
    market_timestamp: datetime
    retrieval_timestamp: datetime
    freshness: str = "FRESH"  # FRESH, STALE, DELAYED
    data_source: str
    is_simulated: bool = False


class GlobalSnapshotListResponse(BaseModel):
    """Paginated list of global market snapshots."""

    total_snapshots: int
    page: int
    page_size: int
    snapshots: List[GlobalSnapshotSchema]
    timestamp: datetime


class GlobalMarketSummaryItem(BaseModel):
    """Dashboard-ready metric card item for a specific asset."""

    symbol: str
    display_name: str
    category: str
    price: Optional[float] = None
    change: Optional[float] = None
    change_pct: Optional[float] = None
    freshness: str = "FRESH"
    data_source: str
    is_simulated: bool = False
    status_label: str  # e.g., "OPERATIONAL", "LICENSE_REQUIRED", "STALE"
    market_timestamp: Optional[datetime] = None


class GlobalMarketSummaryResponse(BaseModel):
    """Grouped global market overview across all major asset classes."""

    us_indices: List[GlobalMarketSummaryItem]
    commodities: List[GlobalMarketSummaryItem]
    currencies: List[GlobalMarketSummaryItem]
    volatility: List[GlobalMarketSummaryItem]
    gift_nifty: Optional[GlobalMarketSummaryItem] = None
    generated_at: datetime
    disclaimer: str = "Global market data aggregated from permitted feeds and test stubs; GIFT Nifty requires licensed exchange access."


class InstitutionalFlowSchema(BaseModel):
    """Daily cash or derivative institutional investment flow figures."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    trading_date: date
    fii_buy_value: float = Field(..., description="FII gross purchase value in ₹ Crores")
    fii_sell_value: float = Field(..., description="FII gross sale value in ₹ Crores")
    fii_net_value: float = Field(..., description="FII net flow value in ₹ Crores")
    dii_buy_value: float = Field(..., description="DII gross purchase value in ₹ Crores")
    dii_sell_value: float = Field(..., description="DII gross sale value in ₹ Crores")
    dii_net_value: float = Field(..., description="DII net flow value in ₹ Crores")
    combined_net_value: float = Field(..., description="Combined FII + DII net flow in ₹ Crores")
    market_segment: str = "CASH"
    publication_timestamp: datetime
    retrieval_timestamp: datetime
    source_name: str
    is_simulated: bool = False
    notes: Optional[str] = None


class FlowsListResponse(BaseModel):
    """Paginated historical institutional flow records."""

    total_records: int
    page: int
    page_size: int
    flows: List[InstitutionalFlowSchema]
    timestamp: datetime


class FlowSummaryResponse(BaseModel):
    """Multi-day cumulative institutional flow analysis and trend detection."""

    latest_trading_date: Optional[date] = None
    latest_fii_net: float = 0.0
    latest_dii_net: float = 0.0
    latest_combined_net: float = 0.0

    # Cumulative Net Totals (in ₹ Crores)
    cum_5d_fii_net: float = 0.0
    cum_5d_dii_net: float = 0.0
    cum_5d_combined_net: float = 0.0

    cum_10d_fii_net: float = 0.0
    cum_10d_dii_net: float = 0.0
    cum_10d_combined_net: float = 0.0

    cum_20d_fii_net: float = 0.0
    cum_20d_dii_net: float = 0.0
    cum_20d_combined_net: float = 0.0

    # Trend and Divergence Analysis
    fii_trend: str  # HEAVY_BUYING, MODERATE_BUYING, NEUTRAL, MODERATE_SELLING, HEAVY_SELLING
    dii_trend: str
    flow_divergence: str  # e.g., "DIVERGENT: FII selling absorbed by domestic institutional buying"
    market_segment: str = "CASH"
    is_simulated: bool = False
    disclaimer: str = "Institutional cash figures reflect official EOD exchange disclosures; not real-time intraday execution."
    timestamp: datetime


class GlobalCueResponse(BaseModel):
    """Multi-factor global risk assessment and Indian market external bias."""

    risk_environment: str  # RISK_ON, RISK_OFF, MIXED
    external_bias: str  # POSITIVE, NEGATIVE, MIXED, INSUFFICIENT_DATA
    confidence_score: float = Field(..., description="Heuristic conviction score (0.0 to 1.0); not an empirical probability")
    supporting_observations: List[str]
    conflicting_observations: List[str]
    stale_warnings: List[str]
    asset_biases: Dict[str, str]
    is_simulated: bool = False
    disclaimer: str = (
        "Global cue analysis provides explainable heuristic contextual synthesis of external drivers. "
        "It does not constitute causal market guarantees or directional trade recommendations."
    )
    timestamp: datetime


class GlobalSystemStatusResponse(BaseModel):
    """Status and operational audit across Global Cues (Module 10) and FII/DII (Module 11)."""

    module_10_status: str = "operational"
    module_11_status: str = "operational"
    total_instruments: int = 9
    active_providers_count: int
    last_sync_timestamp: Optional[datetime] = None
    freshness_verdict: str  # FRESH, DEGRADED, STALE
    gift_nifty_licensed: bool = False
    gift_nifty_status: str = "LICENSE_REQUIRED"
    timestamp: datetime


class GlobalSyncResponse(BaseModel):
    """Telemetry response after triggering global data and institutional flow sync."""

    status: str  # SUCCESS, PARTIAL, ERROR
    providers_synced: int
    instruments_updated: int
    flows_updated: int
    errors: List[str] = []
    timestamp: datetime


class GlobalSyncLogSchema(BaseModel):
    """Audit log item for a single global data provider sync run."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    provider_name: str
    sync_timestamp: datetime
    status: str
    http_status: Optional[int] = None
    items_fetched: int
    items_stored: int
    duration_ms: Optional[float] = None
    error_message: Optional[str] = None


class GlobalSyncLogsListResponse(BaseModel):
    """Paginated list of global sync logs."""

    total_logs: int
    logs: List[GlobalSyncLogSchema]
    timestamp: datetime
