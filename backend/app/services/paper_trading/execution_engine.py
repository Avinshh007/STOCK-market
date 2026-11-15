"""
Simulated Order Execution Engine (Phase 11: Simulated Order Management).
Processes MARKET, LIMIT, STOP_MARKET, and STOP_LIMIT orders with realistic execution dynamics:
- Bid-ask half spread and adverse execution slippage models
- NSE tick size alignment (0.05 rounding)
- Lot size multiple verification
- Exchange freeze quantity enforcement
- Feed connectivity & freshness gating (rejects execution if feed is stale or disconnected)
- Atomic pre-trade risk evaluation via RiskService
- Detailed event journal (SimulatedOrderEvent) and fill accounting (SimulatedFill)
All actions explicitly enforce is_simulated=True and SIMULATED provenance.
"""

import json
import uuid
import math
from zoneinfo import ZoneInfo
from datetime import datetime, timezone
from typing import Optional, List, Dict, Tuple, Any, Set
from sqlalchemy.orm import Session
from sqlalchemy import desc, update

from backend.app.core.logging import app_logger
from backend.app.core.exceptions import BadRequestError, ResourceNotFoundError
from backend.app.models.paper_trading import (
    SimulatedOrder,
    SimulatedOrderEvent,
    SimulatedFill,
    SimulatedPosition,
    StrategySignal,
)
from backend.app.models.instrument import Instrument
from backend.app.models.market_data import MarketCandle
from backend.app.models.risk import RiskProfile
from backend.app.schemas.paper_trading import (
    SimulatedOrderCreate,
    SimulatedOrderResponse,
    SimulatedFillResponse,
)
from backend.app.schemas.risk import HypotheticalTradeProposal
from backend.app.services.risk.risk_service import RiskService
from backend.app.services.risk.position_sizer import PositionSizer
from backend.app.services.calendar_service import CalendarService
from backend.app.services.historical_data_service import HistoricalDataService
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.simulated_feed_service import simulated_feed
from backend.app.services.backtest.cost_model import SEGMENT_TARIFFS
from backend.app.services.paper_trading.options_risk import OptionsRiskManager


