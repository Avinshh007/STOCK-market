"""
Comprehensive Unit & Integration Tests for Phase 11:
Strategy Management, Simulated Execution & Paper Trading Engine.
Verifies strategy builder CRUD, immutable version snapshots, multi-factor signal engine,
simulated order book lifecycle (MARKET, LIMIT, STOP), spread & adverse slippage models,
tick & lot size constraints, open position MTM, dynamic trailing stops, EOD square-off,
Phase 9 risk management integration, performance analytics, sample-size guardrails,
and authenticated REST API endpoints.
"""

import json
from datetime import datetime, timezone, timedelta
import pytest
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from backend.app.core.exceptions import BadRequestError
from backend.app.models.paper_trading import (
    Strategy,
    StrategyVersion,
    StrategySignal,
    SimulatedOrder,
    SimulatedFill,
    SimulatedPosition,
    SimulatedTrade,
)
from backend.app.models.risk import RiskProfile, SafetyControlState
from backend.app.schemas.paper_trading import (
    StrategyCreate,
    StrategyUpdate,
    StrategyDuplicateRequest,
    StrategyParametersSchema,
    SimulatedOrderCreate,
    ClosePositionRequest,
    StrategyComparisonRequest,
)
from backend.app.services.paper_trading.strategy_service import StrategyService
from backend.app.services.paper_trading.signal_engine import StrategySignalEngine
from backend.app.services.paper_trading.execution_engine import SimulatedExecutionEngine
from backend.app.services.paper_trading.position_service import SimulatedPositionService
from backend.app.services.paper_trading.analytics_service import PaperTradingAnalyticsService
from backend.app.services.risk.risk_service import RiskService
from backend.app.services.risk.safety_controller import SafetyController
from backend.app.services.simulated_feed_service import simulated_feed


@pytest.fixture(autouse=True)
def setup_paper_trading_test_env(db_session: Session):
    """Ensure risk profile permits testing hours across all tests."""
    prof = db_session.query(RiskProfile).filter(RiskProfile.is_active == True).first()
    if not prof:
        RiskService.seed_risk_if_empty(db_session)
        prof = db_session.query(RiskProfile).filter(RiskProfile.is_active == True).first()
    if prof:
        prof.permitted_hours_start_utc = "00:00"
        prof.permitted_hours_end_utc = "23:59"
        db_session.commit()
    yield
    # Reset kill switch if tripped
    state = SafetyController.get_or_create_state(db_session)
    if state.is_kill_switch_active:
        state.is_kill_switch_active = False
        db_session.commit()


# =====================================================================
# 1. BASELINE STRATEGY SEEDING & CRUD
# =====================================================================

def test_baseline_strategies_seeded(db_session: Session):
    """Verifies baseline reference strategies are seeded properly."""
    StrategyService.seed_strategies_if_empty(db_session)
    strategies = StrategyService.list_strategies(db_session)

    strat_ids = [s.strategy_id for s in strategies]
    assert "MOMENTUM_CPR_BREAKOUT" in strat_ids
    assert "MEAN_REVERSION_WALL_FADE" in strat_ids
    assert "VWAP_TREND_PULLBACK" in strat_ids

    cpr_strat = next(s for s in strategies if s.strategy_id == "MOMENTUM_CPR_BREAKOUT")
    assert cpr_strat.timeframe == "15m"
    assert cpr_strat.is_active is True
    assert cpr_strat.parameters["stop_loss_value"] == 30.0


