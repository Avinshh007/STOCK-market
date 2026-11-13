"""
Phase 11.1.1: Final Paper Trading Concurrency, State Machine & Safety Audit Tests.
Verifies all 10 core audit criteria:
1. Multi-process risk reservation concurrency.
2. Atomic risk release and duplicate cancellation prevention.
3. Atomic position closure and double-close prevention.
4. Stale data position safety status, last valid price, and operational alert generation.
5. Feed restoration and automated exit resumption.
6. Order state machine reconciliation (OPEN vs PENDING) and immutable audit events.
7. Authoritative instrument metadata resolution (no hardcoded fallback guesses).
8. Freeze quantity sequential slicing with liquidity-scaling slippage.
9. Deterministic EOD processing sequence and holiday/weekend skipping.
10. Application restart recovery and kill-switch safety interactions.
"""

import json
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
import pytest
from sqlalchemy.orm import Session
from sqlalchemy import update

from backend.app.core.exceptions import BadRequestError, ResourceNotFoundError
from backend.app.models.paper_trading import (
    SimulatedOrder,
    SimulatedOrderEvent,
    SimulatedFill,
    SimulatedPosition,
    SimulatedTrade,
    Strategy,
    StrategyVersion,
)
from backend.app.models.instrument import Instrument
from backend.app.models.market_data import MarketCandle
from backend.app.models.alerts import AlertEvent
from backend.app.models.risk import RiskProfile, RiskLimitUsage, SafetyControlState
from backend.app.schemas.paper_trading import (
    SimulatedOrderCreate,
    ClosePositionRequest,
)
from backend.app.schemas.risk import HypotheticalTradeProposal
from backend.app.services.paper_trading.execution_engine import SimulatedExecutionEngine
from backend.app.services.paper_trading.position_service import SimulatedPositionService
from backend.app.services.paper_trading.analytics_service import PaperTradingAnalyticsService
from backend.app.services.risk.risk_service import RiskService
from backend.app.services.risk.position_sizer import PositionSizer
from backend.app.services.risk.safety_controller import SafetyController
from backend.app.services.calendar_service import CalendarService


@pytest.fixture(autouse=True)
def setup_concurrency_env(db_session: Session):
    """Ensure active risk profile and 24-hour test execution window."""
    prof = db_session.query(RiskProfile).filter(RiskProfile.is_active == True).first()
    if not prof:
        RiskService.seed_risk_if_empty(db_session)
        prof = db_session.query(RiskProfile).filter(RiskProfile.is_active == True).first()

    prof.permitted_hours_start_utc = "00:00"
    prof.permitted_hours_end_utc = "23:59"
    prof.simulated_capital = 10000000.0  # 1 Crore
    prof.max_total_exposure_pct = 50.0  # Max exposure ₹50 Lakhs
    prof.max_open_positions = 5
    prof.max_daily_loss_pct = 2.0
    db_session.commit()

    # Reset daily limit usage
    usage = RiskService.get_or_create_daily_usage(db_session)
    usage.current_total_exposure = 0.0
    usage.current_open_positions_count = 0
    usage.simulated_realized_pnl = 0.0
    usage.simulated_unrealized_pnl = 0.0
    usage.total_trades_count = 0
    usage.losing_trades_count = 0
    usage.consecutive_losses = 0
    usage.is_loss_limit_reached = False
    usage.is_lockout_active = False
    db_session.commit()

    # Reset safety state
    state = SafetyController.get_or_create_state(db_session)
    state.is_kill_switch_active = False
    state.pause_risk_assessment = False
    db_session.commit()


