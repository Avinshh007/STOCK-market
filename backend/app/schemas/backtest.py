"""
Pydantic schemas for Phase 8: Backtesting, Historical Prediction Evaluation & Strategy Validation.
Enforces realistic cost parameterization, strict lookahead protection,
dataset provenance, and performance metrics transparency.
"""

from typing import List, Dict, Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class CostModelConfig(BaseModel):
    """Configurable regulatory and broker transaction costs (Indian Market Structure)."""

    market_segment: str = Field("NSE_EQUITY_INTRADAY", description="NSE_EQUITY_INTRADAY, NSE_EQUITY_DELIVERY, NSE_INDEX_FUTURES, NSE_INDEX_OPTIONS, NSE_STOCK_FUTURES, NSE_STOCK_OPTIONS")
    brokerage_flat: float = Field(20.0, description="Flat brokerage fee per executed order in ₹")
    brokerage_pct: float = Field(0.0005, description="Percentage brokerage cap (0.05%)")
    stt_rate: Optional[float] = Field(None, description="Custom STT rate (if None, segment statutory rate is used)")
    exchange_txn_rate: Optional[float] = Field(None, description="Custom NSE exchange transaction charge (if None, segment rate is used)")
    gst_rate: float = Field(0.18, description="18% GST on (Brokerage + Txn Charges + SEBI)")
    stamp_duty_rate: Optional[float] = Field(None, description="Custom stamp duty rate")
    sebi_turnover_rate: float = Field(0.000001, description="SEBI turnover charge (₹10/crore or 0.0001%)")
    slippage_bps: float = Field(2.0, description="Estimated execution slippage in basis points (1 bp = 0.01%)")
    spread_bps: float = Field(1.5, description="Estimated bid/ask half-spread in basis points")
    lot_size: int = Field(1, description="Trading lot size constraint (1 for cash equities, e.g. 25/50 for index derivatives)")
    cost_model_label: str = Field("ESTIMATED_NSE_v2", description="Cost model version label")


class BacktestStrategyConfig(BaseModel):
    """Parameters governing trade generation, confirmations, and exit management."""

    strategy_name: str = Field("MultiFactor_Bias_Continuation", description="Strategy display name")
    strategy_type: str = Field("BIAS_THRESHOLD", description="BIAS_THRESHOLD, MTF_ALIGNMENT, CONFLUENCE_PULLBACK, SCENARIO_BREAKOUT")
    bias_entry_threshold: float = Field(25.0, description="Minimum directional bias score for long entry (e.g. +25.0)")
    bias_short_threshold: float = Field(-25.0, description="Maximum directional bias score for short entry (e.g. -25.0)")
    min_conviction: float = Field(0.60, description="Minimum heuristic conviction threshold (0.0 to 1.0)")
    require_mtf_confirmation: bool = Field(True, description="Require lower and higher timeframe alignment")
    options_context_filter: bool = Field(True, description="Avoid longing directly into Call Wall or shorting into Put Wall")
    stop_loss_pct: float = Field(0.008, description="Fixed stop-loss percentage (0.8%)")
    take_profit_pct: float = Field(0.016, description="Fixed profit target percentage (1.6% - 1:2 R:R)")
    use_trailing_stop: bool = Field(False, description="Enable trailing stop after reaching 1:1 R:R")
    trailing_stop_pct: float = Field(0.005, description="Trailing stop distance (0.5%)")
    max_holding_bars: int = Field(30, description="Time-based exit after N candles")
    session_close_exit: bool = Field(True, description="Force square-off at session end (15:15 IST)")


class BacktestRunRequest(BaseModel):
    """Payload to trigger an event-driven backtesting run."""

    symbol: str = Field("NIFTY 50", description="Symbol name: NIFTY 50, BANK NIFTY, FINNIFTY, etc.")
    timeframe: str = Field("15m", description="Primary execution candle timeframe (5m, 15m, 30m, 1h, 1d)")
    initial_capital: float = Field(100000.0, description="Starting portfolio capital in ₹")
    position_size_pct: float = Field(0.95, description="Capital allocation per trade (e.g. 95%)")
    strategy_config: BacktestStrategyConfig = Field(default_factory=BacktestStrategyConfig)
    cost_config: CostModelConfig = Field(default_factory=CostModelConfig)
    dataset_name: Optional[str] = Field(None, description="Optional specific dataset identifier")


