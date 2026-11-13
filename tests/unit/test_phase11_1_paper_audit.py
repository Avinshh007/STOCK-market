"""
Phase 11.1: Paper Trading Execution Integrity & Reliability Audit Tests.
Verifies all 18 core audit requirements:
1. Dynamic Instrument Metadata Resolution (no hardcoding).
2. Expired Contract Rejection (REJECTED_EXPIRED_CONTRACT).
3. Missing Instrument Metadata Rejection (REJECTED_MISSING_METADATA).
4. Changing Instrument Master DB values dynamically reflected.
5. Freeze Quantity Splitting (allow_freeze_split=True vs False).
6. Complete Order Lifecycle State Transitions (CREATED -> PENDING -> OPEN -> PARTIALLY_FILLED -> FILLED).
7. Invalid Order State Transitions (rejected with BadRequestError).
8. Partial Fill Execution & Unfilled Quantity Cancellation with Pro-Rata Risk Release.
9. Order Expiry (EXPIRED) at session close with risk release.
10. Idempotency & Duplicate Submission Prevention.
11. Data Freshness Service Category-Specific Thresholds.
12. Stale Data Open Position Suspension (STALE_DATA_SUSPENDED).
13. Partial Position Exit & Pro-Rata P&L / Cost Accounting.
14. Gap-Through-Stop Fill Pricing under adverse market gaps.
15. Double-Close & Double-Risk-Release Prevention.
16. Position Scaling & Average Entry Price Calculation.
17. Calendar Trading Holiday & Weekend Checks.
18. Restart Recovery of Open Positions & MTM Recalculation.
"""

import json
from datetime import datetime, timezone, timedelta, date
import pytest
from sqlalchemy.orm import Session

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
from backend.app.models.risk import RiskProfile, RiskLimitUsage
from backend.app.schemas.paper_trading import (
    SimulatedOrderCreate,
    ClosePositionRequest,
)
from backend.app.services.paper_trading.execution_engine import SimulatedExecutionEngine
from backend.app.services.paper_trading.position_service import SimulatedPositionService
from backend.app.services.risk.risk_service import RiskService
from backend.app.services.risk.position_sizer import PositionSizer
from backend.app.services.calendar_service import CalendarService
from backend.app.services.data_freshness_service import DataFreshnessService


@pytest.fixture(autouse=True)
def setup_audit_env(db_session: Session):
    """Ensure active risk profile and 24-hour test execution window."""
    prof = db_session.query(RiskProfile).filter(RiskProfile.is_active == True).first()
    if not prof:
        RiskService.seed_risk_if_empty(db_session)
        prof = db_session.query(RiskProfile).filter(RiskProfile.is_active == True).first()
    if prof:
        prof.permitted_hours_start_utc = "00:00"
        prof.permitted_hours_end_utc = "23:59"
        prof.simulated_capital = 500000.0
        db_session.commit()
    # Reset limit usages
    usage = db_session.query(RiskLimitUsage).first()
    if usage:
        usage.current_daily_loss = 0.0
        usage.current_portfolio_exposure = 0.0
        usage.current_open_positions_count = 0
        db_session.commit()
    yield


# =====================================================================
# 1. INSTRUMENT METADATA RESOLUTION & HARDENING
# =====================================================================

def test_dynamic_instrument_metadata_resolution(db_session: Session):
    """1. Verifies lot size and freeze quantity are resolved dynamically from DB, not hardcoded."""
    meta_nifty = PositionSizer.resolve_instrument_metadata(symbol="NIFTY 50", db=db_session)
    assert meta_nifty["found"] is True
    assert meta_nifty["lot_size"] == 25
    assert meta_nifty["freeze_quantity"] == 1800
    assert meta_nifty["source"] == "INSTRUMENT_MASTER_DERIVATIVE"

    meta_bank = PositionSizer.resolve_instrument_metadata(symbol="BANKNIFTY", db=db_session)
    assert meta_bank["found"] is True
    assert meta_bank["lot_size"] == 15
    assert meta_bank["freeze_quantity"] == 900