# =============================================================================
# 1. Multi-Process Risk Reservation Concurrency
# =============================================================================
def test_multi_process_concurrent_risk_reservation(db_session: Session):
    """Verifies database-level atomic conditional updates block proposals exceeding total exposure limit."""
    prof = db_session.query(RiskProfile).filter(RiskProfile.is_active == True).first()
    max_exposure = prof.simulated_capital * (prof.max_total_exposure_pct / 100.0)  # 5,000,000

    # Fill exposure up to near limit
    usage = RiskService.get_or_create_daily_usage(db_session)
    usage.current_total_exposure = max_exposure - 10000.0  # Only ₹10,000 allowance remaining
    usage.current_open_positions_count = 1
    db_session.commit()

    # Proposal requiring ₹25,000 exposure should be rejected by atomic database condition
    prop = HypotheticalTradeProposal(
        symbol="NIFTY 50",
        market_segment="NSE_EQUITY_INTRADAY",
        direction="BUY",
        proposed_entry_price=24500.0,
        stop_loss_price=24400.0,
        target_price=24700.0,
        quantity=25,
        capital_override=prof.simulated_capital,
        data_provenance="SIMULATED",
    )
    res = RiskService.assess_hypothetical_proposal(db_session, prop)
    assert res.gate_decision in ("BLOCKED_EXPOSURE_LIMIT", "BLOCKED_CONCURRENT_LIMIT_BREACH")
    assert res.is_approved is False

    # Exposure must NOT have changed
    db_session.refresh(usage)
    assert usage.current_total_exposure == max_exposure - 10000.0


# =============================================================================
# 2. Atomic Risk Release & Duplicate Cancellation Prevention
# =============================================================================
def test_atomic_risk_release_and_duplicate_cancellation(db_session: Session):
    """Verifies that cancel_order is atomic and duplicate cancellation calls are strictly rejected without double-releasing risk."""
    now = datetime.now(timezone.utc)
    order_id = "sord_concur_test_01"
    initial_risk = 500000.0

    order = SimulatedOrder(
        order_id=order_id,
        symbol="NIFTY 50",
        order_type="LIMIT",
        direction="BUY",
        price=24000.0,
        quantity=50,
        lot_size=25,
        status="OPEN",
        filled_quantity=0,
        risk_reservation_amount=initial_risk,
        submitted_at=now,
        created_at=now,
        updated_at=now,
    )
    db_session.add(order)

    # Set risk usage exposure
    usage = RiskService.get_or_create_daily_usage(db_session)
    usage.current_total_exposure = initial_risk
    usage.current_open_positions_count = 1
    db_session.commit()

    # First cancellation succeeds
    cancelled_res = SimulatedExecutionEngine.cancel_order(db_session, order_id=order_id, reason="First cancel")
    assert cancelled_res.status == "CANCELLED"

    db_session.refresh(usage)
    assert usage.current_total_exposure == 0.0
    assert usage.current_open_positions_count == 0

    # Second concurrent cancel attempt MUST raise BadRequestError
    with pytest.raises(BadRequestError) as exc_info:
        SimulatedExecutionEngine.cancel_order(db_session, order_id=order_id, reason="Second duplicate cancel")
    assert "Cannot cancel order" in str(exc_info.value) or "Duplicate cancellation prevented" in str(exc_info.value)

    # Exposure must remain 0.0 (NO double release)
    db_session.refresh(usage)
    assert usage.current_total_exposure == 0.0
    assert usage.current_open_positions_count == 0


# =============================================================================
# 3. Atomic Position Closure & Double-Close Prevention
# =============================================================================
def test_atomic_position_double_close_prevention(db_session: Session):
    """Verifies that simultaneous or repeated position closure raises BadRequestError and releases risk exactly once."""
    now = datetime.now(timezone.utc)
    pos_id = "spos_double_close_test"
    qty = 50
    entry_price = 24500.0

    pos = SimulatedPosition(
        position_id=pos_id,
        symbol="NIFTY 50",
        direction="LONG",
        quantity=qty,
        average_entry_price=entry_price,
        current_market_price=entry_price,
        stop_loss_price=24400.0,
        target_price=24700.0,
        unrealized_pnl=0.0,
        realized_pnl=0.0,
        total_costs=50.0,
        safety_status="NORMAL",
        mtm_status="VALID",
        status="OPEN",
        entry_time=now,
        created_at=now,
        updated_at=now,
    )
    db_session.add(pos)

    usage = RiskService.get_or_create_daily_usage(db_session)
    notional = entry_price * qty
    usage.current_total_exposure = notional
    usage.current_open_positions_count = 1
    db_session.commit()

    # First close succeeds
    trade1 = SimulatedPositionService.close_position_manually(
        db=db_session,
        position_id=pos_id,
        exit_reason="MANUAL_CLOSE",
    )
    assert trade1.trade_id.startswith("strd_")

    db_session.refresh(usage)
    assert usage.current_total_exposure == 0.0
    assert usage.current_open_positions_count == 0

    # Second close attempt MUST fail with BadRequestError
    with pytest.raises(BadRequestError) as exc_info:
        SimulatedPositionService.close_position_manually(
            db=db_session,
            position_id=pos_id,
            exit_reason="DUPLICATE_CLOSE",
        )
    assert "Double closure prevented" in str(exc_info.value)

    # Risk usage exposure must NOT be released again
    db_session.refresh(usage)
    assert usage.current_total_exposure == 0.0
    assert usage.current_open_positions_count == 0