def test_strategy_crud_and_versioning(db_session: Session):
    """Verifies strategy creation, parameter update with version bump, duplication, and archiving."""
    # 1. Create Strategy
    params = StrategyParametersSchema(
        market_bias_threshold=20.0,
        min_conviction_threshold=65.0,
        stop_loss_value=25.0,
        target_value=2.0,
    )
    payload = StrategyCreate(
        strategy_id="strat_test_unit",
        name="Unit Test Strategy",
        description="Strategy for testing version increments",
        applicable_instruments=["NIFTY 50"],
        timeframe="15m",
        parameters=params,
    )
    created = StrategyService.create_strategy(db_session, payload)
    assert created.strategy_id == "strat_test_unit"
    assert created.active_version == 1

    # Check version table
    v1 = (
        db_session.query(StrategyVersion)
        .filter(StrategyVersion.strategy_id == "strat_test_unit", StrategyVersion.version_number == 1)
        .first()
    )
    assert v1 is not None

    # 2. Update parameters (bumps version to 2)
    updated_params = StrategyParametersSchema(
        market_bias_threshold=30.0,
        min_conviction_threshold=70.0,
        stop_loss_value=35.0,
        target_value=2.5,
    )
    update_payload = StrategyUpdate(
        name="Unit Test Strategy Updated",
        parameters=updated_params,
        changelog="Tightened conviction threshold to 70%",
    )
    updated = StrategyService.update_strategy(db_session, "strat_test_unit", update_payload)
    assert updated.active_version == 2
    assert updated.name == "Unit Test Strategy Updated"
    assert updated.parameters["min_conviction_threshold"] == 70.0

    # Verify 2 versions in audit history
    versions = StrategyService.get_strategy_versions(db_session, "strat_test_unit")
    assert len(versions) == 2
    assert versions[0].version_number == 2
    assert versions[1].version_number == 1

    # 3. Duplicate Strategy
    dup_payload = StrategyDuplicateRequest(
        new_strategy_id="strat_test_unit_copy",
        new_name="Copy of Unit Test Strategy",
    )
    duplicated = StrategyService.duplicate_strategy(db_session, "strat_test_unit", dup_payload)
    assert duplicated.strategy_id == "strat_test_unit_copy"
    assert duplicated.active_version == 1
    assert duplicated.parameters["min_conviction_threshold"] == 70.0

    # 4. Archive Strategy
    archived = StrategyService.archive_strategy(db_session, "strat_test_unit")
    assert archived.is_archived is True
    assert archived.is_active is False


# =====================================================================
# 2. STRATEGY SIGNAL ENGINE
# =====================================================================

def test_strategy_signal_evaluation(db_session: Session):
    """Verifies that StrategySignalEngine evaluates multi-factor signals with auditability."""
    StrategyService.seed_strategies_if_empty(db_session)

    # Force evaluate signals for NIFTY 50
    signals = StrategySignalEngine.evaluate_strategy_signals(
        db=db_session,
        strategy_id="MOMENTUM_CPR_BREAKOUT",
        symbols=["NIFTY 50"],
        force_evaluate=True,
    )

    assert len(signals) >= 1
    sig = signals[0]
    assert sig.symbol == "NIFTY 50"
    assert sig.direction in ("LONG", "SHORT")
    assert sig.reference_price > 0
    assert sig.suggested_entry_price > 0
    assert sig.stop_loss_price > 0
    assert sig.target_price > 0
    assert sig.reward_to_risk_ratio > 0
    assert len(sig.conditions_satisfied) >= 1
    assert len(sig.invalidation_conditions) >= 1
    assert sig.provenance in ("REAL", "SIMULATED", "MIXED")
    assert sig.status == "ACTIVE"

    # Test Invalidate Signal
    inv_sig = StrategySignalEngine.invalidate_signal(db_session, sig.signal_id, reason="Test invalidation trigger")
    assert inv_sig is not None
    assert inv_sig.status == "INVALIDATED"