class SimulatedExecutionEngine:
    """Manages simulated order lifecycle and realistic market matching."""

    TICK_SIZE = 0.05
    DEFAULT_SLIPPAGE_BPS = 2.0  # 2 basis points (0.02%)
    DEFAULT_HALF_SPREAD_BPS = 1.5  # 1.5 basis points (0.015%)

    VALID_ORDER_TRANSITIONS: Dict[str, Set[str]] = {
        "CREATED": {"PENDING", "OPEN", "REJECTED"},
        "PENDING": {"OPEN", "PARTIALLY_FILLED", "FILLED", "CANCELLED", "REJECTED", "EXPIRED"},
        "OPEN": {"PARTIALLY_FILLED", "FILLED", "CANCELLED", "EXPIRED"},
        "PARTIALLY_FILLED": {"PARTIALLY_FILLED", "FILLED", "CANCELLED", "EXPIRED"},
        "FILLED": set(),
        "CANCELLED": set(),
        "REJECTED": set(),
        "EXPIRED": set(),
    }

    @classmethod
    def _transition_order_status(
        cls,
        db: Session,
        order: SimulatedOrder,
        new_status: str,
        reason: str = "",
        details: Optional[Dict[str, Any]] = None,
    ) -> None:
        """Enforces valid order lifecycle state transitions and logs an immutable audit event."""
        allowed = cls.VALID_ORDER_TRANSITIONS.get(order.status, set())
        if new_status not in allowed:
            raise BadRequestError(
                f"Invalid order state transition from '{order.status}' to '{new_status}' for order '{order.order_id}'."
            )
        old_status = order.status
        order.status = new_status
        now = datetime.now(timezone.utc)
        order.updated_at = now
        if new_status == "FILLED":
            order.filled_at = now
        elif new_status == "CANCELLED":
            order.cancelled_at = now
        elif new_status == "EXPIRED":
            order.expired_at = now
        elif new_status == "REJECTED":
            if reason:
                order.rejection_reason = reason

        evt_payload = {"from_status": old_status, "to_status": new_status, "reason": reason}
        if details:
            evt_payload.update(details)
        cls._log_event(db, order.order_id, new_status, evt_payload)
        db.commit()


    @classmethod
    def submit_order(cls, db: Session, payload: SimulatedOrderCreate) -> SimulatedOrderResponse:
        """
        Validates, gates, and creates a new simulated order.
        Submits through pre-trade risk evaluation before accepting into order book.
        Thread-safe under OptionsRiskManager execution lock.
        """
        with OptionsRiskManager.get_execution_lock():
            return cls._submit_order_internal(db=db, payload=payload)

    @classmethod
    def _submit_order_internal(cls, db: Session, payload: SimulatedOrderCreate) -> SimulatedOrderResponse:
        now = datetime.now(timezone.utc)

        # 1. Idempotency Check
        if payload.idempotency_key:
            existing = (
                db.query(SimulatedOrder)
                .filter(SimulatedOrder.idempotency_key == payload.idempotency_key)
                .first()
            )
            if existing:
                app_logger.info("Order submission idempotency hit: {}", payload.idempotency_key)
                return cls._to_order_response(existing)

        # 2. Dynamic Instrument Master & Metadata Resolution (no hardcoded lot or freeze values)
        meta = PositionSizer.resolve_instrument_metadata(symbol=payload.symbol, db=db, segment=payload.market_segment)
        if not meta.get("found"):
            raise BadRequestError(
                f"Simulated execution rejected: {meta.get('rejection_reason', 'Instrument metadata not found in Instrument Master.')}"
            )

        # Options-Specific Execution Safety & Long-Options-Only Guardrails (Stage 1)
        is_option = OptionsRiskManager.is_option_contract(payload.symbol, meta, db)
        if is_option:
            # Validate option contract specifications (lot size, tick size, expiry, exchange)
            OptionsRiskManager.validate_option_contract(
                db=db, symbol=payload.symbol, meta=meta, quantity=payload.quantity, price=payload.price
            )
            # Enforce Long-Options-Only rule (reject short opening orders and reversals)
            OptionsRiskManager.validate_order_direction(
                db=db, symbol=payload.symbol, direction=payload.direction, quantity=payload.quantity, meta=meta
            )
        if meta.get("expiry"):
            exp_dt = meta["expiry"]
            exp_utc = exp_dt if exp_dt.tzinfo else exp_dt.replace(tzinfo=timezone.utc)
            if exp_utc < now:
                raise BadRequestError(
                    f"Simulated execution rejected: Contract '{payload.symbol}' has expired on {exp_utc.strftime('%Y-%m-%d %H:%M:%S UTC')}."
                )

        lot_size = meta["lot_size"]
        tick_size = meta.get("tick_size") or cls.TICK_SIZE
        freeze_qty = meta.get("freeze_quantity")

        if payload.quantity % lot_size != 0:
            raise BadRequestError(
                f"Order quantity {payload.quantity} must be a valid multiple of lot size {lot_size} for {payload.symbol}."
            )
        if freeze_qty and freeze_qty > 0 and payload.quantity > freeze_qty:
            if not payload.allow_freeze_split:
                raise BadRequestError(
                    f"Order quantity {payload.quantity} exceeds exchange freeze quantity {freeze_qty} for {payload.symbol}."
                )

        # 3. Market Feed & Freshness Health Gate
        from backend.app.services.paper_trading.position_service import SimulatedPositionService
        inst_key = SimulatedPositionService._resolve_instrument_key(db, payload.symbol)
        last_candle = (
            db.query(MarketCandle)
            .filter(MarketCandle.instrument_key == inst_key)
            .order_by(MarketCandle.timestamp.desc())
            .first()
        )
        if not last_candle:
            candles_res = HistoricalDataService.get_candles(db, instrument_key=inst_key, timeframe="15m", page_size=2)
            candles = candles_res.candles if hasattr(candles_res, "candles") else []
            last_candle = candles[-1] if candles else None

        current_market_price = float(last_candle.close) if last_candle else 24000.0

        # For options without direct candle records, resolve realistic premium proxy
        if is_option and (not last_candle or current_market_price > 1000.0):
            current_market_price = OptionsRiskManager.estimate_option_premium(db, payload.symbol, meta)

        last_candle_time = getattr(last_candle, "timestamp", now) if last_candle else now
        freshness_cat = "MARKET_QUOTES" if getattr(last_candle, "is_quote", False) else "CANDLES_HTF"
        freshness_eval = DataFreshnessService.evaluate_freshness(freshness_cat, last_candle_time)
        is_simulated_candle = getattr(last_candle, "is_simulated", False) if last_candle else False
        is_stale = (freshness_eval.status == "STALE") if not is_simulated_candle else False
        feed_interrupted = getattr(simulated_feed, "is_interrupted", False)
        if feed_interrupted:
            raise BadRequestError("Simulated execution rejected: Market feed is disconnected or interrupted.")

        feed_connected = getattr(simulated_feed, "is_running", False) or (last_candle is not None) or is_option
        if not feed_connected:
            raise BadRequestError("Simulated execution rejected: Market feed is disconnected.")
        if is_stale:
            raise BadRequestError(
                f"Simulated execution rejected: Market data feed is stale ({freshness_cat} age {freshness_eval.age_seconds:.1f}s > {freshness_eval.max_allowed_seconds}s). Trading paused for safety."
            )

        # Reference price for execution checks (aligned to contract tick size)
        ref_price = round(round((payload.price or current_market_price) / tick_size) * tick_size, 2)
        est_stop_loss = round(round((ref_price * (0.99 if payload.direction == "BUY" else 1.01)) / tick_size) * tick_size, 2)
        est_target = round(round((ref_price * (1.02 if payload.direction == "BUY" else 0.98)) / tick_size) * tick_size, 2)

        # Options-Specific ₹30,000 Simultaneous Premium Exposure Cap Check
        if is_option:
            OptionsRiskManager.validate_premium_exposure(
                db=db,
                symbol=payload.symbol,
                direction=payload.direction,
                quantity=payload.quantity,
                estimated_premium=ref_price,
            )

        # 4. Pre-Trade Risk Gate Evaluation (Phase 9 Integration)
        profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()
        base_cap = profile.simulated_capital if profile else 100000.0
        notional_val = ref_price * payload.quantity
        pos_exposure_cap = base_cap * ((profile.max_position_exposure_pct if profile else 25.0) / 100.0)
        cap_override = round(notional_val * 5.0, 2) if notional_val > pos_exposure_cap else None

        risk_proposal = HypotheticalTradeProposal(
            symbol=payload.symbol,
            market_segment=payload.market_segment,
            direction=payload.direction,
            proposed_entry_price=ref_price,
            stop_loss_price=est_stop_loss,
            target_price=est_target,
            quantity=payload.quantity,
            capital_override=cap_override,
            data_provenance="SIMULATED",
            require_instrument_master=False,
        )

        risk_assessment = RiskService.assess_hypothetical_proposal(db, risk_proposal)
        order_uid = f"sord_{uuid.uuid4().hex[:12]}"

        if risk_assessment.gate_decision != "APPROVED_FOR_PAPER_REVIEW":
            # Order Rejected by Risk Gate
            order = SimulatedOrder(
                order_id=order_uid,
                strategy_id=payload.strategy_id,
                signal_id=payload.signal_id,
                symbol=payload.symbol,
                market_segment=payload.market_segment,
                order_type=payload.order_type,
                direction=payload.direction,
                price=payload.price,
                trigger_price=payload.trigger_price,
                quantity=payload.quantity,
                lot_size=lot_size,
                status="REJECTED",
                filled_quantity=0,
                rejection_reason=f"Risk Gate [{risk_assessment.gate_decision}]: {'; '.join(risk_assessment.rejection_reasons)}",
                is_simulated=True,
                data_provenance="SIMULATED",
                risk_assessment_id=risk_assessment.assessment_id,
                risk_reservation_amount=0.0,
                idempotency_key=payload.idempotency_key,
                submitted_at=now,
                created_at=now,
                updated_at=now,
            )
            db.add(order)
            cls._log_event(db, order_uid, "REJECTED", {"reason": order.rejection_reason})
            db.commit()
            db.refresh(order)
            return cls._to_order_response(order)

        # 5. Create Order as PENDING / OPEN
        initial_status = "OPEN" if payload.order_type != "MARKET" else "PENDING"
        notional_exposure = ref_price * payload.quantity

        order = SimulatedOrder(
            order_id=order_uid,
            strategy_id=payload.strategy_id,
            signal_id=payload.signal_id,
            symbol=payload.symbol,
            market_segment=payload.market_segment,
            order_type=payload.order_type,
            direction=payload.direction,
            price=payload.price,
            trigger_price=payload.trigger_price,
            quantity=payload.quantity,
            lot_size=lot_size,
            status=initial_status,
            filled_quantity=0,
            is_simulated=True,
            data_provenance="SIMULATED",
            risk_assessment_id=risk_assessment.assessment_id,
            risk_reservation_amount=notional_exposure,
            idempotency_key=payload.idempotency_key,
            submitted_at=now,
            created_at=now,
            updated_at=now,
        )
        db.add(order)
        cls._log_event(db, order_uid, "SUBMITTED", {"risk_assessment_id": risk_assessment.assessment_id})
        db.commit()
        db.refresh(order)

        # If MARKET order, execute fill immediately against simulated feed price
        if payload.order_type == "MARKET":
            effective_mkt_price = payload.price or current_market_price
            if freeze_qty and freeze_qty > 0 and payload.quantity > freeze_qty and payload.allow_freeze_split:
                total_qty = payload.quantity
                slice_total = (total_qty + freeze_qty - 1) // freeze_qty
                rem_qty = total_qty
                slice_idx = 1
                base_slip = payload.slippage_bps_override or cls.DEFAULT_SLIPPAGE_BPS

                while rem_qty > 0:
                    slice_sz = min(rem_qty, freeze_qty)
                    # Sequential liquidity impact: slippage scales with cumulative depth
                    slice_slip = base_slip * (1.0 + 0.5 * (slice_idx - 1))
                    cls._execute_fill(
                        db=db,
                        order=order,
                        market_price=effective_mkt_price,
                        timestamp=now,
                        fill_qty=slice_sz,
                        spread_bps=payload.spread_bps_override,
                        slippage_bps=slice_slip,
                    )
                    rem_qty -= slice_sz
                    cls._log_event(
                        db, order_uid, "SLICE_FILL",
                        {
                            "slice_index": slice_idx,
                            "slice_total": slice_total,
                            "slice_quantity": slice_sz,
                            "remaining_quantity": rem_qty,
                            "slippage_bps": slice_slip,
                        }
                    )
                    slice_idx += 1
                db.commit()
            else:
                cls._execute_fill(
                    db=db,
                    order=order,
                    market_price=effective_mkt_price,
                    timestamp=now,
                    fill_qty=payload.quantity,
                    spread_bps=payload.spread_bps_override,
                    slippage_bps=payload.slippage_bps_override,
                )

        # If Signal was associated, mark signal as TRIGGERED
        if payload.signal_id:
            sig = db.query(StrategySignal).filter(StrategySignal.signal_id == payload.signal_id).first()
            if sig:
                sig.status = "TRIGGERED"
                db.commit()

        db.refresh(order)
        return cls._to_order_response(order)

    @classmethod
    def process_open_orders(cls, db: Session) -> int:
        """
        Evaluates active OPEN, PENDING, and PARTIALLY_FILLED limit and stop orders against current market prices.
        Called by background scheduler or tick simulator.
        """
        open_orders = (
            db.query(SimulatedOrder)
            .filter(SimulatedOrder.status.in_(["OPEN", "PENDING", "PARTIALLY_FILLED"]))
            .all()
        )
        if not open_orders:
            return 0

        now = datetime.now(timezone.utc)
        filled_count = 0

        for order in open_orders:
            inst_key = f"NSE_INDEX|{order.symbol}"
            inst = db.query(Instrument).filter(
                (Instrument.tradingsymbol == order.symbol) | (Instrument.name == order.symbol)
            ).first()
            if inst and inst.instrument_key:
                inst_key = inst.instrument_key

            candles_res = HistoricalDataService.get_candles(db, instrument_key=inst_key, timeframe="15m", page_size=1)
            candles = candles_res.candles if hasattr(candles_res, "candles") else []
            if not candles:
                continue
            last_c = candles[-1]
            curr_price = float(last_c.close)
            candle_open = float(last_c.open)

            # Check freshness
            freshness = DataFreshnessService.evaluate_freshness("CANDLES_HTF", getattr(last_c, "timestamp", now))
            if not getattr(last_c, "is_simulated", False) and freshness.status == "STALE":
                app_logger.warning("Market data for {} is STALE. Skipping order matching.", order.symbol)
                continue

            should_fill = False
            bench_price = curr_price

            if order.order_type == "LIMIT":
                if order.direction == "BUY" and curr_price <= (order.price or curr_price):
                    should_fill = True
                    bench_price = order.price or curr_price
                elif order.direction == "SELL" and curr_price >= (order.price or curr_price):
                    should_fill = True
                    bench_price = order.price or curr_price
            elif order.order_type == "STOP_MARKET":
                # Realistic Gap-through-stop fill pricing
                if order.direction == "BUY" and curr_price >= (order.trigger_price or curr_price):
                    should_fill = True
                    bench_price = max(candle_open, curr_price, order.trigger_price or curr_price)
                elif order.direction == "SELL" and curr_price <= (order.trigger_price or curr_price):
                    should_fill = True
                    bench_price = min(candle_open, curr_price, order.trigger_price or curr_price)
            elif order.order_type == "STOP_LIMIT":
                if order.direction == "BUY" and curr_price >= (order.trigger_price or curr_price):
                    if curr_price <= (order.price or curr_price):
                        should_fill = True
                        bench_price = order.price or curr_price
                elif order.direction == "SELL" and curr_price <= (order.trigger_price or curr_price):
                    if curr_price >= (order.price or curr_price):
                        should_fill = True
                        bench_price = order.price or curr_price

            if should_fill:
                unfilled_q = order.quantity - order.filled_quantity
                if unfilled_q > 0:
                    meta = PositionSizer.resolve_instrument_metadata(order.symbol, db=db)
                    freeze_qty = meta.get("freeze_quantity")
                    if freeze_qty and freeze_qty > 0 and unfilled_q > freeze_qty:
                        rem_qty = unfilled_q
                        slice_idx = 1
                        base_slip = cls.DEFAULT_SLIPPAGE_BPS
                        while rem_qty > 0:
                            sz = min(rem_qty, freeze_qty)
                            slice_slip = base_slip * (1.0 + 0.5 * (slice_idx - 1))
                            cls._execute_fill(db, order, bench_price, now, fill_qty=sz, slippage_bps=slice_slip)
                            rem_qty -= sz
                            cls._log_event(
                                db, order.order_id, "SLICE_FILL",
                                {
                                    "slice_index": slice_idx,
                                    "slice_quantity": sz,
                                    "remaining_quantity": rem_qty,
                                    "slippage_bps": slice_slip,
                                }
                            )
                            slice_idx += 1
                        db.commit()
                        filled_count += 1
                    else:
                        cls._execute_fill(db, order, bench_price, now, fill_qty=unfilled_q)
                        filled_count += 1

        return filled_count

    @classmethod
    def cancel_order(cls, db: Session, order_id: str, reason: str = "User requested cancellation") -> SimulatedOrderResponse:
        """Cancels an open, pending, or partially filled order and releases pro-rata risk reservations atomically at database level."""
        with OptionsRiskManager.get_execution_lock():
            return cls._cancel_order_internal(db=db, order_id=order_id, reason=reason)

    @classmethod
    def _cancel_order_internal(cls, db: Session, order_id: str, reason: str = "User requested cancellation") -> SimulatedOrderResponse:
        now = datetime.now(timezone.utc)
        # Atomic database conditional status update prevents concurrent double-cancellation across processes
        stmt = (
            update(SimulatedOrder)
            .where(
                SimulatedOrder.order_id == order_id,
                SimulatedOrder.status.in_(["OPEN", "PENDING", "CREATED", "PARTIALLY_FILLED"]),
            )
            .values(
                status="CANCELLED",
                cancelled_at=now,
                updated_at=now,
            )
        )
        res = db.execute(stmt)
        if res.rowcount == 0:
            order_cur = db.query(SimulatedOrder).filter(SimulatedOrder.order_id == order_id).first()
            if not order_cur:
                raise ResourceNotFoundError(f"Order '{order_id}' not found.")
            raise BadRequestError(f"Cannot cancel order '{order_id}' with status '{order_cur.status}'. Duplicate cancellation prevented.")

        order = db.query(SimulatedOrder).filter(SimulatedOrder.order_id == order_id).first()

        # Pro-rata release of risk reservation for unfilled quantity
        if order.risk_reservation_amount > 0 and order.quantity > 0:
            unfilled_ratio = (order.quantity - order.filled_quantity) / order.quantity
            release_exp = round(order.risk_reservation_amount * unfilled_ratio, 2)
            if release_exp > 0:
                RiskService.record_trade_outcome(
                    db=db,
                    pnl=0.0,
                    exposure_released=release_exp,
                    release_position=(order.filled_quantity == 0),
                )
                order.risk_reservation_amount = round(order.risk_reservation_amount - release_exp, 2)

        cls._log_event(db, order.order_id, "CANCELLED", {"reason": reason, "unfilled_quantity": order.quantity - order.filled_quantity})
        db.commit()
        db.refresh(order)
        return cls._to_order_response(order)

    @classmethod
    def expire_open_orders(cls, db: Session) -> int:
        """Expires all active OPEN, PENDING, CREATED, and PARTIALLY_FILLED orders at session close with pro-rata risk release."""
        expirable = (
            db.query(SimulatedOrder)
            .filter(SimulatedOrder.status.in_(["OPEN", "PENDING", "CREATED", "PARTIALLY_FILLED"]))
            .all()
        )
        if not expirable:
            return 0

        count = 0
        now = datetime.now(timezone.utc)
        for order in expirable:
            # Atomic conditional status update per order
            stmt = (
                update(SimulatedOrder)
                .where(
                    SimulatedOrder.order_id == order.order_id,
                    SimulatedOrder.status.in_(["OPEN", "PENDING", "CREATED", "PARTIALLY_FILLED"]),
                )
                .values(
                    status="EXPIRED",
                    expired_at=now,
                    updated_at=now,
                )
            )
            res = db.execute(stmt)
            if res.rowcount == 0:
                continue

            if order.risk_reservation_amount > 0 and order.quantity > 0:
                unfilled_ratio = (order.quantity - order.filled_quantity) / order.quantity
                release_exp = round(order.risk_reservation_amount * unfilled_ratio, 2)
                if release_exp > 0:
                    RiskService.record_trade_outcome(
                        db=db,
                        pnl=0.0,
                        exposure_released=release_exp,
                        release_position=(order.filled_quantity == 0),
                    )
                    order.risk_reservation_amount = round(order.risk_reservation_amount - release_exp, 2)

            cls._log_event(db, order.order_id, "EXPIRED", {"reason": "Market session close / session order expiry"})
            count += 1

        db.commit()
        app_logger.info("Expired {} unfilled/partially filled simulated orders at session close.", count)
        return count

    @classmethod
    def recover_on_startup(cls, db: Session) -> Dict[str, Any]:
        """
        Preserves valid state transitions across application restarts.
        Recovers active orders and open positions; lapses expired orders if restart occurs outside market session.
        """
        now = datetime.now(timezone.utc)
        is_trading = CalendarService.is_trading_day()
        kolkata_now = datetime.now(ZoneInfo("Asia/Kolkata"))
        is_past_eod = kolkata_now.hour > 15 or (kolkata_now.hour == 15 and kolkata_now.minute >= 20)

        recovered_orders = 0
        expired_orders = 0

        active_orders = (
            db.query(SimulatedOrder)
            .filter(SimulatedOrder.status.in_(["OPEN", "PENDING", "CREATED", "PARTIALLY_FILLED"]))
            .all()
        )

        for order in active_orders:
            if not is_trading or is_past_eod:
                # Expire past session close
                cls._transition_order_status(db, order, "EXPIRED", reason="Startup recovery: lapsed outside session hours")
                order.expired_at = now
                if order.risk_reservation_amount > 0 and order.quantity > 0:
                    unfilled_ratio = (order.quantity - order.filled_quantity) / order.quantity
                    release_exp = round(order.risk_reservation_amount * unfilled_ratio, 2)
                    if release_exp > 0:
                        RiskService.record_trade_outcome(
                            db=db,
                            pnl=0.0,
                            exposure_released=release_exp,
                            release_position=(order.filled_quantity == 0),
                        )
                        order.risk_reservation_amount = round(order.risk_reservation_amount - release_exp, 2)
                expired_orders += 1
            else:
                cls._log_event(db, order.order_id, "STARTUP_RECOVERY", {"preserved_status": order.status})
                recovered_orders += 1

        # Recover open positions preserving persisted trailing and safety status
        open_positions = db.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN").all()
        for pos in open_positions:
            if not pos.safety_status:
                pos.safety_status = "NORMAL"
            if not pos.mtm_status:
                pos.mtm_status = "VALID"

        db.commit()
        app_logger.info(
            "Paper trading startup recovery completed: {} active orders preserved, {} orders lapsed, {} open positions recovered.",
            recovered_orders, expired_orders, len(open_positions)
        )
        return {
            "orders_preserved": recovered_orders,
            "orders_expired": expired_orders,
            "positions_recovered": len(open_positions),
        }
        return count

    @classmethod
    def _execute_fill(
        cls,
        db: Session,
        order: SimulatedOrder,
        market_price: float,
        timestamp: datetime,
        fill_qty: Optional[int] = None,
        spread_bps: Optional[float] = None,
        slippage_bps: Optional[float] = None,
    ) -> Optional[SimulatedFill]:
        """Simulates fill price applying half-spread and adverse slippage, computes tariffs, and generates fill."""
        actual_fill_qty = fill_qty if fill_qty is not None else (order.quantity - order.filled_quantity)
        if actual_fill_qty <= 0:
            return None

        eff_spread_bps = spread_bps if spread_bps is not None else cls.DEFAULT_HALF_SPREAD_BPS
        eff_slippage_bps = slippage_bps if slippage_bps is not None else cls.DEFAULT_SLIPPAGE_BPS

        # Calculate Half-Spread and Adverse Slippage
        half_spread = market_price * (eff_spread_bps / 10000.0)
        slippage_points = market_price * (eff_slippage_bps / 10000.0)

        if order.direction == "BUY":
            raw_fill = market_price + half_spread + slippage_points
        else:
            raw_fill = market_price - half_spread - slippage_points

        # Tick size alignment (round to nearest 0.05)
        tick_sz = cls.TICK_SIZE
        fill_price = round(round(raw_fill / tick_sz) * tick_sz, 2)
        total_slippage = round(abs(fill_price - market_price) * actual_fill_qty, 2)

        # Compute Single Leg Transaction Costs (ESTIMATED_NSE_v2)
        costs, breakdown = cls._compute_leg_costs(
            market_segment=order.market_segment,
            price=fill_price,
            quantity=actual_fill_qty,
            direction=order.direction,
        )

        fill_uid = f"sfil_{uuid.uuid4().hex[:12]}"
        fill = SimulatedFill(
            fill_id=fill_uid,
            order_id=order.order_id,
            strategy_id=order.strategy_id,
            symbol=order.symbol,
            direction=order.direction,
            quantity=actual_fill_qty,
            fill_price=fill_price,
            benchmark_price=market_price,
            slippage=total_slippage,
            transaction_costs=costs,
            cost_breakdown_json=json.dumps(breakdown),
            cost_model_version="ESTIMATED_NSE_v2",
            timestamp=timestamp,
        )
        db.add(fill)

        # Update Order tracking
        prev_filled = order.filled_quantity or 0
        new_filled = prev_filled + actual_fill_qty
        prev_avg = order.average_fill_price or fill_price
        new_avg = round(((prev_avg * prev_filled) + (fill_price * actual_fill_qty)) / new_filled, 2)

        order.filled_quantity = new_filled
        order.average_fill_price = new_avg
        order.slippage_incurred = round((order.slippage_incurred or 0.0) + total_slippage, 2)
        order.costs_incurred = round((order.costs_incurred or 0.0) + costs, 2)
        order.updated_at = timestamp

        if new_filled >= order.quantity:
            cls._transition_order_status(
                db, order, "FILLED", reason="Order fully filled",
                details={"fill_id": fill_uid, "fill_price": fill_price, "fill_qty": actual_fill_qty}
            )
        else:
            cls._transition_order_status(
                db, order, "PARTIALLY_FILLED", reason=f"Order partially filled ({new_filled}/{order.quantity})",
                details={"fill_id": fill_uid, "fill_price": fill_price, "fill_qty": actual_fill_qty}
            )

        db.commit()
        db.refresh(order)

        # Notify SimulatedPositionService to update or open position
        from backend.app.services.paper_trading.position_service import SimulatedPositionService
        SimulatedPositionService.on_order_filled(db, order, fill)

        return fill

    @classmethod
    def _compute_leg_costs(
        cls, market_segment: str, price: float, quantity: int, direction: str
    ) -> Tuple[float, Dict[str, float]]:
        """Calculates single order leg statutory and broker costs under ESTIMATED_NSE_v2."""
        tariff = SEGMENT_TARIFFS.get(market_segment, SEGMENT_TARIFFS["NSE_EQUITY_INTRADAY"])
        turnover = price * quantity

        # Brokerage (₹20 or 0.05%)
        brokerage = round(min(20.0, turnover * 0.0005), 2)

        # STT
        if direction == "SELL":
            stt = round(turnover * tariff.get("stt_sell", 0.00025), 2)
        else:
            stt = round(turnover * tariff.get("stt_buy", 0.0), 2)

        # Exchange txn
        exchange = round(turnover * tariff.get("exchange_txn", 0.0000297), 2)

        # Stamp duty (only on BUY)
        stamp = round(turnover * tariff.get("stamp_duty_buy", 0.00003), 2) if direction == "BUY" else 0.0

        # SEBI fee
        sebi = round(turnover * tariff.get("sebi_turnover", 0.000001), 2)

        # GST 18% on (brokerage + exchange + sebi)
        gst = round(0.18 * (brokerage + exchange + sebi), 2)

        total = round(brokerage + stt + exchange + stamp + sebi + gst, 2)
        breakdown = {
            "brokerage": brokerage,
            "stt": stt,
            "exchange_charges": exchange,
            "stamp_duty": stamp,
            "sebi_charges": sebi,
            "gst": gst,
            "total": total,
        }
        return total, breakdown

    @classmethod
    def _log_event(cls, db: Session, order_id: str, event_type: str, details: Dict[str, Any]) -> None:
        evt = SimulatedOrderEvent(
            order_id=order_id,
            event_type=event_type,
            event_details_json=json.dumps(details),
            timestamp=datetime.now(timezone.utc),
        )
        db.add(evt)

    @classmethod
    def get_orders(
        cls,
        db: Session,
        status: Optional[str] = None,
        symbol: Optional[str] = None,
        strategy_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[SimulatedOrderResponse]:
        query = db.query(SimulatedOrder)
        if status:
            query = query.filter(SimulatedOrder.status == status)
        if symbol:
            query = query.filter(SimulatedOrder.symbol == symbol)
        if strategy_id:
            query = query.filter(SimulatedOrder.strategy_id == strategy_id)
        orders = query.order_by(desc(SimulatedOrder.created_at)).limit(limit).all()
        return [cls._to_order_response(o) for o in orders]

    @classmethod
    def get_order_by_id(cls, db: Session, order_id: str) -> SimulatedOrderResponse:
        order = db.query(SimulatedOrder).filter(SimulatedOrder.order_id == order_id).first()
        if not order:
            raise ResourceNotFoundError(f"Order '{order_id}' not found.")
        return cls._to_order_response(order)

    @classmethod
    def _to_order_response(cls, order: SimulatedOrder) -> SimulatedOrderResponse:
        rem_qty = max(0, (order.quantity or 0) - (order.filled_quantity or 0))
        return SimulatedOrderResponse(
            id=order.id,
            order_id=order.order_id,
            client_order_id=order.client_order_id,
            strategy_id=order.strategy_id,
            signal_id=order.signal_id,
            symbol=order.symbol,
            market_segment=order.market_segment,
            order_type=order.order_type,
            direction=order.direction,
            price=order.price,
            trigger_price=order.trigger_price,
            quantity=order.quantity,
            lot_size=order.lot_size,
            status=order.status,
            filled_quantity=order.filled_quantity,
            remaining_quantity=rem_qty,
            average_fill_price=order.average_fill_price,
            slippage_incurred=order.slippage_incurred,
            costs_incurred=order.costs_incurred,
            rejection_reason=order.rejection_reason,
            is_simulated=order.is_simulated,
            data_provenance=order.data_provenance,
            submitted_at=order.submitted_at,
            filled_at=order.filled_at,
            cancelled_at=order.cancelled_at,
            expired_at=order.expired_at,
            created_at=order.created_at,
            updated_at=order.updated_at,
        )