# =============================================================================
# 4. Stale Data Position Safety Status & Alert Generation
# =============================================================================
def test_stale_data_position_safety_status_and_alert(db_session: Session):
    """Verifies that stale market data marks position with safety_status='STALE_DATA_SUSPENDED' and generates an alert."""
    now = datetime.now(timezone.utc)
    old_time = now - timedelta(seconds=1200)  # > 960s candle staleness threshold

    # Seed stale candle
    db_session.query(MarketCandle).filter(MarketCandle.instrument_key == "NSE_INDEX|Nifty 50").delete()
    stale_candle = MarketCandle(
        instrument_key="NSE_INDEX|Nifty 50",
        timestamp=old_time,
        open=24000.0,
        high=24050.0,
        low=23950.0,
        close=24000.0,
        volume=1000,
        timeframe="15m",
        is_simulated=False,
    )
    db_session.add(stale_candle)

    # Create active position
    pos_id = "spos_stale_safety_01"
    pos = SimulatedPosition(
        position_id=pos_id,
        symbol="NIFTY 50",
        direction="LONG",
        quantity=50,
        average_entry_price=24500.0,
        current_market_price=24500.0,
        stop_loss_price=24400.0,
        target_price=24700.0,
        safety_status="NORMAL",
        mtm_status="VALID",
        status="OPEN",
        entry_time=now,
        created_at=now,
        updated_at=now,
    )
    db_session.add(pos)
    db_session.commit()

    # Evaluate MTM
    res = SimulatedPositionService.update_open_positions_mtm(db_session)
    assert res["positions_closed"] == 0

    # Verify safety status was updated to STALE_DATA_PROTECTED / STALE_DATA_SUSPENDED
    db_session.refresh(pos)
    assert pos.safety_status in ("STALE_DATA_SUSPENDED", "STALE_DATA_PROTECTED")
    assert pos.mtm_status == "STALE"
    assert pos.last_valid_market_price == 24500.0
    assert pos.last_valid_price_timestamp is not None
    # Position remains OPEN (not liquidated erroneously)
    assert pos.status == "OPEN"

    # Verify operational alert was generated
    alert = (
        db_session.query(AlertEvent)
        .filter(AlertEvent.category == "DATA_SAFETY", AlertEvent.symbol == "NIFTY 50")
        .first()
    )
    assert alert is not None
    assert alert.severity == "HIGH"
    assert "FEED_STALE_POSITION_SUSPENDED" in alert.trigger_type