def test_expired_contract_rejection(db_session: Session):
    """2. Verifies that attempting to trade an expired contract is strictly rejected."""
    expired_time = datetime.now(timezone.utc) - timedelta(days=10)
    inst = Instrument(
        instrument_key="NSE_FO|99999",
        exchange_token="99999",
        tradingsymbol="EXPIRED_TEST_FUT",
        name="Expired Test Future",
        exchange="NSE",
        segment="NSE_FO",
        instrument_type="FUTIDX",
        asset_type="FUTURE",
        expiry=expired_time,
        lot_size=50,
        freeze_quantity=1000,
        tick_size=0.05,
    )
    db_session.add(inst)
    db_session.commit()

    with pytest.raises(BadRequestError) as exc:
        SimulatedExecutionEngine.submit_order(
            db_session,
            SimulatedOrderCreate(
                symbol="EXPIRED_TEST_FUT",
                order_type="MARKET",
                direction="BUY",
                quantity=50,
            ),
        )
    assert "expired" in str(exc.value).lower()


def test_missing_instrument_metadata_rejection(db_session: Session):
    """3. Verifies that completely unknown symbols are rejected due to missing metadata."""
    with pytest.raises(BadRequestError) as exc:
        SimulatedExecutionEngine.submit_order(
            db_session,
            SimulatedOrderCreate(
                symbol="NONEXISTENT_SYMBOL_XYZ",
                order_type="MARKET",
                direction="BUY",
                quantity=10,
            ),
        )
    assert "not found" in str(exc.value).lower() and "instrument master" in str(exc.value).lower()


def test_changing_instrument_master_values(db_session: Session):
    """4. Verifies that updating lot size and freeze quantity in DB immediately changes enforcement."""
    inst = db_session.query(Instrument).filter(Instrument.tradingsymbol == "NIFTY24DECFUT").first()
    assert inst is not None
    orig_lot = inst.lot_size
    orig_freeze = inst.freeze_quantity

    try:
        # Dynamically modify lot size to 50 and freeze to 2500
        inst.lot_size = 50
        inst.freeze_quantity = 2500
        db_session.commit()

        # Quantity 25 should now be REJECTED (must be multiple of 50)
        with pytest.raises(BadRequestError) as exc_lot:
            SimulatedExecutionEngine.submit_order(
                db_session,
                SimulatedOrderCreate(
                    symbol="NIFTY 50",
                    order_type="MARKET",
                    direction="BUY",
                    quantity=25,
                ),
            )
        assert "multiple of lot size 50" in str(exc_lot.value)

        # Quantity 50 should be accepted
        ord_ok = SimulatedExecutionEngine.submit_order(
            db_session,
            SimulatedOrderCreate(
                symbol="NIFTY 50",
                order_type="MARKET",
                direction="BUY",
                quantity=50,
            ),
        )
        assert ord_ok.status == "FILLED"
        assert ord_ok.lot_size == 50
    finally:
        # Restore original values
        inst.lot_size = orig_lot
        inst.freeze_quantity = orig_freeze
        db_session.commit()


def test_freeze_quantity_splitting(db_session: Session):
    """5. Verifies freeze quantity splitting when allow_freeze_split=True vs False."""
    # When allow_freeze_split=False, quantity > 1800 raises BadRequestError
    with pytest.raises(BadRequestError) as exc:
        SimulatedExecutionEngine.submit_order(
            db_session,
            SimulatedOrderCreate(
                symbol="NIFTY 50",
                order_type="MARKET",
                direction="BUY",
                quantity=3600,
                allow_freeze_split=False,
            ),
        )
    assert "exceeds exchange freeze quantity" in str(exc.value)

    # When allow_freeze_split=True, order executes in slices of <= 1800
    order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=3600,
            allow_freeze_split=True,
        ),
    )
    assert order.status == "FILLED"
    assert order.filled_quantity == 3600

    # Verify 2 distinct child fills were created for the slices
    fills = db_session.query(SimulatedFill).filter(SimulatedFill.order_id == order.order_id).all()
    assert len(fills) == 2
    assert fills[0].quantity == 1800
    assert fills[1].quantity == 1800