class BacktestTradeSchema(BaseModel):
    """Individual simulated trade record."""

    model_config = ConfigDict(from_attributes=True)

    trade_number: int
    symbol: str
    direction: str  # BUY or SELL
    entry_timestamp: datetime
    entry_price: float
    entry_slippage: float
    quantity: int
    entry_reason: str
    exit_timestamp: datetime
    exit_price: float
    exit_slippage: float
    exit_reason: str  # TARGET, STOP_LOSS, TRAILING_STOP, TIME_LIMIT, SESSION_CLOSE
    holding_duration_minutes: float
    gross_pnl: float
    total_transaction_costs: float
    net_pnl: float
    pnl_percentage: float
    is_winning_trade: bool
    is_ambiguous_bar: bool = False
    is_gap_exit: bool = False


class BacktestMetricsSchema(BaseModel):
    """Statistical and risk metrics computed from simulated trade series."""

    model_config = ConfigDict(from_attributes=True)

    total_trades: int
    winning_trades: int
    losing_trades: int
    breakeven_trades: int
    win_rate_pct: float
    gross_profit: float
    gross_loss: float
    net_profit: float
    profit_factor: float
    expectancy: float
    average_trade_pnl: float
    average_winning_trade: float
    average_losing_trade: float
    win_loss_ratio: float
    max_drawdown: float
    max_drawdown_pct: float
    average_drawdown_pct: float
    sharpe_ratio: float
    sortino_ratio: float
    calmar_ratio: float
    max_consecutive_wins: int
    max_consecutive_losses: int
    avg_holding_duration_minutes: float
    exposure_pct: float
    benchmark_symbol: str
    benchmark_return_pct: float
    alpha_pct: float


class EquityPointSchema(BaseModel):
    """Time-series point for equity curve plotting."""

    timestamp: datetime
    equity: float
    drawdown_pct: float
    trade_number: Optional[int] = None


class BacktestRunResponse(BaseModel):
    """Complete summary of an executed backtest run."""

    model_config = ConfigDict(from_attributes=True)

    run_id: str
    strategy_name: str
    symbol: str
    timeframe: str
    start_date: datetime
    end_date: datetime
    initial_capital: float
    final_equity: float
    net_profit: float
    gross_profit: float
    gross_loss: float
    total_costs: float
    return_pct: float
    status: str
    execution_time_seconds: float
    data_provenance: str  # REAL, SIMULATED, MIXED, UNKNOWN
    is_simulated: bool
    cost_model_version: str
    market_segment: str = "NSE_EQUITY_INTRADAY"
    bias_config_version: str
    metrics: BacktestMetricsSchema
    trades_sample: List[BacktestTradeSchema]
    equity_curve: List[EquityPointSchema]
    provenance_disclaimer: str = (
        "Backtest results reflect simulated execution with modeled costs and estimated slippage. "
        "Historical or simulated backtests do not guarantee future profitability or represent actual broker fills."
    )
    created_at: datetime


class BacktestRunSummarySchema(BaseModel):
    """Summary of an executed backtest run for list views."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    run_id: str
    strategy_name: str
    symbol: str
    timeframe: str
    start_date: datetime
    end_date: datetime
    initial_capital: float
    final_equity: float
    net_profit: float
    return_pct: float
    status: str
    execution_time_seconds: float
    data_provenance: str
    is_simulated: bool
    cost_model_version: str = "ESTIMATED_NSE_v2"
    market_segment: str = "NSE_EQUITY_INTRADAY"
    created_at: datetime


class BacktestDatasetSchema(BaseModel):
    """Catalog entry describing a validated historical candle dataset."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    dataset_name: str
    instrument_key: str
    symbol: str
    timeframe: str
    start_timestamp: datetime
    end_timestamp: datetime
    total_candles: int
    has_gaps: bool
    gap_count: int
    data_provenance: str
    is_simulated: bool
    data_source: str
    notes: Optional[str] = None
    created_at: datetime


class PredictionEvaluationItem(BaseModel):
    """Evaluation result comparing an individual bias prediction against realized future price."""

    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    snapshot_id: Optional[int] = None
    symbol: str
    timeframe: str
    prediction_timestamp: datetime
    bias_score: float
    bias_classification: str
    conviction_score: float
    is_directional: bool
    horizon: str  # 5m, 15m, 30m, 1h, 1d, 5d
    target_timestamp: datetime
    reference_price: float
    actual_future_price: Optional[float] = None
    realized_change: Optional[float] = None
    realized_change_pct: Optional[float] = None
    accuracy_verdict: str  # CORRECT, INCORRECT, NEUTRAL_CONTAINED, INSUFFICIENT_DATA
    market_regime: Optional[str] = None
    conviction_bucket: str  # LOW, MEDIUM, HIGH
    has_sufficient_data: bool
    data_provenance: str
    is_simulated: bool