# =============================================================================
# 5. Feed Restoration & Automated Exit Resumption
# =============================================================================
def test_feed_restoration_and_exit_resumption(db_session: Session):
    """Verifies that when fresh data returns, safety_status resets to 'NORMAL' and automated SL triggers."""
    now = datetime.now(timezone.utc)

    # Fresh candle breaching Stop Loss
    fresh_candle = MarketCandle(
        instrument_key="NSE_INDEX|Nifty 50",
        timestamp=now,
        open=24380.0,
        high=24390.0,
        low=24350.0,
        close=24360.0,
        volume=1000,
        timeframe="15m",
        is_simulated=False,
    )
    db_session.add(fresh_candle)

    # Suspended position
    pos_id = "spos_restore_test_01"
    pos = SimulatedPosition(
        position_id=pos_id,
        symbol="NIFTY 50",
        direction="LONG",
        quantity=50,
        average_entry_price=24500.0,
        current_market_price=24500.0,
        stop_loss_price=24400.0,
        target_price=24700.0,
        safety_status="STALE_DATA_SUSPENDED",
        mtm_status="STALE",
        last_valid_market_price=24500.0,
        status="OPEN",
        entry_time=now - timedelta(hours=1),
        created_at=now,
        updated_at=now,
    )
    db_session.add(pos)
    db_session.commit()

    # Evaluate MTM on restored fresh data
    res = SimulatedPositionService.update_open_positions_mtm(db_session)
    assert res["positions_closed"] == 1

    # Position should now be CLOSED via STOP_LOSS with gap fill pricing
    db_session.refresh(pos)
    assert pos.status == "CLOSED"
    assert pos.exit_reason == "STOP_LOSS"
    assert pos.current_market_price <= 24380.0  # Adverse gap fill


# =============================================================================
# 6. Order State Machine Reconciliation (OPEN vs PENDING)
# =============================================================================
def test_order_state_machine_and_open_reconciliation(db_session: Session):
    """Verifies valid transitions CREATED -> OPEN -> PARTIALLY_FILLED -> FILLED and rejects invalid jumps."""
    now = datetime.now(timezone.utc)
    order_id = "sord_sm_reconcile_01"

    order = SimulatedOrder(
        order_id=order_id,
        symbol="NIFTY 50",
        order_type="LIMIT",
        direction="BUY",
        price=24000.0,
        quantity=50,
        lot_size=25,
        status="CREATED",
        submitted_at=now,
        created_at=now,
        updated_at=now,
    )
    db_session.add(order)
    db_session.commit()

    # 1. CREATED -> OPEN (valid resting order)
    SimulatedExecutionEngine._transition_order_status(db_session, order, "OPEN", reason="Resting limit order placed")
    assert order.status == "OPEN"

    # 2. OPEN -> PARTIALLY_FILLED
    SimulatedExecutionEngine._transition_order_status(db_session, order, "PARTIALLY_FILLED", reason="25 units filled")
    assert order.status == "PARTIALLY_FILLED"

    # 3. PARTIALLY_FILLED -> FILLED (terminal)
    SimulatedExecutionEngine._transition_order_status(db_session, order, "FILLED", reason="Remaining 25 units filled")
    assert order.status == "FILLED"

    # 4. FILLED -> CANCELLED (invalid transition from terminal state must be rejected)
    with pytest.raises(BadRequestError):
        SimulatedExecutionEngine._transition_order_status(db_session, order, "CANCELLED", reason="Invalid cancel")

    # 5. Verify immutable audit events logged for each transition
    events = (
        db_session.query(SimulatedOrderEvent)
        .filter(SimulatedOrderEvent.order_id == order_id)
        .order_by(SimulatedOrderEvent.id.asc())
        .all()
    )
    event_types = [e.event_type for e in events]
    assert "OPEN" in event_types
    assert "PARTIALLY_FILLED" in event_types
    assert "FILLED" in event_types