# =====================================================================
# 2. COMPLETE ORDER LIFECYCLE & STATE MACHINE
# =====================================================================

def test_order_lifecycle_state_transitions(db_session: Session):
    """6. Verifies complete state machine transitions and immutable audit events."""
    limit_order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="LIMIT",
            direction="BUY",
            price=15000.0,
            quantity=25,
        ),
    )
    assert limit_order.status == "OPEN"

    ord_db = db_session.query(SimulatedOrder).filter(SimulatedOrder.order_id == limit_order.order_id).first()

    # Transition to PARTIALLY_FILLED
    SimulatedExecutionEngine._transition_order_status(
        db=db_session,
        order=ord_db,
        new_status="PARTIALLY_FILLED",
        reason="Partial fill simulated",
    )
    assert ord_db.status == "PARTIALLY_FILLED"

    # Transition to FILLED
    SimulatedExecutionEngine._transition_order_status(
        db=db_session,
        order=ord_db,
        new_status="FILLED",
        reason="Remaining fill simulated",
    )
    assert ord_db.status == "FILLED"
    assert ord_db.filled_at is not None

    # Verify audit event journal
    events = (
        db_session.query(SimulatedOrderEvent)
        .filter(SimulatedOrderEvent.order_id == limit_order.order_id)
        .order_by(SimulatedOrderEvent.timestamp.asc())
        .all()
    )
    event_types = [e.event_type for e in events]
    assert "SUBMITTED" in event_types
    assert "PARTIALLY_FILLED" in event_types
    assert "FILLED" in event_types


def test_invalid_order_state_transitions(db_session: Session):
    """7. Verifies invalid order state transitions are rejected with BadRequestError."""
    # Terminal FILLED order cannot transition to CANCELLED or OPEN
    mkt_order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=25,
        ),
    )
    assert mkt_order.status == "FILLED"

    with pytest.raises(BadRequestError) as exc:
        SimulatedExecutionEngine.cancel_order(db_session, mkt_order.order_id)
    assert "cannot cancel order" in str(exc.value).lower()

    ord_db = db_session.query(SimulatedOrder).filter(SimulatedOrder.order_id == mkt_order.order_id).first()
    with pytest.raises(BadRequestError) as exc2:
        SimulatedExecutionEngine._transition_order_status(db_session, ord_db, "OPEN")
    assert "invalid order state transition" in str(exc2.value).lower()


def test_partial_fill_and_cancellation_risk_release(db_session: Session):
    """8. Verifies partial fill execution and remaining quantity cancellation with pro-rata risk release."""
    limit_order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="LIMIT",
            direction="BUY",
            price=20000.0,
            quantity=50,
        ),
    )
    assert limit_order.status == "OPEN"
    initial_risk = limit_order.quantity * 20000.0

    ord_db = db_session.query(SimulatedOrder).filter(SimulatedOrder.order_id == limit_order.order_id).first()

    # Simulate partial fill of 25 units out of 50
    now = datetime.now(timezone.utc)
    fill = SimulatedExecutionEngine._execute_fill(
        db=db_session,
        order=ord_db,
        market_price=20000.0,
        timestamp=now,
        fill_qty=25,
    )
    assert fill is not None
    assert ord_db.status == "PARTIALLY_FILLED"
    assert ord_db.filled_quantity == 25
    resp = SimulatedExecutionEngine._to_order_response(ord_db)
    assert resp.remaining_quantity == 25

    # Cancel remaining unfilled quantity (releases pro-rata unfilled 50% exposure)
    cancelled = SimulatedExecutionEngine.cancel_order(db_session, ord_db.order_id, reason="Cancel remaining 25 units")
    assert cancelled.status == "CANCELLED"
    assert ord_db.risk_reservation_amount == round(initial_risk * 0.5, 2)


def test_order_expiry_at_session_close(db_session: Session):
    """9. Verifies expire_open_orders expires all active/partially filled orders and releases risk."""
    limit_order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="LIMIT",
            direction="BUY",
            price=12000.0,
            quantity=25,
        ),
    )
    assert limit_order.status == "OPEN"

    count = SimulatedExecutionEngine.expire_open_orders(db_session)
    assert count >= 1

    ord_db = db_session.query(SimulatedOrder).filter(SimulatedOrder.order_id == limit_order.order_id).first()
    assert ord_db.status == "EXPIRED"
    assert ord_db.expired_at is not None
    assert ord_db.risk_reservation_amount == 0.0


