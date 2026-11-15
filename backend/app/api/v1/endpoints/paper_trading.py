"""
REST API Endpoints for Phase 11: Strategy Management, Simulated Execution & Paper Trading Engine.
Provides complete interfaces for Strategy Builder CRUD, Strategy Signals, Order Book,
Open Position Monitoring, MTM Updates, Closed Trades, Performance Analytics, and Strategy Comparison.
Protected administrative and trade mutation endpoints enforce operator authorization.
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_operator, require_operator_role
from backend.app.models.operator import OperatorUser

require_operator = require_operator_role(["ADMIN"])
from backend.app.schemas.paper_trading import (
    StrategyCreate,
    StrategyUpdate,
    StrategyDuplicateRequest,
    StrategyResponse,
    StrategyVersionResponse,
    StrategySignalResponse,
    SignalEvaluationRequest,
    SimulatedOrderCreate,
    SimulatedOrderResponse,
    SimulatedPositionResponse,
    ClosePositionRequest,
    SimulatedTradeResponse,
    PortfolioSnapshotResponse,
    StrategyPerformanceResponse,
    StrategyComparisonRequest,
    StrategyComparisonResponse,
    OptionsExposureResponse,
    OptionContractSelectionRequest,
    OptionContractSelectionResponse,
    IntradayStrategyConfigSchema,
    IntradayStrategyConfigUpdate,
    IntradayOptionTradeItem,
    IntradayTradeEvaluationResponse,
    OptionsMonitorStatusResponse,
    OptionsMonitorControlRequest,
)
from backend.app.services.paper_trading.strategy_service import StrategyService
from backend.app.services.paper_trading.signal_engine import StrategySignalEngine
from backend.app.services.paper_trading.execution_engine import SimulatedExecutionEngine
from backend.app.services.paper_trading.position_service import SimulatedPositionService
from backend.app.services.paper_trading.analytics_service import PaperTradingAnalyticsService
from backend.app.services.paper_trading.options_risk import OptionsRiskManager
from backend.app.services.paper_trading.intraday_options_strategy import IntradayOptionsStrategyService
from backend.app.services.paper_trading.options_monitor_service import options_monitor
from backend.app.services.risk.risk_service import RiskService

router = APIRouter()


# --- Strategy Builder Endpoints ---

@router.get("/strategies", response_model=List[StrategyResponse])
def list_strategies(
    include_archived: bool = Query(False, description="Include archived strategies"),
    db: Session = Depends(get_db),
):
    """Lists configured trading strategies."""
    return StrategyService.list_strategies(db=db, include_archived=include_archived)


@router.post("/strategies", response_model=StrategyResponse, status_code=status.HTTP_201_CREATED)
def create_strategy(
    payload: StrategyCreate,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Creates a new user-defined strategy with version 1."""
    return StrategyService.create_strategy(db=db, payload=payload)


@router.get("/strategies/{strategy_id}", response_model=StrategyResponse)
def get_strategy(strategy_id: str, db: Session = Depends(get_db)):
    """Fetches details of a specific strategy."""
    return StrategyService.get_strategy(db=db, strategy_id=strategy_id)