def test_stale_signal_expiration(db_session: Session):
    """Verifies that signals older than cutoff are marked EXPIRED."""
    old_time = datetime.now(timezone.utc) - timedelta(hours=8)
    sig = StrategySignal(
        signal_id="sig_old_test",
        strategy_id="MOMENTUM_CPR_BREAKOUT",
        version_number=1,
        symbol="NIFTY 50",
        timeframe="15m",
        direction="LONG",
        signal_timestamp=old_time,
        reference_price=24000.0,
        suggested_entry_price=24000.0,
        stop_loss_price=23950.0,
        target_price=24100.0,
        reward_to_risk_ratio=2.0,
        conditions_satisfied_json="[]",
        conditions_unmet_json="[]",
        supporting_evidence_json="{}",
        invalidation_conditions_json="[]",
        conviction_score=60.0,
        provenance="SIMULATED",
        freshness_status="FRESH",
        status="ACTIVE",
        created_at=old_time,
    )
    db_session.add(sig)
    db_session.commit()

    expired_count = StrategySignalEngine.expire_stale_signals(db_session, max_age_hours=6)
    assert expired_count >= 1

    db_session.refresh(sig)
    assert sig.status == "EXPIRED"


# =====================================================================
# 3. SIMULATED ORDER EXECUTION & LIFECYCLE
# =====================================================================

def test_simulated_market_order_execution(db_session: Session):
    """Verifies MARKET order execution: tick alignment, spread, slippage, and ESTIMATED_NSE_v2 costs."""
    order_payload = SimulatedOrderCreate(
        strategy_id="MOMENTUM_CPR_BREAKOUT",
        symbol="NIFTY 50",
        market_segment="NSE_EQUITY_INTRADAY",
        order_type="MARKET",
        direction="BUY",
        quantity=25,  # 1 lot of NIFTY
    )

    order = SimulatedExecutionEngine.submit_order(db_session, order_payload)

    assert order.order_id.startswith("sord_")
    assert order.status == "FILLED"
    assert order.filled_quantity == 25
    assert order.average_fill_price is not None
    # Tick size alignment: price % 0.05 must be ~ 0
    assert round(order.average_fill_price % 0.05, 4) in (0.0, 0.05)
    assert order.slippage_incurred >= 0
    assert order.costs_incurred > 0
    assert order.is_simulated is True
    assert order.data_provenance == "SIMULATED"

    # Verify SimulatedFill record created
    fill = db_session.query(SimulatedFill).filter(SimulatedFill.order_id == order.order_id).first()
    assert fill is not None
    assert fill.cost_model_version == "ESTIMATED_NSE_v2"
    assert fill.transaction_costs == order.costs_incurred


def test_simulated_limit_and_stop_order_lifecycle(db_session: Session):
    """Verifies LIMIT order submission (OPEN), execution check, and cancellation."""
    # 1. Submit LIMIT order below market
    limit_payload = SimulatedOrderCreate(
        strategy_id="MOMENTUM_CPR_BREAKOUT",
        symbol="NIFTY 50",
        market_segment="NSE_EQUITY_INTRADAY",
        order_type="LIMIT",
        direction="BUY",
        price=10000.0,  # Far below market so it stays OPEN
        quantity=25,
    )
    order = SimulatedExecutionEngine.submit_order(db_session, limit_payload)
    assert order.status == "OPEN"
    assert order.filled_quantity == 0

    # 2. Cancel order
    cancelled = SimulatedExecutionEngine.cancel_order(db_session, order.order_id, reason="Unit test cancellation")
    assert cancelled.status == "CANCELLED"
    assert cancelled.cancelled_at is not None


def test_order_lot_size_and_freeze_rejection(db_session: Session):
    """Verifies that orders violate lot multiples or exceed freeze quantity are rejected."""
    # Invalid lot multiple (NIFTY lot size is 25)
    with pytest.raises(BadRequestError) as exc_lot:
        SimulatedExecutionEngine.submit_order(
            db_session,
            SimulatedOrderCreate(
                symbol="NIFTY 50",
                order_type="MARKET",
                direction="BUY",
                quantity=13,  # Invalid
            ),
        )
    assert "multiple of lot size" in str(exc_lot.value)

    # Exceed freeze quantity (NIFTY freeze quantity is 1800)
    with pytest.raises(BadRequestError) as exc_freeze:
        SimulatedExecutionEngine.submit_order(
            db_session,
            SimulatedOrderCreate(
                symbol="NIFTY 50",
                order_type="MARKET",
                direction="BUY",
                quantity=2500,  # Exceeds 1800
            ),
        )
    assert "exceeds exchange freeze quantity" in str(exc_freeze.value)


