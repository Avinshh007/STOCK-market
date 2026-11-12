"""
Pydantic schemas for Options Analytics, Greeks, Open Interest, and Max Pain.
"""

from typing import Dict, List, Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class OptionStrikeItemSchema(BaseModel):
    """Represents a single option contract (Call or Put) at a specific strike."""

    strike: float
    option_type: str  # 'CE' or 'PE'
    instrument_key: str
    ltp: float
    open_interest: int
    change_oi: int
    volume: int
    iv: Optional[float] = None
    bid_price: Optional[float] = None
    ask_price: Optional[float] = None
    buildup: str = "NEUTRAL"
    moneyness: str = "OTM"  # 'ITM', 'ATM', 'OTM'
    strike_distance: float
    strike_distance_pct: float

    # Greeks
    delta: Optional[float] = None
    gamma: Optional[float] = None
    theta: Optional[float] = None  # Per calendar day
    vega: Optional[float] = None   # Per 1% vol
    rho: Optional[float] = None    # Per 1% rate
    theoretical_price: Optional[float] = None

    model_config = ConfigDict(from_attributes=True)


class OptionChainRowSchema(BaseModel):
    """Matrix row displaying Call and Put contracts side-by-side for a strike."""

    strike: float
    is_atm: bool = False
    call: OptionStrikeItemSchema
    put: OptionStrikeItemSchema


class OptionChainResponse(BaseModel):
    """Full option-chain snapshot response."""

    underlying_key: str
    underlying_symbol: str
    underlying_price: float
    expiry: datetime
    days_to_expiry: float
    lot_size: int
    timestamp: datetime
    is_simulated: bool = True
    label: str = Field(
        "SIMULATED TEST DATA - NOT REAL MARKET PRICES",
        examples=["SIMULATED TEST DATA - NOT REAL MARKET PRICES"],
    )

    atm_strike: float
    max_pain: float
    pcr_oi: float
    pcr_volume: float
    total_call_oi: int
    total_put_oi: int
    total_call_volume: int
    total_put_volume: int

    call_wall_strike: float
    put_wall_strike: float

    chain: List[OptionChainRowSchema]


class GreeksTableResponse(BaseModel):
    """Greeks table response for selected expiry."""

    underlying_key: str
    underlying_symbol: str
    underlying_price: float
    expiry: datetime
    days_to_expiry: float
    is_simulated: bool = True
    label: str = "SIMULATED TEST DATA - NOT REAL MARKET PRICES"

    greeks: List[Dict[str, Any]]


class PCRResponse(BaseModel):
    """Put-Call Ratio analytics response."""

    underlying_key: str
    underlying_symbol: str
    expiry: datetime
    pcr_oi: float
    pcr_volume: float
    total_call_oi: int
    total_put_oi: int
    total_call_volume: int
    total_put_volume: int
    interpretation: str  # E.g. 'Oversold / Bullish Reversal Signal'
    pcr_trend: List[Dict[str, Any]] = []
    is_simulated: bool = True
    label: str = "SIMULATED TEST DATA - NOT REAL MARKET PRICES"


class MaxPainPayoutItem(BaseModel):
    """Payout projection for a single strike candidate."""

    strike: float
    call_loss: float
    put_loss: float
    total_loss: float


class MaxPainResponse(BaseModel):
    """Max Pain calculation details and loss distribution."""

    underlying_key: str
    underlying_symbol: str
    underlying_price: float
    expiry: datetime
    max_pain_strike: float
    min_total_payout: float
    lot_size: int
    methodology: str = (
        "Max Pain represents the strike where option writers (sellers) face minimum aggregate financial loss upon expiry."
    )
    payout_table: List[MaxPainPayoutItem]
    is_simulated: bool = True
    label: str = "SIMULATED TEST DATA - NOT REAL MARKET PRICES"


class OIAnalysisResponse(BaseModel):
    """Open Interest distribution, concentration, and buildup analysis."""

    underlying_key: str
    underlying_symbol: str
    underlying_price: float
    expiry: datetime
    is_simulated: bool = True
    label: str = "SIMULATED TEST DATA - NOT REAL MARKET PRICES"

    call_wall_strike: float
    call_wall_oi: int
    put_wall_strike: float
    put_wall_oi: int
    oi_concentration_top3_pct: float

    strikes_oi: List[Dict[str, Any]]
    buildup_summary: Dict[str, int]  # Count of strikes in each buildup category


class IVSkewItem(BaseModel):
    """Implied Volatility per strike."""

    strike: float
    call_iv: Optional[float] = None
    put_iv: Optional[float] = None
    moneyness: str


class IVAnalysisResponse(BaseModel):
    """Implied Volatility skew, ATM IV, and percentile."""

    underlying_key: str
    underlying_symbol: str
    underlying_price: float
    expiry: datetime
    atm_strike: float
    atm_iv: float
    iv_skew: float
    iv_percentile: Optional[float] = None  # None if insufficient history
    skew_curve: List[IVSkewItem]
    is_simulated: bool = True
    label: str = "SIMULATED TEST DATA - NOT REAL MARKET PRICES"


class ExpiryOverviewItem(BaseModel):
    """Summary metrics for a specific expiry."""

    expiry: datetime
    days_to_expiry: float
    total_call_oi: int
    total_put_oi: int
    pcr_oi: float
    max_pain: float
    atm_iv: float


class ExpiryAnalysisResponse(BaseModel):
    """Comparison across all available expiries for an underlying."""

    underlying_key: str
    underlying_symbol: str
    underlying_price: float
    expiries: List[ExpiryOverviewItem]
    is_simulated: bool = True
    label: str = "SIMULATED TEST DATA - NOT REAL MARKET PRICES"


class OptionsSimulationStatusResponse(BaseModel):
    """Status of options simulation feed."""

    is_simulating: bool
    underlyings_tracked: List[str]
    last_update: Optional[datetime] = None
    is_simulated: bool = True