@router.put("/strategies/{strategy_id}", response_model=StrategyResponse)
def update_strategy(
    strategy_id: str,
    payload: StrategyUpdate,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Updates strategy configuration; bumps version number if parameters are modified."""
    return StrategyService.update_strategy(db=db, strategy_id=strategy_id, payload=payload)


@router.post("/strategies/{strategy_id}/duplicate", response_model=StrategyResponse)
def duplicate_strategy(
    strategy_id: str,
    payload: StrategyDuplicateRequest,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Duplicates an existing strategy."""
    return StrategyService.duplicate_strategy(db=db, strategy_id=strategy_id, payload=payload)


@router.delete("/strategies/{strategy_id}", response_model=StrategyResponse)
def archive_strategy(
    strategy_id: str,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Archives a strategy (soft delete)."""
    return StrategyService.archive_strategy(db=db, strategy_id=strategy_id)


@router.get("/strategies/{strategy_id}/versions", response_model=List[StrategyVersionResponse])
def get_strategy_versions(strategy_id: str, db: Session = Depends(get_db)):
    """Returns version audit history for a strategy."""
    return StrategyService.get_strategy_versions(db=db, strategy_id=strategy_id)


# --- Strategy Signals Endpoints ---

@router.get("/signals", response_model=List[StrategySignalResponse])
def get_active_signals(
    symbol: Optional[str] = Query(None, description="Filter by instrument symbol"),
    strategy_id: Optional[str] = Query(None, description="Filter by strategy ID"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Returns recent and active strategy signals."""
    return StrategySignalEngine.get_active_signals(db=db, symbol=symbol, strategy_id=strategy_id, limit=limit)


@router.post("/signals/evaluate", response_model=List[StrategySignalResponse])
def evaluate_strategy_signals(
    payload: SignalEvaluationRequest,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Triggers signal evaluation across active strategies."""
    return StrategySignalEngine.evaluate_strategy_signals(
        db=db,
        strategy_id=payload.strategy_id,
        symbols=payload.symbols,
        force_evaluate=payload.force_evaluate,
    )


@router.post("/signals/{signal_id}/invalidate", response_model=StrategySignalResponse)
def invalidate_signal(
    signal_id: str,
    reason: str = Query("Operator manual invalidation", description="Reason for invalidating signal"),
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Marks an active signal as INVALIDATED."""
    sig = StrategySignalEngine.invalidate_signal(db=db, signal_id=signal_id, reason=reason)
    if not sig:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Signal '{signal_id}' not found.")
    return sig


# --- Simulated Orders Endpoints ---

@router.get("/orders", response_model=List[SimulatedOrderResponse])
def get_orders(
    status_filter: Optional[str] = Query(None, alias="status", description="Filter by order status"),
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    strategy_id: Optional[str] = Query(None, description="Filter by strategy ID"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Returns simulated orders in the order book."""
    return SimulatedExecutionEngine.get_orders(
        db=db, status=status_filter, symbol=symbol, strategy_id=strategy_id, limit=limit
    )


@router.post("/orders", response_model=SimulatedOrderResponse, status_code=status.HTTP_201_CREATED)
def submit_simulated_order(
    payload: SimulatedOrderCreate,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Submits a new simulated order with realistic execution friction and pre-trade risk evaluation."""
    return SimulatedExecutionEngine.submit_order(db=db, payload=payload)


@router.get("/orders/{order_id}", response_model=SimulatedOrderResponse)
def get_order_by_id(order_id: str, db: Session = Depends(get_db)):
    """Fetches details for a specific simulated order."""
    return SimulatedExecutionEngine.get_order_by_id(db=db, order_id=order_id)


@router.delete("/orders/{order_id}", response_model=SimulatedOrderResponse)
def cancel_order(
    order_id: str,
    reason: str = Query("Operator cancellation", description="Reason for cancellation"),
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Cancels an open or pending simulated order and releases reserved risk limits."""
    return SimulatedExecutionEngine.cancel_order(db=db, order_id=order_id, reason=reason)


@router.post("/orders/expire")
def expire_orders(
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Expires unfilled/partially filled simulated orders and releases risk reservations."""
    count = SimulatedExecutionEngine.expire_open_orders(db=db)
    return {"status": "SUCCESS", "orders_expired": count, "operator": current_op.username}


# --- Open Positions & Trades Endpoints ---

@router.get("/positions", response_model=List[SimulatedPositionResponse])
def get_open_positions(
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    strategy_id: Optional[str] = Query(None, description="Filter by strategy ID"),
    db: Session = Depends(get_db),
):
    """Returns all currently open simulated positions with real-time MTM."""
    return SimulatedPositionService.get_open_positions(db=db, symbol=symbol, strategy_id=strategy_id)


@router.post("/positions/{position_id}/close", response_model=SimulatedTradeResponse)
def close_position_manually(
    position_id: str,
    payload: ClosePositionRequest,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Manually closes an active simulated position (partially or fully)."""
    return SimulatedPositionService.close_position_manually(
        db=db,
        position_id=position_id,
        exit_reason=payload.exit_reason,
        limit_price=payload.limit_price,
        exit_quantity=payload.exit_quantity,
    )


@router.post("/positions/square-off")
def square_off_all_positions(
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """Mandatory square-off for all open positions."""
    count = SimulatedPositionService.execute_eod_square_off(db=db)
    RiskService.reset_daily_usage(db=db)
    return {"status": "SUCCESS", "positions_closed": count, "operator": current_op.username}


@router.get("/trades", response_model=List[SimulatedTradeResponse])
def get_closed_trades(
    strategy_id: Optional[str] = Query(None, description="Filter by strategy ID"),
    symbol: Optional[str] = Query(None, description="Filter by symbol"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    """Returns historical closed simulated trades with statutory ESTIMATED_NSE_v2 costs."""
    return SimulatedPositionService.get_trades(db=db, strategy_id=strategy_id, symbol=symbol, limit=limit)


# --- Portfolio & Performance Endpoints ---

@router.get("/portfolio", response_model=PortfolioSnapshotResponse)
def get_portfolio_snapshot(db: Session = Depends(get_db)):
    """Returns current simulated portfolio capital, margin, and drawdown snapshot."""
    return PaperTradingAnalyticsService.get_portfolio_snapshot(db=db)


@router.get("/performance/{strategy_id}", response_model=StrategyPerformanceResponse)
def get_strategy_performance(
    strategy_id: str,
    as_of_date: Optional[str] = Query(None, description="Filter by date YYYY-MM-DD"),
    db: Session = Depends(get_db),
):
    """Returns comprehensive performance telemetry for a specific strategy."""
    return PaperTradingAnalyticsService.calculate_strategy_performance(
        db=db, strategy_id=strategy_id, as_of_date=as_of_date
    )


@router.post("/compare", response_model=StrategyComparisonResponse)
def compare_strategies(payload: StrategyComparisonRequest, db: Session = Depends(get_db)):
    """Contrasts multiple strategies side-by-side under identical cost assumptions."""
    return PaperTradingAnalyticsService.compare_strategies(db=db, strategy_ids=payload.strategy_ids)


# --- Options Execution Safety & Exposure Endpoints (Stage 1) ---

@router.get("/options/exposure", response_model=OptionsExposureResponse)
def get_options_exposure(db: Session = Depends(get_db)):
    """Returns current options simultaneous premium exposure, reserved budget, and limits."""
    return OptionsRiskManager.calculate_options_exposure(db=db)


# --- Intraday Options Buying Strategy Endpoints (Stage 2) ---

@router.post("/options/select-contract", response_model=OptionContractSelectionResponse)
def select_option_contract(
    payload: OptionContractSelectionRequest,
    db: Session = Depends(get_db),
):
    """
    Converts validated market direction into an eligible long option contract.
    Enforces delta targets (0.40–0.55), ATM/OTM moneyness, and rejects unsupported commodities (MCX) or neutral bias.
    """
    return IntradayOptionsStrategyService.select_option_contract(
        db=db,
        underlying_symbol=payload.underlying_symbol,
        direction_override=payload.direction_override,
        target_delta_min=payload.target_delta_min,
        target_delta_max=payload.target_delta_max,
        allow_synthetic=payload.allow_synthetic,
    )


@router.get("/options/strategy-config", response_model=IntradayStrategyConfigSchema)
def get_intraday_strategy_config():
    """Returns current configurable settings and locked risk limits for Intraday Options Strategy."""
    return OptionsRiskManager.get_strategy_config()


@router.put("/options/strategy-config", response_model=IntradayStrategyConfigSchema)
def update_intraday_strategy_config(
    payload: IntradayStrategyConfigUpdate,
    current_op: OperatorUser = Depends(require_operator),
):
    """
    Updates configurable parameters for Intraday Options Strategy.
    Enforces strict rejection if an attempt is made to widen the planned ₹500 hard loss.
    """
    return OptionsRiskManager.update_strategy_config(payload.model_dump(exclude_unset=True))


@router.post("/options/evaluate-positions", response_model=IntradayTradeEvaluationResponse)
def evaluate_intraday_option_trades(
    force_price_update: Optional[dict] = None,
    current_time_ist: Optional[str] = Query(None, description="Simulated IST time HH:MM for testing cutoffs"),
    allow_momentum_run: bool = Query(True, description="Enable exceptional momentum mode for runners"),
    db: Session = Depends(get_db),
):
    """
    Evaluates open long option positions against the monetary trade-management rules:
    - ₹500 planned net hard loss threshold protective exit.
    - Configured normal profit target (₹1,000–₹2,000) or exceptional momentum mode activation.
    - Exceptional profit cap (+₹4,000 net).
    - Trailing stop ratcheted strictly in the favourable direction.
    - 15:15 IST mandatory square-off cutoff.
    """
    return IntradayOptionsStrategyService.evaluate_intraday_option_trades(
        db=db,
        force_price_update=force_price_update,
        current_time_ist=current_time_ist,
        allow_momentum_run=allow_momentum_run,
    )


@router.get("/options/active-trades", response_model=List[IntradayOptionTradeItem])
def get_active_intraday_option_trades(db: Session = Depends(get_db)):
    """Returns active intraday option trades with net P&L after ESTIMATED_NSE_v2 costs and trailing stops."""
    return IntradayOptionsStrategyService.get_active_intraday_trades(db=db)


@router.get("/options/monitor/status", response_model=OptionsMonitorStatusResponse)
def get_options_monitor_status(db: Session = Depends(get_db)):
    """
    Returns real-time operational status for the Automated Intraday Options Monitoring Service:
    - Status: RUNNING, STANDBY, DEGRADED, STOPPED
    - Leader election status & worker process ID
    - Cadence (monitoring interval vs price refresh frequency)
    - Data freshness & provenance
    - Monitored positions count, active protective thresholds, and latest triggers.
    """
    return options_monitor.get_status(db=db)


@router.post("/options/monitor/control", response_model=OptionsMonitorStatusResponse)
def control_options_monitor(
    payload: OptionsMonitorControlRequest,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    """
    Operator control endpoint to start, stop, pause, resume, adjust interval, or force evaluation.
    Requires operator administrative authorization.
    """
    return options_monitor.control_monitor(
        action=payload.action,
        monitoring_interval_seconds=payload.monitoring_interval_seconds,
        mode_override=payload.mode_override,
        db=db,
    )


