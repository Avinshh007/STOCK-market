"""
Pydantic Schemas for Phase 11: Strategy Management, Simulated Execution & Paper Trading Engine.
Enforces Pydantic V2 ConfigDict(from_attributes=True) and explicit simulated provenance disclosures.
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


# --- Strategy Parameters Schema ---

class StrategyParametersSchema(BaseModel):
    """Configurable strategy rules and threshold specifications."""
    model_config = ConfigDict(from_attributes=True)

    indicator_conditions: Dict[str, Any] = Field(
        default_factory=lambda: {
            "rsi_period": 14,
            "rsi_bullish_min": 52.0,
            "rsi_bearish_max": 48.0,
            "ema_fast": 9,
            "ema_slow": 21,
            "vwap_confirmation": True,
        }
    )
    market_structure: Dict[str, Any] = Field(
        default_factory=lambda: {
            "cpr_breakout": True,
            "pivot_confluence": True,
            "require_candle_pattern": False,
        }
    )
    options_analytics: Dict[str, Any] = Field(
        default_factory=lambda: {
            "min_pcr_bullish": 0.9,
            "max_pcr_bearish": 0.8,
            "fade_oi_walls": False,
        }
    )
    market_bias_threshold: float = 15.0  # Min score threshold [-100..+100]
    min_conviction_threshold: float = 60.0  # Heuristic confidence threshold [0..100]
    stop_loss_type: str = "PIVOT_LEVEL"  # PIVOT_LEVEL, FIXED_POINTS, ATR_MULTIPLE, PERCENTAGE
    stop_loss_value: float = 30.0  # Points or ATR multiplier
    target_type: str = "RISK_REWARD_RATIO"  # RISK_REWARD_RATIO, FIXED_POINTS, RESISTANCE_LEVEL, PERCENTAGE
    target_value: float = 2.0  # e.g. 2:1 R:R
    trailing_stop_enabled: bool = False
    trailing_stop_activation: float = 30.0  # Points profit to activate trailing
    trailing_stop_distance: float = 20.0    # Trailing distance in points
    partial_exit_enabled: bool = False
    partial_exit_ratio: float = 0.5         # Fraction to close at 1:1 R:R
    max_holding_bars: int = 16              # Max bars to hold (e.g. 16 15m bars = 4h)
    session_start_time: str = "09:20"
    session_end_time: str = "15:15"
    max_daily_trades: int = 5
    max_risk_per_trade_inr: float = 5000.0
    max_position_size_lots: int = 5
    freeze_quantity: int = 1800


# --- Strategy CRUD Schemas ---

class StrategyCreate(BaseModel):
    strategy_id: Optional[str] = None
    name: str = Field(..., min_length=3, max_length=100)
    description: Optional[str] = None
    applicable_instruments: List[str] = Field(default_factory=lambda: ["NIFTY 50", "BANK NIFTY"])
    timeframe: str = "15m"
    market_segment: str = "NSE_EQUITY_INTRADAY"
    parameters: StrategyParametersSchema = Field(default_factory=StrategyParametersSchema)
    is_active: bool = True


class StrategyUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    applicable_instruments: Optional[List[str]] = None
    timeframe: Optional[str] = None
    market_segment: Optional[str] = None
    parameters: Optional[StrategyParametersSchema] = None
    is_active: Optional[bool] = None
    is_archived: Optional[bool] = None
    changelog: Optional[str] = "Strategy updated"


class StrategyDuplicateRequest(BaseModel):
    new_strategy_id: Optional[str] = None
    new_name: str = Field(..., min_length=3, max_length=100)
    description: Optional[str] = None


class StrategyResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    strategy_id: str
    name: str
    description: Optional[str]
    applicable_instruments: List[str]
    timeframe: str
    market_segment: str
    is_active: bool
    is_archived: bool
    active_version: int
    parameters: Dict[str, Any]
    created_at: datetime
    updated_at: datetime


class StrategyVersionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    strategy_id: str
    version_number: int
    parameters: Dict[str, Any]
    changelog: Optional[str]
    created_at: datetime


# --- Strategy Signal Schemas ---

class StrategySignalResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    signal_id: str
    strategy_id: str
    version_number: int
    symbol: str
    timeframe: str
    direction: str
    signal_timestamp: datetime
    reference_price: float
    suggested_entry_price: float
    stop_loss_price: float
    target_price: float
    reward_to_risk_ratio: float
    conditions_satisfied: List[str]
    conditions_unmet: List[str]
    supporting_evidence: Dict[str, Any]
    invalidation_conditions: List[str]
    conviction_score: float
    provenance: str
    freshness_status: str
    status: str
    created_at: datetime


class SignalEvaluationRequest(BaseModel):
    strategy_id: Optional[str] = None
    symbols: Optional[List[str]] = None
    force_evaluate: bool = False


# --- Simulated Order Schemas ---

class SimulatedOrderCreate(BaseModel):
    strategy_id: Optional[str] = None
    signal_id: Optional[str] = None
    symbol: str = Field(..., min_length=1, max_length=50)
    market_segment: str = "NSE_EQUITY_INTRADAY"
    order_type: str = Field(..., pattern="^(MARKET|LIMIT|STOP_MARKET|STOP_LIMIT)$")
    direction: str = Field(..., pattern="^(BUY|SELL)$")
    price: Optional[float] = None
    trigger_price: Optional[float] = None
    quantity: int = Field(..., gt=0)
    idempotency_key: Optional[str] = None
    allow_freeze_split: bool = False
    spread_bps_override: Optional[float] = None
    slippage_bps_override: Optional[float] = None


class SimulatedOrderResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_id: str
    client_order_id: Optional[str]
    strategy_id: Optional[str]
    signal_id: Optional[str]
    symbol: str
    market_segment: str
    order_type: str
    direction: str
    price: Optional[float]
    trigger_price: Optional[float]
    quantity: int
    lot_size: int
    status: str
    filled_quantity: int
    remaining_quantity: int = 0
    average_fill_price: Optional[float]
    slippage_incurred: float
    costs_incurred: float
    rejection_reason: Optional[str]
    is_simulated: bool
    data_provenance: str
    submitted_at: Optional[datetime]
    filled_at: Optional[datetime]
    cancelled_at: Optional[datetime]
    expired_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class SimulatedFillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    fill_id: str
    order_id: str
    strategy_id: Optional[str]
    symbol: str
    direction: str
    quantity: int
    fill_price: float
    benchmark_price: float
    slippage: float
    transaction_costs: float
    cost_breakdown: Dict[str, Any] = Field(default_factory=dict)
    cost_model_version: str
    timestamp: datetime


# --- Position & Trade Schemas ---

class SimulatedPositionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    position_id: str
    strategy_id: Optional[str]
    symbol: str
    market_segment: str
    direction: str
    quantity: int
    lot_size: int
    average_entry_price: float
    current_market_price: float
    stop_loss_price: float
    target_price: float
    trailing_stop_enabled: bool
    trailing_stop_distance: float
    trailing_stop_price: Optional[float]
    highest_price_seen: Optional[float]
    lowest_price_seen: Optional[float]
    unrealized_pnl: float
    realized_pnl: float
    total_costs: float
    safety_status: str = "NORMAL"
    mtm_status: str = "VALID"
    last_valid_market_price: Optional[float] = None
    last_valid_price_timestamp: Optional[datetime] = None
    status: str
    entry_order_id: Optional[str]
    exit_order_id: Optional[str]
    exit_reason: Optional[str]
    entry_time: datetime
    exit_time: Optional[datetime]
    is_simulated: bool


class ClosePositionRequest(BaseModel):
    exit_reason: str = "MANUAL"
    exit_quantity: Optional[int] = None
    limit_price: Optional[float] = None


class SimulatedTradeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trade_id: str
    position_id: str
    strategy_id: Optional[str]
    symbol: str
    direction: str
    quantity: int
    entry_price: float
    exit_price: float
    entry_time: datetime
    exit_time: datetime
    duration_seconds: float
    gross_pnl: float
    total_costs: float
    net_pnl: float
    return_pct: float
    exit_reason: str
    cost_model_version: str
    market_regime: Optional[str]
    is_simulated: bool
    provenance: str


# --- Portfolio & Performance Schemas ---

class PortfolioSnapshotResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    snapshot_id: str
    session_date: str
    total_capital: float
    available_margin: float
    allocated_margin: float
    unrealized_pnl: float
    realized_pnl: float
    daily_loss_pct: float
    drawdown_pct: float
    open_positions_count: int
    open_orders_count: int
    total_trades_today: int
    is_simulated: bool
    timestamp: datetime


class StrategyPerformanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    strategy_id: str
    as_of_date: str
    total_trades: int
    winning_trades: int
    losing_trades: int
    scratch_trades: int
    win_rate: float
    profit_factor: float
    expectancy: float
    gross_profit: float
    gross_loss: float
    net_pnl: float
    total_costs: float
    max_drawdown: float
    max_drawdown_pct: float
    sharpe_ratio: float
    sortino_ratio: float
    avg_trade_pnl: float
    avg_holding_time_minutes: float
    is_sample_sufficient: bool
    sample_warning: Optional[str] = None
    regime_breakdown: Dict[str, Any] = Field(default_factory=dict)


class StrategyComparisonRequest(BaseModel):
    strategy_ids: List[str]
    start_date: Optional[str] = None
    end_date: Optional[str] = None


class StrategyComparisonResponse(BaseModel):
    comparison_timestamp: datetime
    strategies: List[StrategyPerformanceResponse]
    best_by_net_pnl: Optional[str] = None
    best_by_sharpe: Optional[str] = None
    best_by_win_rate: Optional[str] = None
    cost_model: str = "ESTIMATED_NSE_v2"
    disclaimer: str = (
        "Simulated paper performance under ESTIMATED_NSE_v2 cost assumptions. "
        "Strictly segregated from historical backtesting and live broker executions. "
        "Sample sizes under 15 trades are flagged as INSUFFICIENT_SAMPLE."
    )


class OptionsExposureResponse(BaseModel):
    """Real-time options simultaneous premium exposure and capital reservation telemetry."""
    model_config = ConfigDict(from_attributes=True)

    max_allowed_exposure: float
    total_committed_exposure: float
    positions_exposure: float
    orders_reserved_exposure: float
    available_exposure: float
    open_options_positions_count: int
    pending_options_orders_count: int


# ============================================================================
# INTRADAY OPTIONS BUYING STRATEGY (STAGE 2) SCHEMAS
# ============================================================================

class OptionContractSelectionRequest(BaseModel):
    """Request parameters for directional signal-to-option contract selection."""
    underlying_symbol: str = "NIFTY 50"
    direction_override: Optional[str] = None  # BULLISH, BEARISH, NEUTRAL (for testing/simulation)
    target_delta_min: float = 0.40
    target_delta_max: float = 0.55
    allow_synthetic: bool = True


class OptionContractSelectionResponse(BaseModel):
    """Authoritative result of directional option contract selection."""
    decision: str  # SELECTED, NO_TRADE
    status: str    # CONTRACT_SELECTED, NO_TRADE_NEUTRAL_BIAS, UNSUPPORTED_COMMODITY, CONTRACT_EXPIRED, etc.
    selected_contract: Optional[str] = None
    underlying_symbol: str
    target_option_type: Optional[str] = None  # CE, PE
    bias_classification: str
    combined_score: float
    strike: Optional[float] = None
    expiry: Optional[str] = None
    delta: Optional[float] = None
    ltp: Optional[float] = None
    lot_size: Optional[int] = None
    tick_size: Optional[float] = 0.05
    premium_source: str
    data_provenance: str = "SIMULATED"
    is_synthetic: bool = False
    instrument_master_verified: bool = False
    price_source: str = "SIMULATED"
    quote_freshness: str = "FRESH"
    quote_age_seconds: Optional[float] = None
    data_source_provenance: str = "SIMULATED"
    exchange_provenance: str = "NSE_SIMULATED_NO_BROKER"
    expiry_validation_status: str = "VALID_ACTIVE_EXPIRY"
    is_live_price: bool = False
    liquidity_checks: Dict[str, Any] = Field(default_factory=dict)
    selection_rationale: str
    rejection_reasons: List[str] = Field(default_factory=list)


class IntradayStrategyConfigSchema(BaseModel):
    """Configurable parameters for Intraday Options Strategy Stage 2."""
    strategy_id: str = "INTRADAY_OPTIONS_BUYING"
    strategy_name: str = "Intraday Options Momentum & Wall Fade Buying"
    premium_exposure_cap: float = 30000.0
    planned_per_trade_loss: float = 500.0  # LOCKED: hard monetary loss threshold
    normal_profit_target: float = 1500.0   # Configurable between ₹1,000 and ₹2,000
    normal_profit_target_min: float = 1000.0
    normal_profit_target_max: float = 2000.0
    exceptional_profit_cap: float = 4000.0
    trailing_stop_enabled: bool = True
    trailing_stop_distance_points: float = 15.0
    entry_cutoff_ist: str = "15:00"
    exit_cutoff_ist: str = "15:15"
    target_delta_min: float = 0.40
    target_delta_max: float = 0.55
    is_active: bool = True


class IntradayStrategyConfigUpdate(BaseModel):
    """Permitted runtime adjustments for Intraday Options Strategy."""
    normal_profit_target: Optional[float] = None
    trailing_stop_enabled: Optional[bool] = None
    trailing_stop_distance_points: Optional[float] = None
    is_active: Optional[bool] = None
    planned_per_trade_loss: Optional[float] = None  # Modifying this will trigger hard rejection!


class IntradayOptionTradeItem(BaseModel):
    """Detailed telemetry for an active or recently evaluated intraday option trade."""
    position_id: str
    symbol: str
    option_type: str
    direction: str
    quantity: int
    lot_size: int
    entry_price: float
    current_market_price: float
    highest_price_seen: float
    lowest_price_seen: float
    gross_pnl: float
    total_costs: float
    net_pnl: float
    stop_loss_price: Optional[float] = None
    trailing_stop_price: Optional[float] = None
    trade_mode: str  # NORMAL, EXCEPTIONAL_MOMENTUM_RUN
    status: str
    entry_time: Optional[datetime] = None
    safety_status: str
    data_provenance: str = "SIMULATED"


class IntradayTradeEvaluationResponse(BaseModel):
    """Results from evaluating open intraday option positions against monetary rules."""
    positions_evaluated: int
    positions_exited: int
    trades_evaluated: List[Dict[str, Any]] = Field(default_factory=list)


class OptionsMonitorStatusResponse(BaseModel):
    """Real-time operational status and telemetry for Automated Intraday Options Monitoring."""
    status: str  # RUNNING, STANDBY, DEGRADED, STOPPED
    is_leader: bool
    worker_id: str
    monitoring_interval_seconds: float
    price_refresh_cadence_seconds: float
    session_status: str  # ACTIVE, CLOSED_PRE_MARKET, CLOSED_POST_MARKET, NON_TRADING_DAY, FORCE_SIMULATED
    data_freshness_status: str  # FRESH, STALE, FEED_UNAVAILABLE
    data_provenance: str  # OFFICIAL_MASTER, SIMULATED, SYNTHETIC
    exit_protection_status: str = "AUTOMATIC_EXIT_PROTECTION_AVAILABLE"  # AUTOMATIC_EXIT_PROTECTION_AVAILABLE, AUTOMATIC_EXIT_PROTECTION_UNAVAILABLE
    stale_threshold_seconds: float = 10.0
    underlying_freshness_status: str = "FRESH"
    option_freshness_status: str = "FRESH"
    affected_positions: List[str] = Field(default_factory=list)
    open_positions_monitored: int
    positions_exited_total: int
    last_evaluation_timestamp: Optional[datetime] = None
    next_evaluation_timestamp: Optional[datetime] = None
    last_price_update_timestamp: Optional[datetime] = None
    active_rules: Dict[str, Any] = Field(default_factory=dict)
    latest_trigger: Optional[Dict[str, Any]] = None
    stale_feed_warning: Optional[str] = None
    last_error: Optional[str] = None
    positions_detail: List[Dict[str, Any]] = Field(default_factory=list)


class OptionsMonitorControlRequest(BaseModel):
    """Control payload for adjusting Automated Monitoring Service state."""
    action: str  # START, STOP, PAUSE, RESUME, FORCE_EVALUATE
    monitoring_interval_seconds: Optional[float] = None
    mode_override: Optional[str] = None  # AUTO, FORCE_ACTIVE, PAUSED