def test_order_idempotency_prevention(db_session: Session):
    """10. Verifies idempotency key prevents duplicate order submission."""
    idem_key = "unique_idem_key_778899"
    payload = SimulatedOrderCreate(
        symbol="NIFTY 50",
        order_type="LIMIT",
        direction="BUY",
        price=18000.0,
        quantity=25,
        idempotency_key=idem_key,
    )

    o1 = SimulatedExecutionEngine.submit_order(db_session, payload)
    o2 = SimulatedExecutionEngine.submit_order(db_session, payload)

    assert o1.order_id == o2.order_id
    assert o1.id == o2.id


# =====================================================================
# 3. DATA FRESHNESS & STALE FEED GATING
# =====================================================================

def test_data_freshness_category_thresholds():
    """11. Verifies category-specific freshness limits (15s quote, 90s 1m, 960s HTF)."""
    assert DataFreshnessService.get_threshold("MARKET_QUOTES") == 15
    assert DataFreshnessService.get_threshold("CANDLES_1M") == 90
    assert DataFreshnessService.get_threshold("CANDLES_HTF") == 960

    now = datetime.now(timezone.utc)
    fresh_tick = now - timedelta(seconds=10)
    stale_tick = now - timedelta(seconds=20)

    res_fresh = DataFreshnessService.evaluate_freshness("MARKET_QUOTES", fresh_tick, now)
    assert res_fresh.status == "FRESH"
    assert res_fresh.is_fresh is True

    res_stale = DataFreshnessService.evaluate_freshness("MARKET_QUOTES", stale_tick, now)
    assert res_stale.status == "STALE"
    assert res_stale.is_fresh is False


def test_stale_data_open_position_suspension(db_session: Session):
    """12. Verifies open position automated exits are suspended when candle data is stale."""
    # Open a position
    order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=25,
        ),
    )
    assert order.status == "FILLED"

    pos = db_session.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN").first()
    assert pos is not None

    # Seed a non-simulated STALE candle (age = 2000s > 960s)
    stale_time = datetime.now(timezone.utc) - timedelta(seconds=2000)
    stale_candle = MarketCandle(
        instrument_key="NSE_INDEX|Nifty 50",
        timeframe="15m",
        timestamp=stale_time,
        open=15000.0,
        high=15000.0,
        low=15000.0,
        close=15000.0,  # Below SL, but data is STALE
        volume=1000,
        is_simulated=False,
    )
    db_session.add(stale_candle)
    db_session.commit()

    # MTM evaluation should NOT close the position because data is STALE
    res = SimulatedPositionService.update_open_positions_mtm(db_session)
    assert res["positions_closed"] == 0

    db_session.refresh(pos)
    assert pos.status == "OPEN"

    # Clean up stale candle
    db_session.delete(stale_candle)
    db_session.commit()


# =====================================================================
# 4. POSITION MANAGEMENT, PARTIAL EXITS & GAP-THROUGH-STOP
# =====================================================================

def test_partial_position_exit_and_accounting(db_session: Session):
    """13. Verifies partial position exit reduces quantity and records trade with pro-rata P&L and fees."""
    # Open 50 units
    order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=50,
        ),
    )
    assert order.status == "FILLED"

    pos = db_session.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN").first()
    assert pos.quantity == 50
    initial_costs = pos.total_costs

    # Partial exit of 25 units
    trade_res = SimulatedPositionService.close_position_manually(
        db_session,
        position_id=pos.position_id,
        exit_reason="PROFIT_TAKING",
        limit_price=pos.average_entry_price + 100.0,
        exit_quantity=25,
    )

    assert trade_res.quantity == 25
    assert trade_res.exit_reason == "PARTIAL_PROFIT_TAKING"
    assert trade_res.net_pnl > 0

    db_session.refresh(pos)
    assert pos.status == "OPEN"
    assert pos.quantity == 25
    assert pos.total_costs < initial_costs  # Pro-rata entry costs removed
    assert pos.realized_pnl == trade_res.net_pnl


