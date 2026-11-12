"""
Pydantic schemas for Options Analytics, Greeks, Open Interest, and Max Pain.
Features configurable contract specifications, heuristic sentiment labels,
and theoretical intrinsic settlement models.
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
    open_interest: int  # Number of contracts
    underlying_quantity: int  # OI * lot_size
    change_oi: int
    volume: int
    iv: Optional[float] = None
    bid_price: Optional[float] = None
    ask_price: Optional[float] = None
    buildup: str = "NEUTRAL"
    buildup_description: str = "Neutral: Minimal price or OI change"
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
    tick_size: float = 0.05
    freeze_quantity: Optional[int] = None
    strike_step: float = 50.0
    settlement_type: str = "CASH_SETTLED"  # 'CASH_SETTLED' or 'PHYSICAL_DELIVERY'
    spec_source: str = "CONFIGURABLE_SYNTHETIC"  # or 'OFFICIAL_INSTRUMENT_MASTER'
    timestamp: datetime
    is_simulated: bool = True
    label: str = Field(
        "SIMULATED TEST DATA - NOT REAL MARKET PRICES",
        examples=["SIMULATED TEST DATA - NOT REAL MARKET PRICES"],
    )
    spread_model: str = "SYNTHETIC_MODEL_SPREAD (Not indicative of actual market liquidity)"

    atm_strike: float
    max_pain: float
    pcr_oi: Optional[float] = None
    pcr_volume: Optional[float] = None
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
    exercise_style: str = "European (CE/PE)"
    settlement_type: str = "CASH_SETTLED"
    is_simulated: bool = True
    label: str = "SIMULATED TEST DATA - NOT REAL MARKET PRICES"

    greeks: List[Dict[str, Any]]


class PCRResponse(BaseModel):
    """Put-Call Ratio analytics response with configurable heuristics."""

    underlying_key: str
    underlying_symbol: str
    expiry: datetime
    pcr_oi: Optional[float] = None
    pcr_volume: Optional[float] = None
    total_call_oi: int
    total_put_oi: int
    total_call_volume: int
    total_put_volume: int
    interpretation: str  # Heuristic classification
    oversold_threshold: float = 1.30
    overbought_threshold: float = 0.70
    nature_of_signal: str = "HEURISTIC_SENTIMENT_INDICATOR (Not a directional prediction)"
    pcr_trend: List[Dict[str, Any]] = []
    is_simulated: bool = True
    label: str = "SIMULATED TEST DATA - NOT REAL MARKET PRICES"


class MaxPainPayoutItem(BaseModel):
    """Payout projection for a single candidate settlement strike."""

    strike: float
    call_contracts_itm: int = 0
    put_contracts_itm: int = 0
    call_quantity_itm: int = 0
    put_quantity_itm: int = 0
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
    calculation_type: str = "THEORETICAL_INTRINSIC_PAYOUT_MODEL"
    methodology: str = (
        "Max Pain is a theoretical mathematical model calculating total writer intrinsic loss "
        "across hypothetical expiration prices. It is NOT a guaranteed price target or market forecast."
    )
    payout_table: List[MaxPainPayoutItem]
    is_simulated: bool = True
    label: str = "SIMULATED TEST DATA - NOT REAL MARKET PRICES"


class OIAnalysisResponse(BaseModel):
    """Open Interest distribution, concentration, and neutral buildup analysis."""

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
    buildup_summary: Dict[str, int]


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
    pcr_oi: Optional[float] = None
    max_pain: float
    atm_iv: float


class ExpiryAnalysisResponse(BaseModel):
    """Comparison across all available expiries for an underlying."""

    underlying_key: str
    underlying_symbol: str
    underlying_price: float
    calendar_convention: str = "NSE_TUESDAY_EXPIRY_WITH_HOLIDAY_ADJUSTMENT"
    expiries: List[ExpiryOverviewItem]
    is_simulated: bool = True
    label: str = "SIMULATED TEST DATA - NOT REAL MARKET PRICES"


class OptionsSimulationStatusResponse(BaseModel):
    """Status of options simulation feed."""

    is_simulating: bool
    underlyings_tracked: List[str]
    last_update: Optional[datetime] = None
    is_simulated: bool = True