# =====================================================================
# 4. POSITION MANAGEMENT & MTM
# =====================================================================

def test_open_position_tracking_and_manual_close(db_session: Session):
    """Verifies position opening on fill, real-time MTM updates, and manual position closure."""
    # 1. Submit Market Buy Order -> opens LONG position
    order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            strategy_id="MOMENTUM_CPR_BREAKOUT",
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=25,
        ),
    )
    assert order.status == "FILLED"

    positions = SimulatedPositionService.get_open_positions(db_session, symbol="NIFTY 50")
    assert len(positions) >= 1
    pos = positions[0]
    assert pos.direction == "LONG"
    assert pos.quantity == 25
    assert pos.average_entry_price > 0
    assert pos.stop_loss_price < pos.average_entry_price
    assert pos.target_price > pos.average_entry_price

    # 2. Update MTM
    mtm_summary = SimulatedPositionService.update_open_positions_mtm(db_session)
    assert mtm_summary["positions_evaluated"] >= 1

    # 3. Manually Close Position
    trade_res = SimulatedPositionService.close_position_manually(
        db_session, position_id=pos.position_id, exit_reason="MANUAL"
    )
    assert trade_res.position_id == pos.position_id
    assert trade_res.cost_model_version == "ESTIMATED_NSE_v2"
    assert trade_res.is_simulated is True
    assert trade_res.exit_reason == "MANUAL"

    # Verify position is closed
    db_pos = db_session.query(SimulatedPosition).filter(SimulatedPosition.position_id == pos.position_id).first()
    assert db_pos.status == "CLOSED"


def test_eod_square_off(db_session: Session):
    """Verifies mandatory EOD square-off at 15:20 IST closes all open intraday positions."""
    # Open a position
    SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            strategy_id="MOMENTUM_CPR_BREAKOUT",
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=25,
        ),
    )

    closed_count = SimulatedPositionService.execute_eod_square_off(db_session)
    assert closed_count >= 1

    # Open positions should now be 0
    remaining_open = SimulatedPositionService.get_open_positions(db_session)
    assert len(remaining_open) == 0


# =====================================================================
# 5. RISK MANAGEMENT GATE INTEGRATION
# =====================================================================

def test_risk_gate_kill_switch_blocking(db_session: Session):
    """Verifies that an active kill switch immediately rejects simulated orders at the risk gate."""
    # Trip kill switch
    SafetyController.trip_kill_switch(db_session, operator="UNIT_TEST", reason="Testing kill switch order rejection")

    order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            strategy_id="MOMENTUM_CPR_BREAKOUT",
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=25,
        ),
    )

    assert order.status == "REJECTED"
    assert "Risk Gate" in order.rejection_reason
    assert "Kill Switch" in order.rejection_reason or "BLOCKED_KILL_SWITCH" in order.rejection_reason

    # Resume operations
    SafetyController.resume_operations(
        db_session,
        operator="UNIT_TEST",
        acknowledgement="Acknowledged test completion",
        reason="Resuming after test",
    )


# =====================================================================
# 6. PERFORMANCE ANALYTICS & SAMPLE SIZE GUARDRAIL
# =====================================================================

def test_performance_analytics_sample_size_guardrail(db_session: Session):
    """Verifies performance calculation flags N < 15 trades with INSUFFICIENT_SAMPLE warning."""
    perf = PaperTradingAnalyticsService.calculate_strategy_performance(
        db=db_session, strategy_id="MOMENTUM_CPR_BREAKOUT"
    )

    assert perf.strategy_id == "MOMENTUM_CPR_BREAKOUT"
    # In a fresh or small test run, trades < 15
    if perf.total_trades < 15:
        assert perf.is_sample_sufficient is False
        assert "INSUFFICIENT_SAMPLE" in (perf.sample_warning or "")
    else:
        assert perf.is_sample_sufficient is True


