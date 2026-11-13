"""
ORM database models for Phase 11: Strategy Management, Simulated Execution & Paper Trading Engine.
Supports strategy authoring, versioning, signal generation, realistic simulated order book,
fill accounting, open position tracking, portfolio margin reservation, and performance telemetry.
All entities enforce explicit is_simulated=True and provenance labeling.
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
    Index,
)
from backend.app.core.database import Base


class Strategy(Base):
    """
    Configurable trading strategy definition.
    Supports multi-timeframe rules, indicator parameters, and risk restrictions.
    """

    __tablename__ = "strategies"

    id = Column(Integer, primary_key=True, index=True)
    strategy_id = Column(String(50), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    description = Column(Text, nullable=True)
    applicable_instruments = Column(Text, default="[\"NIFTY 50\", \"BANK NIFTY\"]", nullable=False)
    timeframe = Column(String(20), default="15m", nullable=False)
    market_segment = Column(String(32), default="NSE_EQUITY_INTRADAY", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    is_archived = Column(Boolean, default=False, nullable=False)
    active_version = Column(Integer, default=1, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_strategies_active_archived", "is_active", "is_archived"),
    )


class StrategyVersion(Base):
    """
    Immutable versioned snapshot of strategy rules and thresholds.
    Ensures backtested and live paper configurations remain auditable.
    """

    __tablename__ = "strategy_versions"

    id = Column(Integer, primary_key=True, index=True)
    strategy_id = Column(String(50), nullable=False, index=True)
    version_number = Column(Integer, nullable=False, default=1)
    parameters_json = Column(Text, nullable=False, default="{}")
    changelog = Column(Text, default="Initial version", nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_strat_version_unique", "strategy_id", "version_number", unique=True),
    )


class StrategySignal(Base):
    """
    Multi-factor trade signal emitted by the strategy evaluation engine.
    Records satisfied and unmet conditions, reference levels, and risk parameters.
    """

    __tablename__ = "strategy_signals"

    id = Column(Integer, primary_key=True, index=True)
    signal_id = Column(String(50), unique=True, nullable=False, index=True)
    strategy_id = Column(String(50), nullable=False, index=True)
    version_number = Column(Integer, default=1, nullable=False)
    symbol = Column(String(50), nullable=False, index=True)
    timeframe = Column(String(20), default="15m", nullable=False)
    direction = Column(String(10), nullable=False)  # LONG, SHORT
    signal_timestamp = Column(DateTime, nullable=False)
    reference_price = Column(Float, nullable=False)
    suggested_entry_price = Column(Float, nullable=False)
    stop_loss_price = Column(Float, nullable=False)
    target_price = Column(Float, nullable=False)
    reward_to_risk_ratio = Column(Float, nullable=False)
    conditions_satisfied_json = Column(Text, default="[]", nullable=False)
    conditions_unmet_json = Column(Text, default="[]", nullable=False)
    supporting_evidence_json = Column(Text, default="{}", nullable=False)
    invalidation_conditions_json = Column(Text, default="[]", nullable=False)
    conviction_score = Column(Float, default=50.0, nullable=False)
    provenance = Column(String(20), default="SIMULATED", nullable=False)  # REAL, SIMULATED, MIXED
    freshness_status = Column(String(30), default="FRESH", nullable=False)
    status = Column(String(30), default="ACTIVE", index=True, nullable=False)  # ACTIVE, TRIGGERED, EXPIRED, INVALIDATED, REJECTED
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_strat_signal_status_sym", "symbol", "status"),
    )


class SimulatedOrder(Base):
    """
    Simulated order in the paper trading order book.
    Maintains complete lifecycle states: CREATED -> PENDING -> OPEN -> PARTIALLY_FILLED -> FILLED / CANCELLED / REJECTED.
    """

    __tablename__ = "simulated_orders"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String(50), unique=True, nullable=False, index=True)
    client_order_id = Column(String(64), index=True, nullable=True)
    strategy_id = Column(String(50), nullable=True, index=True)
    signal_id = Column(String(50), nullable=True, index=True)
    symbol = Column(String(50), nullable=False, index=True)
    market_segment = Column(String(32), default="NSE_EQUITY_INTRADAY", nullable=False)
    order_type = Column(String(20), nullable=False)  # MARKET, LIMIT, STOP_MARKET, STOP_LIMIT
    direction = Column(String(10), nullable=False)   # BUY, SELL
    price = Column(Float, nullable=True)             # Limit price
    trigger_price = Column(Float, nullable=True)     # Stop trigger price
    quantity = Column(Integer, nullable=False)
    lot_size = Column(Integer, default=1, nullable=False)
    status = Column(String(30), default="CREATED", index=True, nullable=False)  # CREATED, PENDING, OPEN, PARTIALLY_FILLED, FILLED, CANCELLED, REJECTED
    filled_quantity = Column(Integer, default=0, nullable=False)
    average_fill_price = Column(Float, nullable=True)
    slippage_incurred = Column(Float, default=0.0, nullable=False)
    costs_incurred = Column(Float, default=0.0, nullable=False)
    rejection_reason = Column(Text, nullable=True)
    is_simulated = Column(Boolean, default=True, nullable=False)
    data_provenance = Column(String(20), default="SIMULATED", nullable=False)
    risk_assessment_id = Column(String(50), nullable=True)
    risk_reservation_amount = Column(Float, default=0.0, nullable=False)
    idempotency_key = Column(String(64), unique=True, nullable=True, index=True)
    submitted_at = Column(DateTime, nullable=True)
    filled_at = Column(DateTime, nullable=True)
    cancelled_at = Column(DateTime, nullable=True)
    expired_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class SimulatedOrderEvent(Base):
    """
    Audit event journal for every order state transition.
    """

    __tablename__ = "simulated_order_events"

    id = Column(Integer, primary_key=True, index=True)
    order_id = Column(String(50), nullable=False, index=True)
    event_type = Column(String(30), nullable=False)  # CREATED, SUBMITTED, ACKNOWLEDGED, PARTIAL_FILL, FILLED, CANCELLED, REJECTED, EXPIRED
    event_details_json = Column(Text, default="{}", nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class SimulatedFill(Base):
    """
    Trade fill event generated by the simulated execution engine.
    Applies realistic spread, slippage model, and ESTIMATED_NSE_v2 transaction costs.
    """

    __tablename__ = "simulated_fills"

    id = Column(Integer, primary_key=True, index=True)
    fill_id = Column(String(50), unique=True, nullable=False, index=True)
    order_id = Column(String(50), nullable=False, index=True)
    strategy_id = Column(String(50), nullable=True, index=True)
    symbol = Column(String(50), nullable=False, index=True)
    direction = Column(String(10), nullable=False)
    quantity = Column(Integer, nullable=False)
    fill_price = Column(Float, nullable=False)
    benchmark_price = Column(Float, nullable=False)
    slippage = Column(Float, default=0.0, nullable=False)
    transaction_costs = Column(Float, default=0.0, nullable=False)
    cost_breakdown_json = Column(Text, default="{}", nullable=False)
    cost_model_version = Column(String(50), default="ESTIMATED_NSE_v2", nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class SimulatedPosition(Base):
    """
    Open simulated position tracking real-time mark-to-market (MTM),
    unrealized/realized P&L, stop-loss, target, and dynamic trailing stop levels.
    """

    __tablename__ = "simulated_positions"

    id = Column(Integer, primary_key=True, index=True)
    position_id = Column(String(50), unique=True, nullable=False, index=True)
    strategy_id = Column(String(50), nullable=True, index=True)
    symbol = Column(String(50), nullable=False, index=True)
    market_segment = Column(String(32), default="NSE_EQUITY_INTRADAY", nullable=False)
    direction = Column(String(10), nullable=False)  # LONG, SHORT
    quantity = Column(Integer, nullable=False)
    lot_size = Column(Integer, default=1, nullable=False)
    average_entry_price = Column(Float, nullable=False)
    current_market_price = Column(Float, nullable=False)
    stop_loss_price = Column(Float, nullable=False)
    target_price = Column(Float, nullable=False)
    trailing_stop_enabled = Column(Boolean, default=False, nullable=False)
    trailing_stop_distance = Column(Float, default=0.0, nullable=False)
    trailing_stop_price = Column(Float, nullable=True)
    highest_price_seen = Column(Float, nullable=True)
    lowest_price_seen = Column(Float, nullable=True)
    unrealized_pnl = Column(Float, default=0.0, nullable=False)
    realized_pnl = Column(Float, default=0.0, nullable=False)
    total_costs = Column(Float, default=0.0, nullable=False)
    safety_status = Column(String(30), default="NORMAL", nullable=False)  # NORMAL, STALE_DATA_SUSPENDED
    mtm_status = Column(String(30), default="VALID", nullable=False)      # VALID, STALE, SUSPENDED
    last_valid_market_price = Column(Float, nullable=True)
    last_valid_price_timestamp = Column(DateTime, nullable=True)
    status = Column(String(20), default="OPEN", index=True, nullable=False)  # OPEN, CLOSED, SQUARED_OFF
    entry_order_id = Column(String(50), nullable=True)
    exit_order_id = Column(String(50), nullable=True)
    exit_reason = Column(String(30), nullable=True)  # TARGET, STOP_LOSS, TRAILING_STOP, TIME_LIMIT, EOD_SQUARE_OFF, MANUAL, RISK_LIMIT
    entry_time = Column(DateTime, nullable=False)
    exit_time = Column(DateTime, nullable=True)
    is_simulated = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_sim_position_status_strat", "status", "strategy_id"),
    )


class SimulatedTrade(Base):
    """
    Historical closed trade record linking entry/exit, gross P&L,
    statutory transaction costs (ESTIMATED_NSE_v2), and net return.
    """

    __tablename__ = "simulated_trades"

    id = Column(Integer, primary_key=True, index=True)
    trade_id = Column(String(50), unique=True, nullable=False, index=True)
    position_id = Column(String(50), nullable=False, index=True)
    strategy_id = Column(String(50), nullable=True, index=True)
    symbol = Column(String(50), nullable=False, index=True)
    direction = Column(String(10), nullable=False)
    quantity = Column(Integer, nullable=False)
    entry_price = Column(Float, nullable=False)
    exit_price = Column(Float, nullable=False)
    entry_time = Column(DateTime, nullable=False)
    exit_time = Column(DateTime, nullable=False)
    duration_seconds = Column(Float, default=0.0, nullable=False)
    gross_pnl = Column(Float, default=0.0, nullable=False)
    total_costs = Column(Float, default=0.0, nullable=False)
    net_pnl = Column(Float, default=0.0, nullable=False)
    return_pct = Column(Float, default=0.0, nullable=False)
    exit_reason = Column(String(30), nullable=False)
    cost_model_version = Column(String(50), default="ESTIMATED_NSE_v2", nullable=False)
    market_regime = Column(String(50), nullable=True)
    is_simulated = Column(Boolean, default=True, nullable=False)
    provenance = Column(String(20), default="SIMULATED", nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_sim_trade_strat_sym", "strategy_id", "symbol"),
    )


class PortfolioSnapshot(Base):
    """
    Periodic portfolio telemetry snapshot tracking margin, capital,
    drawdown, and daily risk consumption.
    """

    __tablename__ = "portfolio_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    snapshot_id = Column(String(50), unique=True, nullable=False, index=True)
    session_date = Column(String(10), index=True, nullable=False)  # YYYY-MM-DD in Asia/Kolkata
    total_capital = Column(Float, default=1000000.0, nullable=False)  # 10 Lakh INR default
    available_margin = Column(Float, default=1000000.0, nullable=False)
    allocated_margin = Column(Float, default=0.0, nullable=False)
    unrealized_pnl = Column(Float, default=0.0, nullable=False)
    realized_pnl = Column(Float, default=0.0, nullable=False)
    daily_loss_pct = Column(Float, default=0.0, nullable=False)
    drawdown_pct = Column(Float, default=0.0, nullable=False)
    open_positions_count = Column(Integer, default=0, nullable=False)
    open_orders_count = Column(Integer, default=0, nullable=False)
    total_trades_today = Column(Integer, default=0, nullable=False)
    is_simulated = Column(Boolean, default=True, nullable=False)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)


class StrategyPerformanceSnapshot(Base):
    """
    Strategy aggregate metrics snapshot.
    Enforces statistical sample size threshold disclosure (N >= 15).
    """

    __tablename__ = "strategy_performance_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    strategy_id = Column(String(50), index=True, nullable=False)
    as_of_date = Column(String(10), nullable=False)
    total_trades = Column(Integer, default=0, nullable=False)
    winning_trades = Column(Integer, default=0, nullable=False)
    losing_trades = Column(Integer, default=0, nullable=False)
    scratch_trades = Column(Integer, default=0, nullable=False)
    win_rate = Column(Float, default=0.0, nullable=False)
    profit_factor = Column(Float, default=0.0, nullable=False)
    expectancy = Column(Float, default=0.0, nullable=False)
    gross_profit = Column(Float, default=0.0, nullable=False)
    gross_loss = Column(Float, default=0.0, nullable=False)
    net_pnl = Column(Float, default=0.0, nullable=False)
    total_costs = Column(Float, default=0.0, nullable=False)
    max_drawdown = Column(Float, default=0.0, nullable=False)
    max_drawdown_pct = Column(Float, default=0.0, nullable=False)
    sharpe_ratio = Column(Float, default=0.0, nullable=False)
    sortino_ratio = Column(Float, default=0.0, nullable=False)
    avg_trade_pnl = Column(Float, default=0.0, nullable=False)
    avg_holding_time_minutes = Column(Float, default=0.0, nullable=False)
    is_sample_sufficient = Column(Boolean, default=False, nullable=False)
    regime_breakdown_json = Column(Text, default="{}", nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_strat_perf_unique", "strategy_id", "as_of_date", unique=True),
    )