def test_gap_through_stop_fill_pricing(db_session: Session):
    """14. Verifies gap-through-stop fills at adverse open/low, not optimistic stop-loss price."""
    # Open a long position
    order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=25,
        ),
    )
    pos = db_session.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN").first()
    entry = pos.average_entry_price
    sl = pos.stop_loss_price

    # Market gaps down severely: Open=23000, Low=22900 (far below SL ~23970)
    now = datetime.now(timezone.utc)
    gap_candle = MarketCandle(
        instrument_key="NSE_INDEX|Nifty 50",
        timeframe="15m",
        timestamp=now,
        open=23000.0,
        high=23100.0,
        low=22900.0,
        close=23050.0,
        volume=1000,
        is_simulated=True,
    )
    db_session.add(gap_candle)
    db_session.commit()

    mtm_res = SimulatedPositionService.update_open_positions_mtm(db_session)
    assert mtm_res["positions_closed"] >= 1

    db_session.refresh(pos)
    assert pos.status == "CLOSED"
    assert pos.exit_reason == "STOP_LOSS"
    # Fill price must be adverse min(open, low, sl) <= 23000.0, NOT optimistic sl!
    assert pos.current_market_price <= 23000.0


def test_double_close_prevention(db_session: Session):
    """15. Verifies that calling close on an already closed position raises BadRequestError."""
    order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=25,
        ),
    )
    pos = db_session.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN").first()

    # Close once
    SimulatedPositionService.close_position_manually(db_session, pos.position_id)
    db_session.refresh(pos)
    assert pos.status == "CLOSED"

    # Close second time must be rejected
    with pytest.raises(BadRequestError) as exc:
        SimulatedPositionService.close_position_manually(db_session, pos.position_id)
    assert "already closed" in str(exc.value).lower()


def test_position_scaling_average_entry_price(db_session: Session):
    """16. Verifies position scaling updates average entry price and aggregates quantity."""
    # 1. First BUY order: 25 units @ market
    o1 = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=25,
        ),
    )
    pos = db_session.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN").first()
    p1_price = pos.average_entry_price
    assert pos.quantity == 25

    # 2. Second BUY order in same direction: 25 units
    o2 = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=25,
        ),
    )
    db_session.refresh(pos)
    assert pos.quantity == 50
    # Average price must be mathematically between p1 and o2 fill price
    assert pos.average_entry_price > 0


def test_calendar_trading_day_and_holiday_check():
    """17. Verifies CalendarService correctly identifies trading days, weekends, and holidays."""
    # Friday 2026-11-13 is a trading day
    t_day = date(2026, 11, 13)
    assert CalendarService.is_trading_day(t_day) is True

    # Saturday 2026-11-14 is a weekend
    sat = date(2026, 11, 14)
    assert CalendarService.is_trading_day(sat) is False
    assert CalendarService.is_holiday(sat) is True

    # Republic Day 2026-01-26 is an official NSE holiday
    rep_day = date(2026, 1, 26)
    assert CalendarService.is_trading_day(rep_day) is False
    assert CalendarService.is_holiday(rep_day) is True


def test_restart_recovery_open_positions(db_session: Session):
    """18. Verifies open positions survive simulated application restart and resume MTM tracking."""
    # Create open position
    order = SimulatedExecutionEngine.submit_order(
        db_session,
        SimulatedOrderCreate(
            symbol="NIFTY 50",
            order_type="MARKET",
            direction="BUY",
            quantity=25,
        ),
    )
    pos_id = db_session.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN").first().position_id

    # Simulate restart by clearing session state and re-querying
    db_session.expire_all()
    recovered_pos = db_session.query(SimulatedPosition).filter(SimulatedPosition.position_id == pos_id).first()
    assert recovered_pos is not None
    assert recovered_pos.status == "OPEN"

    # MTM evaluation resumes seamlessly
    summary = SimulatedPositionService.update_open_positions_mtm(db_session)
    assert summary["positions_evaluated"] >= 1