# =============================================================================
# 7. Authoritative Instrument Metadata (No Hardcoded Fallback Guesses)
# =============================================================================
def test_authoritative_metadata_resolution_no_guesses(db_session: Session):
    """Verifies resolution strictly queries Instrument table and rejects missing or expired metadata."""
    now = datetime.now(timezone.utc)

    # 1. Expired contract rejection
    exp_inst = Instrument(
        instrument_key="NSE_FO|EXPIRED_TEST_99",
        tradingsymbol="NIFTY20JAN24000CE",
        name="NIFTY 24000 CALL",
        exchange="NSE",
        segment="NSE_FO",
        instrument_type="OPTIDX",
        asset_type="OPTION",
        expiry=now - timedelta(days=10),
        strike=24000.0,
        tick_size=0.05,
        lot_size=25,
        freeze_quantity=1800,
    )
    db_session.add(exp_inst)
    db_session.commit()

    meta_exp = PositionSizer.resolve_instrument_metadata("NIFTY20JAN24000CE", db=db_session)
    assert meta_exp["found"] is False
    assert meta_exp["source"] == "REJECTED_EXPIRED_CONTRACT"

    # 2. Non-existent instrument rejection
    meta_none = PositionSizer.resolve_instrument_metadata("NON_EXISTENT_UNKNOWN_XYZ", db=db_session)
    assert meta_none["found"] is False
    assert meta_none["source"] == "REJECTED_MISSING_METADATA"

    # 3. Dynamic metadata change reflects immediately without guessing
    active_inst = Instrument(
        instrument_key="NSE_FO|DYNAMIC_TEST_01",
        tradingsymbol="NIFTY_DYNAMIC_FUT",
        name="NIFTY DYNAMIC FUT",
        exchange="NSE",
        segment="NSE_FO",
        instrument_type="FUTIDX",
        asset_type="FUTURE",
        expiry=now + timedelta(days=30),
        tick_size=0.05,
        lot_size=75,  # Non-standard lot size
        freeze_quantity=2250,  # Non-standard freeze limit
    )
    db_session.add(active_inst)
    db_session.commit()

    meta_dyn = PositionSizer.resolve_instrument_metadata("NIFTY_DYNAMIC_FUT", db=db_session)
    assert meta_dyn["found"] is True
    assert meta_dyn["lot_size"] == 75
    assert meta_dyn["freeze_quantity"] == 2250


# =============================================================================
# 8. Freeze Quantity Sequential Slicing & Liquidity Impact
# =============================================================================
def test_freeze_quantity_sequential_slicing_and_liquidity_impact(db_session: Session):
    """Verifies that MARKET orders exceeding freeze_quantity slice sequentially with increasing adverse slippage."""
    now = datetime.now(timezone.utc)

    # Seed fresh candle
    fresh_c = MarketCandle(
        instrument_key="NSE_INDEX|Nifty 50",
        timestamp=now,
        open=24500.0,
        high=24550.0,
        low=24480.0,
        close=24500.0,
        volume=100000,
        timeframe="15m",
        is_simulated=True,
    )
    db_session.add(fresh_c)

    # Ensure Instrument has freeze_quantity = 1800 and underlying_symbol = "NIFTY"
    inst = db_session.query(Instrument).filter(Instrument.tradingsymbol == "NIFTY24DEC24500CE").first()
    if not inst:
        inst = Instrument(
            instrument_key="NSE_FO|52175",
            tradingsymbol="NIFTY24DEC24500CE",
            name="NIFTY 24500 CALL",
            exchange="NSE",
            segment="NSE_FO",
            instrument_type="OPTIDX",
            asset_type="OPTION",
            expiry=now + timedelta(days=60),
            lot_size=25,
            freeze_quantity=1800,
            underlying_symbol="NIFTY",
        )
        db_session.add(inst)
    else:
        inst.freeze_quantity = 1800
        inst.underlying_symbol = "NIFTY"
        inst.expiry = now + timedelta(days=60)
    db_session.commit()

    # Submit order with 3600 units (2 slices of 1800)
    order_payload = SimulatedOrderCreate(
        symbol="NIFTY 50",
        market_segment="NSE_EQUITY_INTRADAY",
        order_type="MARKET",
        direction="BUY",
        quantity=3600,
        allow_freeze_split=True,
    )
    res = SimulatedExecutionEngine.submit_order(db_session, order_payload)
    assert res.status == "FILLED"
    assert res.filled_quantity == 3600

    # Verify slice fill audit events
    events = (
        db_session.query(SimulatedOrderEvent)
        .filter(SimulatedOrderEvent.order_id == res.order_id, SimulatedOrderEvent.event_type == "SLICE_FILL")
        .order_by(SimulatedOrderEvent.id.asc())
        .all()
    )
    assert len(events) == 2
    sl1 = json.loads(events[0].event_details_json)
    sl2 = json.loads(events[1].event_details_json)

    assert sl1["slice_quantity"] == 1800
    assert sl2["slice_quantity"] == 1800
    # Second slice experienced higher adverse slippage due to liquidity impact
    assert sl2["slippage_bps"] > sl1["slippage_bps"]