class HorizonAccuracySummary(BaseModel):
    """Accuracy metrics grouped by a specific prediction horizon."""

    horizon: str
    unique_snapshots: int
    total_predictions: int
    evaluable_predictions: int
    insufficient_data_count: int
    directional_predictions: int
    correct_directional: int
    directional_accuracy_pct: float
    neutral_predictions: int
    neutral_contained: int
    neutral_accuracy_pct: float
    sample_verdict: str  # STATISTICALLY_RELIABLE or INSUFFICIENT_SAMPLE


class PredictionEvaluationSummaryResponse(BaseModel):
    """Aggregate report evaluating bias engine predictions against subsequent market prices."""

    symbol: str
    unique_snapshots_evaluated: int
    total_evaluated: int  # Total evaluated observations (unique_snapshots * horizons)
    evaluable_observations_count: int
    insufficient_data_count: int
    directional_sample_count: int
    overall_directional_accuracy_pct: float
    sample_verdict: str = "INSUFFICIENT_SAMPLE"  # STATISTICALLY_RELIABLE or INSUFFICIENT_SAMPLE
    accuracy_by_horizon: List[HorizonAccuracySummary]
    accuracy_by_regime: Dict[str, float]
    accuracy_by_conviction: Dict[str, float]
    evaluations: List[PredictionEvaluationItem]
    data_provenance: str
    is_simulated: bool
    label: str = "HISTORICAL PREDICTION EVALUATION AUDIT"
    disclaimer: str = (
        "Empirical prediction accuracy reflects realized price movements post-signal. "
        "Evaluations on simulated data verify engine logic and cannot be represented as live market edge."
    )
    timestamp: datetime


class WalkForwardWindowResult(BaseModel):
    """Results from an individual in-sample / out-of-sample walk-forward step."""

    window_index: int
    train_start: datetime
    train_end: datetime
    test_start: datetime
    test_end: datetime
    in_sample_return_pct: float
    in_sample_sharpe: float
    in_sample_win_rate_pct: float
    in_sample_trades: int = 0
    out_of_sample_return_pct: float
    out_of_sample_sharpe: float
    out_of_sample_win_rate_pct: float
    out_of_sample_trades: int = 0
    robustness_ratio: Optional[float] = None  # out_of_sample_return / in_sample_return (None if undefined)


class WalkForwardResponse(BaseModel):
    """Walk-forward chronological validation results."""

    strategy_name: str
    symbol: str
    timeframe: str
    total_windows: int
    windows: List[WalkForwardWindowResult]
    avg_in_sample_return_pct: float
    avg_out_of_sample_return_pct: float
    walk_forward_efficiency_ratio: Optional[float] = None  # None if mathematically undefined (e.g. IS <= 0 or zero trades)
    is_overfitted: bool
    overfitting_verdict: str  # ROBUST, MODERATELY_DEGRADED, SEVERELY_OVERFITTED, NO_TRADES, NEGATIVE_IN_SAMPLE, INSUFFICIENT_DATA, UNDEFINED_RATIO
    verdict_explanation: str
    data_provenance: str
    is_simulated: bool
    timestamp: datetime


class BacktestStatusResponse(BaseModel):
    """Operational status and telemetry for Modules 13 and 14."""

    module_13_status: str = "operational"  # Backtesting Engine
    module_14_status: str = "operational"  # Strategy Validation & Prediction Evaluation
    total_available_datasets: int
    total_backtest_runs: int
    total_predictions_evaluated: int
    active_cost_model: str
    timestamp: datetime


class BacktestStrategyRecordSchema(BaseModel):
    """Registered strategy template from database."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    strategy_name: str
    strategy_type: str
    description: Optional[str] = None
    parameters_json: str
    is_active: bool
    version: str
    created_at: datetime


class BenchmarkComparisonSchema(BaseModel):
    """Baseline strategy benchmark comparison."""

    symbol: str
    timeframe: str
    benchmark_name: str  # BUY_AND_HOLD, NO_TRADE, EMA_CROSSOVER
    return_pct: float
    max_drawdown_pct: float
    sharpe_ratio: float
    win_rate_pct: float
    total_trades: int
    data_provenance: str
    is_simulated: bool