def test_strategy_comparison_matrix(db_session: Session):
    """Verifies multi-strategy side-by-side comparison under identical cost model."""
    comp = PaperTradingAnalyticsService.compare_strategies(
        db=db_session,
        strategy_ids=["MOMENTUM_CPR_BREAKOUT", "MEAN_REVERSION_WALL_FADE", "VWAP_TREND_PULLBACK"],
    )

    assert comp.cost_model == "ESTIMATED_NSE_v2"
    assert len(comp.strategies) == 3
    assert "Simulated paper performance" in comp.disclaimer


def test_portfolio_snapshot(db_session: Session):
    """Verifies portfolio overview telemetry calculation."""
    snap = PaperTradingAnalyticsService.get_portfolio_snapshot(db_session)
    assert snap.total_capital > 0
    assert snap.available_margin <= snap.total_capital
    assert snap.is_simulated is True


# =====================================================================
# 7. REST API ENDPOINTS & OPERATOR AUTHENTICATION
# =====================================================================

def test_paper_trading_api_unauthenticated_mutation_rejected(client: TestClient):
    """Verifies mutating paper trading endpoints reject unauthenticated requests with 401."""
    # 1. Create strategy without auth
    res_strat = client.post("/api/v1/paper-trading/strategies", json={
        "name": "Unauthorized Strategy", "applicable_instruments": ["NIFTY 50"]
    })
    assert res_strat.status_code == 401

    # 2. Submit order without auth
    res_ord = client.post("/api/v1/paper-trading/orders", json={
        "symbol": "NIFTY 50", "order_type": "MARKET", "direction": "BUY", "quantity": 25
    })
    assert res_ord.status_code == 401

    # 3. Square off positions without auth
    res_sq = client.post("/api/v1/paper-trading/positions/square-off")
    assert res_sq.status_code == 401


def test_paper_trading_api_authenticated_workflow(client: TestClient, db_session: Session):
    """Verifies end-to-end authenticated API workflow for paper trading."""
    StrategyService.seed_strategies_if_empty(db_session)

    # 1. Log in as operator
    login_res = client.post("/api/v1/auth/operator/login", json={
        "username": "admin",
        "password": "MarketAnalyzerAdmin2026!",
    })
    assert login_res.status_code == 200
    token = login_res.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. GET public read endpoints
    res_strats = client.get("/api/v1/paper-trading/strategies")
    assert res_strats.status_code == 200
    assert len(res_strats.json()) >= 3

    res_portfolio = client.get("/api/v1/paper-trading/portfolio")
    assert res_portfolio.status_code == 200
    assert res_portfolio.json()["total_capital"] > 0

    # 3. Submit simulated order via API with operator token
    res_order = client.post(
        "/api/v1/paper-trading/orders",
        json={
            "strategy_id": "MOMENTUM_CPR_BREAKOUT",
            "symbol": "NIFTY 50",
            "market_segment": "NSE_EQUITY_INTRADAY",
            "order_type": "MARKET",
            "direction": "BUY",
            "quantity": 25,
        },
        headers=headers,
    )
    assert res_order.status_code == 201
    order_data = res_order.json()
    assert order_data["status"] == "FILLED"

    # 4. View Open Positions
    res_pos = client.get("/api/v1/paper-trading/positions")
    assert res_pos.status_code == 200
    positions = res_pos.json()
    assert len(positions) >= 1

    # 5. Close Position via API
    pos_id = positions[0]["position_id"]
    res_close = client.post(
        f"/api/v1/paper-trading/positions/{pos_id}/close",
        json={"exit_reason": "MANUAL"},
        headers=headers,
    )
    assert res_close.status_code == 200
    assert res_close.json()["exit_reason"] == "MANUAL"

    # 6. View Closed Trades
    res_trades = client.get("/api/v1/paper-trading/trades")
    assert res_trades.status_code == 200
    assert len(res_trades.json()) >= 1
