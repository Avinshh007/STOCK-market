"""
ORM models for Phase 8: Backtesting, Historical Prediction Evaluation & Strategy Validation.
Stores backtest datasets, strategies, runs, trade logs, risk metrics,
and prediction-versus-actual evaluation records.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Float,
    Text,
    ForeignKey,
    Index,
)
from sqlalchemy.orm import relationship
from backend.app.core.database import Base


class BacktestDatasetMetadata(Base):
    """Catalog of available historical datasets for backtesting."""

    __tablename__ = "backtest_dataset_metadata"

    id = Column(Integer, primary_key=True, index=True)
    dataset_name = Column(String(100), nullable=False, unique=True, index=True)
    instrument_key = Column(String(100), nullable=False, index=True)
    symbol = Column(String(50), nullable=False, index=True)
    timeframe = Column(String(20), nullable=False, index=True)
    start_timestamp = Column(DateTime, nullable=False)
    end_timestamp = Column(DateTime, nullable=False)
    total_candles = Column(Integer, nullable=False)
    has_gaps = Column(Boolean, default=False, nullable=False)
    gap_count = Column(Integer, default=0, nullable=False)
    data_provenance = Column(String(32), default="SIMULATED", nullable=False)  # REAL, SIMULATED, MIXED, UNKNOWN
    is_simulated = Column(Boolean, default=True, nullable=False)
    data_source = Column(String(100), nullable=False, default="SIMULATED_TEST_FIXTURE")
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class BacktestStrategy(Base):
    """Configured backtesting trading strategy."""

    __tablename__ = "backtest_strategies"

    id = Column(Integer, primary_key=True, index=True)
    strategy_name = Column(String(100), nullable=False, unique=True, index=True)
    strategy_type = Column(String(50), nullable=False)  # BIAS_THRESHOLD, MTF_ALIGNMENT, CONFLUENCE_PULLBACK, BREAKOUT_SCENARIO
    description = Column(Text, nullable=True)
    parameters_json = Column(Text, nullable=False)  # JSON dict of entry/exit rules, thresholds, SL/TP
    is_active = Column(Boolean, default=True, nullable=False)
    version = Column(String(20), default="1.0.0", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class BacktestRun(Base):
    """Immutable audit record of an executed backtest."""

    __tablename__ = "backtest_runs"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String(64), nullable=False, unique=True, index=True)
    strategy_id = Column(Integer, ForeignKey("backtest_strategies.id"), nullable=True)
    strategy_name = Column(String(100), nullable=False)
    instrument_key = Column(String(100), nullable=False, index=True)
    symbol = Column(String(50), nullable=False, index=True)
    timeframe = Column(String(20), nullable=False)
    start_date = Column(DateTime, nullable=False)
    end_date = Column(DateTime, nullable=False)
    
    # Capital & Returns
    initial_capital = Column(Float, nullable=False, default=100000.0)
    final_equity = Column(Float, nullable=False)
    net_profit = Column(Float, nullable=False)
    gross_profit = Column(Float, nullable=False)
    gross_loss = Column(Float, nullable=False)
    total_costs = Column(Float, nullable=False)
    return_pct = Column(Float, nullable=False)
    
    # Execution & Status
    status = Column(String(32), default="COMPLETED", nullable=False, index=True)  # PENDING, RUNNING, COMPLETED, FAILED
    error_message = Column(Text, nullable=True)
    execution_time_seconds = Column(Float, default=0.0, nullable=False)
    
    # Provenance & Audit
    data_provenance = Column(String(32), default="SIMULATED", nullable=False)  # REAL, SIMULATED, MIXED, UNKNOWN
    is_simulated = Column(Boolean, default=True, nullable=False)
    cost_model_version = Column(String(32), default="ESTIMATED_NSE_v2", nullable=False)
    market_segment = Column(String(32), default="NSE_EQUITY_INTRADAY", nullable=False)
    bias_config_version = Column(String(20), default="1.0.0", nullable=False)
    strategy_parameters_json = Column(Text, nullable=False)
    cost_parameters_json = Column(Text, nullable=False)
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)

    # Relationships
    trades = relationship("BacktestTrade", back_populates="run", cascade="all, delete-orphan")
    metrics = relationship("BacktestMetrics", back_populates="run", uselist=False, cascade="all, delete-orphan")


class BacktestTrade(Base):
    """Detailed record of an individual simulated trade executed during a backtest."""

    __tablename__ = "backtest_trades"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String(64), ForeignKey("backtest_runs.run_id"), nullable=False, index=True)
    trade_number = Column(Integer, nullable=False)
    symbol = Column(String(50), nullable=False)
    direction = Column(String(16), nullable=False)  # BUY (Long) or SELL (Short)
    
    # Entry Details
    entry_timestamp = Column(DateTime, nullable=False, index=True)
    entry_price = Column(Float, nullable=False)
    entry_slippage = Column(Float, default=0.0, nullable=False)
    quantity = Column(Integer, nullable=False)
    entry_reason = Column(String(100), nullable=False)
    
    # Exit Details
    exit_timestamp = Column(DateTime, nullable=False, index=True)
    exit_price = Column(Float, nullable=False)
    exit_slippage = Column(Float, default=0.0, nullable=False)
    exit_reason = Column(String(50), nullable=False)  # TARGET, STOP_LOSS, TRAILING_STOP, TIME_LIMIT, SESSION_CLOSE
    holding_duration_minutes = Column(Float, nullable=False)
    
    # Financials
    gross_pnl = Column(Float, nullable=False)
    brokerage_cost = Column(Float, default=0.0, nullable=False)
    stt_cost = Column(Float, default=0.0, nullable=False)
    exchange_charges = Column(Float, default=0.0, nullable=False)
    gst_cost = Column(Float, default=0.0, nullable=False)
    stamp_duty_cost = Column(Float, default=0.0, nullable=False)
    sebi_charges = Column(Float, default=0.0, nullable=False)
    total_transaction_costs = Column(Float, nullable=False)
    net_pnl = Column(Float, nullable=False)
    pnl_percentage = Column(Float, nullable=False)
    is_winning_trade = Column(Boolean, nullable=False)
    is_ambiguous_bar = Column(Boolean, default=False, nullable=False)
    is_gap_exit = Column(Boolean, default=False, nullable=False)
    
    run = relationship("BacktestRun", back_populates="trades")


class BacktestMetrics(Base):
    """Comprehensive performance and statistical risk metrics for a backtest run."""

    __tablename__ = "backtest_metrics"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String(64), ForeignKey("backtest_runs.run_id"), nullable=False, unique=True, index=True)
    
    # Trade Statistics
    total_trades = Column(Integer, nullable=False)
    winning_trades = Column(Integer, nullable=False)
    losing_trades = Column(Integer, nullable=False)
    breakeven_trades = Column(Integer, default=0, nullable=False)
    win_rate_pct = Column(Float, nullable=False)
    
    # P&L & Expectancy
    gross_profit = Column(Float, nullable=False)
    gross_loss = Column(Float, nullable=False)
    net_profit = Column(Float, nullable=False)
    profit_factor = Column(Float, nullable=False)
    expectancy = Column(Float, nullable=False)  # Expected net return per trade
    average_trade_pnl = Column(Float, nullable=False)
    average_winning_trade = Column(Float, nullable=False)
    average_losing_trade = Column(Float, nullable=False)
    win_loss_ratio = Column(Float, nullable=False)
    
    # Risk & Drawdown
    max_drawdown = Column(Float, nullable=False)
    max_drawdown_pct = Column(Float, nullable=False)
    average_drawdown_pct = Column(Float, nullable=False)
    sharpe_ratio = Column(Float, nullable=False)
    sortino_ratio = Column(Float, nullable=False)
    calmar_ratio = Column(Float, nullable=False)
    
    # Streaks & Duration
    max_consecutive_wins = Column(Integer, default=0, nullable=False)
    max_consecutive_losses = Column(Integer, default=0, nullable=False)
    avg_holding_duration_minutes = Column(Float, default=0.0, nullable=False)
    exposure_pct = Column(Float, default=0.0, nullable=False)
    
    # Benchmark Comparison
    benchmark_symbol = Column(String(50), default="NIFTY 50", nullable=False)
    benchmark_return_pct = Column(Float, default=0.0, nullable=False)
    alpha_pct = Column(Float, default=0.0, nullable=False)
    
    run = relationship("BacktestRun", back_populates="metrics")


class PredictionEvaluation(Base):
    """
    Evaluates individual historical MarketBiasSnapshot directional predictions
    against subsequent realized market prices across configurable horizons.
    """

    __tablename__ = "prediction_evaluations"

    id = Column(Integer, primary_key=True, index=True)
    snapshot_id = Column(Integer, ForeignKey("market_bias_snapshots.id"), nullable=True, index=True)
    symbol = Column(String(50), nullable=False, index=True)
    timeframe = Column(String(20), nullable=False)
    prediction_timestamp = Column(DateTime, nullable=False, index=True)
    
    # Predicted Bias Context
    bias_score = Column(Float, nullable=False)
    bias_classification = Column(String(50), nullable=False)
    conviction_score = Column(Float, nullable=False)
    is_directional = Column(Boolean, nullable=False)  # True if BULLISH/BEARISH, False if NEUTRAL
    
    # Target Horizon & Session Realization
    horizon = Column(String(20), nullable=False)  # 5m, 15m, 30m, 1h, 1d, 5d
    target_timestamp = Column(DateTime, nullable=False)
    reference_price = Column(Float, nullable=False)
    actual_future_price = Column(Float, nullable=True)
    realized_change = Column(Float, nullable=True)
    realized_change_pct = Column(Float, nullable=True)
    
    # Evaluation Verdict
    accuracy_verdict = Column(String(50), nullable=False)  # CORRECT, INCORRECT, NEUTRAL_CONTAINED, INSUFFICIENT_DATA
    market_regime = Column(String(50), nullable=True)
    conviction_bucket = Column(String(30), nullable=False)  # LOW (<0.50), MEDIUM (0.50-0.75), HIGH (>0.75)
    has_sufficient_data = Column(Boolean, default=True, nullable=False)
    
    # Provenance
    data_provenance = Column(String(32), default="SIMULATED", nullable=False)
    is_simulated = Column(Boolean, default=True, nullable=False)
    evaluated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