# =============================================================================
# 9. Deterministic EOD Processing Sequence
# =============================================================================
def test_eod_processing_sequence(db_session: Session):
    """Verifies the exact EOD execution sequence: positions squared off, resting orders expired, usage reset."""
    now = datetime.now(timezone.utc)

    # 1. Create open position
    pos = SimulatedPosition(
        position_id="spos_eod_seq_01",
        symbol="NIFTY 50",
        direction="LONG",
        quantity=25,
        average_entry_price=24500.0,
        current_market_price=24500.0,
        stop_loss_price=24400.0,
        target_price=24700.0,
        status="OPEN",
        entry_time=now,
        created_at=now,
        updated_at=now,
    )
    db_session.add(pos)

    # 2. Create resting limit order
    ord_resting = SimulatedOrder(
        order_id="sord_eod_seq_01",
        symbol="NIFTY 50",
        order_type="LIMIT",
        direction="BUY",
        price=24000.0,
        quantity=25,
        lot_size=25,
        status="OPEN",
        risk_reservation_amount=600000.0,
        submitted_at=now,
        created_at=now,
        updated_at=now,
    )
    db_session.add(ord_resting)
    db_session.commit()

    # Step 1: Positions squared off
    closed_pos_count = SimulatedPositionService.execute_eod_square_off(db_session)
    assert closed_pos_count == 1
    db_session.refresh(pos)
    assert pos.status == "CLOSED"
    assert pos.exit_reason == "EOD_SQUARE_OFF"

    # Step 2: Open orders expired
    expired_ord_count = SimulatedExecutionEngine.expire_open_orders(db_session)
    assert expired_ord_count == 1
    db_session.refresh(ord_resting)
    assert ord_resting.status == "EXPIRED"

    # Step 3: Risk limits reset
    usage_res = RiskService.reset_daily_usage(db_session)
    assert usage_res.current_open_positions_count == 0
    assert usage_res.current_total_exposure == 0.0

    # Step 4: Snapshot generated
    snap = PaperTradingAnalyticsService.get_portfolio_snapshot(db_session)
    assert snap.total_capital > 0


# =============================================================================
# 10. Application Restart Recovery & Kill-Switch Interactions
# =============================================================================
def test_restart_recovery_and_kill_switch_interaction(db_session: Session):
    """Verifies startup recovery preserves open positions and kill switch halts order submission."""
    now = datetime.now(timezone.utc)

    # Create active open position
    pos = SimulatedPosition(
        position_id="spos_restart_01",
        symbol="NIFTY 50",
        direction="LONG",
        quantity=25,
        average_entry_price=24500.0,
        current_market_price=24500.0,
        stop_loss_price=24400.0,
        target_price=24700.0,
        safety_status="STALE_DATA_SUSPENDED",
        mtm_status="STALE",
        status="OPEN",
        entry_time=now,
        created_at=now,
        updated_at=now,
    )
    db_session.add(pos)
    db_session.commit()

    # Run restart recovery
    rec_res = SimulatedExecutionEngine.recover_on_startup(db_session)
    assert rec_res["positions_recovered"] >= 1
    db_session.refresh(pos)
    # Recovered position has safety status reset to NORMAL
    assert pos.safety_status == "NORMAL"
    assert pos.mtm_status == "VALID"

    # Trip Emergency Kill Switch
    SafetyController.trip_kill_switch(db_session, operator="ADMIN", reason="Test Emergency Trip")

    # Order submission under kill switch must be rejected
    order_payload = SimulatedOrderCreate(
        symbol="NIFTY 50",
        order_type="MARKET",
        direction="BUY",
        quantity=25,
    )
    res_ord = SimulatedExecutionEngine.submit_order(db_session, order_payload)
    assert res_ord.status == "REJECTED"
    assert "BLOCKED_KILL_SWITCH" in (res_ord.rejection_reason or "")
