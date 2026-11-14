"""
Simulated Position & Portfolio Tracking Service (Phase 11: Position Management).
Tracks real-time mark-to-market (MTM), unrealized and realized P&L, stop-loss and target monitoring,
dynamic trailing stops, manual position closures, time-based and mandatory EOD square-offs (15:20 IST).
Integrates with RiskService to release risk and exposure reservations upon trade completion.
"""

import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import desc, func, or_, update

from backend.app.core.logging import app_logger
from backend.app.core.exceptions import ResourceNotFoundError, BadRequestError
from backend.app.models.alerts import AlertEvent
from backend.app.models.paper_trading import (
    SimulatedPosition,
    SimulatedOrder,
    SimulatedFill,
    SimulatedTrade,
    Strategy,
    StrategyVersion,
)
from backend.app.models.instrument import Instrument
from backend.app.models.market_data import MarketCandle
from backend.app.schemas.paper_trading import (
    SimulatedPositionResponse,
    SimulatedTradeResponse,
)
from backend.app.services.historical_data_service import HistoricalDataService
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.calendar_service import CalendarService
from backend.app.services.risk.risk_service import RiskService
from backend.app.services.backtest.cost_model import SEGMENT_TARIFFS
from backend.app.services.simulated_feed_service import simulated_feed


class SimulatedPositionService:
    """Handles open position accounting, dynamic trailing stops, and trade closure."""

    @classmethod
    def on_order_filled(cls, db: Session, order: SimulatedOrder, fill: SimulatedFill) -> None:
        """
        Processes order fill: opens new position or closes/reduces existing position.
        """
        now = fill.timestamp or datetime.now(timezone.utc)
        pos_direction = "LONG" if order.direction == "BUY" else "SHORT"

        # Check for existing matching opposite position (e.g. SELL order fills against LONG position)
        opp_direction = "LONG" if pos_direction == "SHORT" else "SHORT"
        open_pos = (
            db.query(SimulatedPosition)
            .filter(
                SimulatedPosition.symbol == order.symbol,
                SimulatedPosition.direction == opp_direction,
                SimulatedPosition.status == "OPEN",
            )
            .first()
        )

        if open_pos:
            # Closing existing opposite position (partially or fully)
            if fill.quantity < open_pos.quantity:
                cls.close_position_manually(
                    db=db,
                    position_id=open_pos.position_id,
                    exit_reason="OPPOSITE_ORDER",
                    limit_price=fill.fill_price,
                    exit_quantity=fill.quantity,
                )
            else:
                cls._close_position_internal(
                    db=db,
                    position=open_pos,
                    exit_price=fill.fill_price,
                    exit_order_id=order.order_id,
                    exit_reason="OPPOSITE_ORDER",
                    timestamp=now,
                    closing_costs=fill.transaction_costs,
                )
            return

        # Check for existing open position in the SAME direction (Position Scaling)
        same_pos = (
            db.query(SimulatedPosition)
            .filter(
                SimulatedPosition.symbol == order.symbol,
                SimulatedPosition.direction == pos_direction,
                SimulatedPosition.status == "OPEN",
            )
            .first()
        )
        if same_pos:
            old_qty = same_pos.quantity
            new_qty = fill.quantity
            tot_qty = old_qty + new_qty
            scaled_avg_price = round(((same_pos.average_entry_price * old_qty) + (fill.fill_price * new_qty)) / tot_qty, 2)
            same_pos.quantity = tot_qty
            same_pos.average_entry_price = scaled_avg_price
            same_pos.total_costs = round(same_pos.total_costs + fill.transaction_costs, 2)
            same_pos.updated_at = now
            db.commit()
            app_logger.info(
                "Scaled open simulated position: {} {} new total {} @ avg ₹{:.2f}",
                pos_direction, order.symbol, tot_qty, scaled_avg_price
            )
            return

        # Open New Position
        from backend.app.services.paper_trading.options_risk import OptionsRiskManager
        if OptionsRiskManager.is_option_contract(order.symbol, db=db) and pos_direction == "SHORT":
            app_logger.error(
                "Defense-in-depth safety: Blocked illegal short option position creation for order {}: symbol={}, direction={}",
                order.order_id, order.symbol, pos_direction
            )
            return

        # Determine SL and TP from strategy configuration if available
        sl_points = 30.0
        tp_ratio = 2.0
        trailing_enabled = False
        trailing_dist = 20.0
        trailing_act = 30.0

        if order.strategy_id:
            strat = db.query(Strategy).filter(Strategy.strategy_id == order.strategy_id).first()
            if strat:
                ver = (
                    db.query(StrategyVersion)
                    .filter(StrategyVersion.strategy_id == strat.strategy_id, StrategyVersion.version_number == strat.active_version)
                    .first()
                )
                if ver:
                    params = json.loads(ver.parameters_json)
                    sl_points = float(params.get("stop_loss_value", 30.0))
                    tp_ratio = float(params.get("target_value", 2.0))
                    trailing_enabled = bool(params.get("trailing_stop_enabled", False))
                    trailing_dist = float(params.get("trailing_stop_distance", 20.0))
                    trailing_act = float(params.get("trailing_stop_activation", 30.0))

        if pos_direction == "LONG":
            sl_price = round(fill.fill_price - sl_points, 2)
            tp_price = round(fill.fill_price + (sl_points * tp_ratio), 2)
        else:
            sl_price = round(fill.fill_price + sl_points, 2)
            tp_price = round(fill.fill_price - (sl_points * tp_ratio), 2)

        pos_uid = f"spos_{uuid.uuid4().hex[:12]}"
        pos = SimulatedPosition(
            position_id=pos_uid,
            strategy_id=order.strategy_id,
            symbol=order.symbol,
            market_segment=order.market_segment,
            direction=pos_direction,
            quantity=fill.quantity,
            lot_size=order.lot_size,
            average_entry_price=fill.fill_price,
            current_market_price=fill.fill_price,
            stop_loss_price=sl_price,
            target_price=tp_price,
            trailing_stop_enabled=trailing_enabled,
            trailing_stop_distance=trailing_dist,
            trailing_stop_price=sl_price if trailing_enabled else None,
            highest_price_seen=fill.fill_price,
            lowest_price_seen=fill.fill_price,
            unrealized_pnl=0.0,
            realized_pnl=0.0,
            total_costs=fill.transaction_costs,
            safety_status="NORMAL",
            mtm_status="VALID",
            last_valid_market_price=fill.fill_price,
            last_valid_price_timestamp=now,
            status="OPEN",
            entry_order_id=order.order_id,
            exit_order_id=None,
            exit_reason=None,
            entry_time=now,
            exit_time=None,
            is_simulated=True,
            created_at=now,
            updated_at=now,
        )
        db.add(pos)
        db.commit()
        app_logger.info(
            "Opened simulated position: {} {} x {} @ ₹{:.2f} (SL: ₹{:.2f}, TP: ₹{:.2f})",
            pos_direction, order.symbol, order.quantity, fill.fill_price, sl_price, tp_price
        )

    @classmethod
    def update_open_positions_mtm(cls, db: Session) -> Dict[str, Any]:
        """
        Updates MTM unrealized P&L, checks Stop Loss, Target, and Trailing Stops.
        Adheres to calendar trading days, category freshness gating, and gap-through-stop fill pricing.
        """
        # Calendar trading day check
        if not CalendarService.is_trading_day():
            app_logger.debug("Non-trading day/holiday: skipping position MTM evaluation.")
            return {"positions_evaluated": 0, "positions_closed": 0, "status": "NON_TRADING_DAY"}

        open_positions = db.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN").all()
        if not open_positions:
            return {"positions_evaluated": 0, "positions_closed": 0}

        now = datetime.now(timezone.utc)
        closed_count = 0

        for pos in open_positions:
            # Query latest price
            inst_key = cls._resolve_instrument_key(db, pos.symbol)
            last_candle = (
                db.query(MarketCandle)
                .filter(MarketCandle.instrument_key == inst_key)
                .order_by(MarketCandle.timestamp.desc())
                .first()
            )
            if not last_candle:
                continue

            # Data Freshness Gate for automated exits
            candle_time = getattr(last_candle, "timestamp", now)
            freshness_cat = "MARKET_QUOTES" if getattr(last_candle, "is_quote", False) else "CANDLES_HTF"
            freshness_eval = DataFreshnessService.evaluate_freshness(freshness_cat, candle_time)
            is_simulated = getattr(last_candle, "is_simulated", False)
            feed_interrupted = getattr(simulated_feed, "is_interrupted", False)
            if (freshness_eval.status == "STALE" and not is_simulated) or feed_interrupted:
                pos.safety_status = "STALE_DATA_PROTECTED"
                pos.mtm_status = "STALE"
                if pos.last_valid_market_price is None:
                    pos.last_valid_market_price = pos.current_market_price
                    pos.last_valid_price_timestamp = pos.updated_at
                pos.updated_at = now

                # Emit high-priority operational safety alert
                cls._dispatch_safety_alert_if_needed(
                    db=db,
                    pos=pos,
                    age_seconds=freshness_eval.age_seconds,
                    max_seconds=freshness_eval.max_allowed_seconds,
                )
                app_logger.warning(
                    "Market data for '{}' is STALE or feed interrupted. Automated exit evaluation suspended (STALE_DATA_PROTECTED).",
                    pos.symbol
                )
                continue

            # Fresh, validated data returns
            if pos.safety_status in ("STALE_DATA_SUSPENDED", "STALE_DATA_PROTECTED"):
                app_logger.info("Market data for '{}' restored fresh. Resuming automated exits.", pos.symbol)
            pos.safety_status = "NORMAL"
            pos.mtm_status = "VALID"

            current_price = float(last_candle.close)
            candle_open = float(last_candle.open)
            candle_high = float(last_candle.high)
            candle_low = float(last_candle.low)

            pos.current_market_price = current_price
            pos.last_valid_market_price = current_price
            pos.last_valid_price_timestamp = candle_time
            pos.updated_at = now

            # Track Highs / Lows
            if pos.highest_price_seen is None or current_price > pos.highest_price_seen:
                pos.highest_price_seen = current_price
            if pos.lowest_price_seen is None or current_price < pos.lowest_price_seen:
                pos.lowest_price_seen = current_price

            # Calculate MTM Unrealized P&L
            if pos.direction == "LONG":
                pos.unrealized_pnl = round((current_price - pos.average_entry_price) * pos.quantity, 2)
            else:
                pos.unrealized_pnl = round((pos.average_entry_price - current_price) * pos.quantity, 2)

            # Check Stop Loss Breach (with Gap-Through-Stop pricing)
            sl_triggered = False
            sl_exit_price = current_price
            if pos.direction == "LONG" and (current_price <= pos.stop_loss_price or candle_low <= pos.stop_loss_price):
                sl_triggered = True
                sl_exit_price = min(candle_open, candle_low, pos.stop_loss_price)
            elif pos.direction == "SHORT" and (current_price >= pos.stop_loss_price or candle_high >= pos.stop_loss_price):
                sl_triggered = True
                sl_exit_price = max(candle_open, candle_high, pos.stop_loss_price)

            if sl_triggered:
                cls._close_position_internal(
                    db=db,
                    position=pos,
                    exit_price=sl_exit_price,
                    exit_order_id=None,
                    exit_reason="STOP_LOSS",
                    timestamp=now,
                )
                closed_count += 1
                continue

            # Check Target Breach
            tp_triggered = False
            if pos.direction == "LONG" and (current_price >= pos.target_price or candle_high >= pos.target_price):
                tp_triggered = True
            elif pos.direction == "SHORT" and (current_price <= pos.target_price or candle_low <= pos.target_price):
                tp_triggered = True

            if tp_triggered:
                cls._close_position_internal(
                    db=db,
                    position=pos,
                    exit_price=pos.target_price,
                    exit_order_id=None,
                    exit_reason="TARGET",
                    timestamp=now,
                )
                closed_count += 1
                continue

            # Check Trailing Stop Ratchet & Trigger (with Gap-Through-Stop pricing)
            if pos.trailing_stop_enabled:
                if pos.direction == "LONG":
                    gain_points = pos.highest_price_seen - pos.average_entry_price
                    if gain_points >= pos.trailing_stop_distance:
                        new_trail_sl = round(pos.highest_price_seen - pos.trailing_stop_distance, 2)
                        if pos.trailing_stop_price is None or new_trail_sl > pos.trailing_stop_price:
                            pos.trailing_stop_price = new_trail_sl
                        if current_price <= pos.trailing_stop_price or candle_low <= pos.trailing_stop_price:
                            trail_exit_price = min(candle_open, current_price, pos.trailing_stop_price)
                            cls._close_position_internal(
                                db=db,
                                position=pos,
                                exit_price=trail_exit_price,
                                exit_order_id=None,
                                exit_reason="TRAILING_STOP",
                                timestamp=now,
                            )
                            closed_count += 1
                            continue
                else:
                    gain_points = pos.average_entry_price - pos.lowest_price_seen
                    if gain_points >= pos.trailing_stop_distance:
                        new_trail_sl = round(pos.lowest_price_seen + pos.trailing_stop_distance, 2)
                        if pos.trailing_stop_price is None or new_trail_sl < pos.trailing_stop_price:
                            pos.trailing_stop_price = new_trail_sl
                        if current_price >= pos.trailing_stop_price or candle_high >= pos.trailing_stop_price:
                            trail_exit_price = max(candle_open, current_price, pos.trailing_stop_price)
                            cls._close_position_internal(
                                db=db,
                                position=pos,
                                exit_price=trail_exit_price,
                                exit_order_id=None,
                                exit_reason="TRAILING_STOP",
                                timestamp=now,
                            )
                            closed_count += 1
                            continue

        db.commit()
        return {"positions_evaluated": len(open_positions), "positions_closed": closed_count}

    @classmethod
    def execute_eod_square_off(cls, db: Session) -> int:
        """Squares off all open positions for intraday session close (15:20 IST)."""
        open_positions = db.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN").all()
        if not open_positions:
            return 0

        now = datetime.now(timezone.utc)
        count = 0
        for pos in open_positions:
            cls._close_position_internal(
                db=db,
                position=pos,
                exit_price=pos.current_market_price,
                exit_order_id=None,
                exit_reason="EOD_SQUARE_OFF",
                timestamp=now,
            )
            count += 1

        db.commit()
        app_logger.info("Executed EOD square-off: closed {} open simulated positions.", count)
        return count

    @classmethod
    def close_position_manually(
        cls,
        db: Session,
        position_id: str,
        exit_reason: str = "MANUAL",
        limit_price: Optional[float] = None,
        exit_quantity: Optional[int] = None,
    ) -> SimulatedTradeResponse:
        """Manually closes an active simulated position (fully or partially)."""
        pos = db.query(SimulatedPosition).filter(SimulatedPosition.position_id == position_id).first()
        if not pos:
            raise ResourceNotFoundError(f"Position '{position_id}' not found.")
        if pos.status != "OPEN":
            raise BadRequestError(f"Position '{position_id}' is already {pos.status}. Double closure prevented.")

        now = datetime.now(timezone.utc)
        exit_price = limit_price or pos.current_market_price

        # Check for Partial Exit
        if exit_quantity is not None and 0 < exit_quantity < pos.quantity:
            q_exit = exit_quantity
            # Calculate Gross P&L on exited quantity
            if pos.direction == "LONG":
                gross_pnl = round((exit_price - pos.average_entry_price) * q_exit, 2)
            else:
                gross_pnl = round((pos.average_entry_price - exit_price) * q_exit, 2)

            # Pro-rata entry cost allocated to exited portion
            entry_cost_alloc = round(pos.total_costs * (q_exit / pos.quantity), 2)

            # Closing leg costs for exited portion
            close_dir = "SELL" if pos.direction == "LONG" else "BUY"
            from backend.app.services.paper_trading.execution_engine import SimulatedExecutionEngine
            close_costs, _ = SimulatedExecutionEngine._compute_leg_costs(
                market_segment=pos.market_segment,
                price=exit_price,
                quantity=q_exit,
                direction=close_dir,
            )

            trade_costs = round(entry_cost_alloc + close_costs, 2)
            net_pnl = round(gross_pnl - trade_costs, 2)
            invested_capital = pos.average_entry_price * q_exit
            return_pct = round((net_pnl / invested_capital) * 100.0, 3) if invested_capital > 0 else 0.0

            entry_time = pos.entry_time
            if entry_time is not None:
                if entry_time.tzinfo is None and now.tzinfo is not None:
                    entry_time = entry_time.replace(tzinfo=timezone.utc)
                duration = max(0.0, (now - entry_time).total_seconds())
            else:
                duration = 0.0

            # Record SimulatedTrade for this partial exit
            trade_uid = f"strd_{uuid.uuid4().hex[:12]}"
            trade = SimulatedTrade(
                trade_id=trade_uid,
                position_id=pos.position_id,
                strategy_id=pos.strategy_id,
                symbol=pos.symbol,
                direction=pos.direction,
                quantity=q_exit,
                entry_price=pos.average_entry_price,
                exit_price=exit_price,
                entry_time=entry_time,
                exit_time=now,
                duration_seconds=duration,
                gross_pnl=gross_pnl,
                total_costs=trade_costs,
                net_pnl=net_pnl,
                return_pct=return_pct,
                exit_reason=f"PARTIAL_{exit_reason}",
                cost_model_version="ESTIMATED_NSE_v2",
                market_regime="INTRADAY",
                is_simulated=True,
                provenance="SIMULATED",
                created_at=now,
            )
            db.add(trade)

            # Release pro-rata exposure from RiskService
            RiskService.record_trade_outcome(
                db=db,
                pnl=net_pnl,
                exposure_released=invested_capital,
                release_position=False,
            )

            # Update remaining open position
            pos.quantity -= q_exit
            pos.total_costs = max(0.0, round(pos.total_costs - entry_cost_alloc, 2))
            pos.realized_pnl = round(pos.realized_pnl + net_pnl, 2)
            pos.current_market_price = exit_price
            pos.updated_at = now
            # Status remains OPEN!

            db.commit()
            app_logger.info(
                "Partially closed position {}: exited {} units, remaining {}, Net P&L ₹{:.2f}",
                pos.position_id, q_exit, pos.quantity, net_pnl
            )
            return cls._to_trade_response(trade)

        # Full Close
        trade = cls._close_position_internal(
            db=db,
            position=pos,
            exit_price=exit_price,
            exit_order_id=None,
            exit_reason=exit_reason,
            timestamp=now,
        )
        db.commit()
        return cls._to_trade_response(trade)

    @classmethod
    def _close_position_internal(
        cls,
        db: Session,
        position: SimulatedPosition,
        exit_price: float,
        exit_order_id: Optional[str],
        exit_reason: str,
        timestamp: datetime,
        closing_costs: Optional[float] = None,
    ) -> SimulatedTrade:
        """Computes trade P&L, deducts ESTIMATED_NSE_v2 costs, releases risk reservation, and records SimulatedTrade."""
        if position.status != "OPEN":
            raise BadRequestError(f"Position '{position.position_id}' is already {position.status}. Double closure prevented.")

        # Calculate Gross P&L
        if position.direction == "LONG":
            gross_pnl = round((exit_price - position.average_entry_price) * position.quantity, 2)
        else:
            gross_pnl = round((position.average_entry_price - exit_price) * position.quantity, 2)

        # Compute closing leg costs if not provided
        if closing_costs is None:
            close_dir = "SELL" if position.direction == "LONG" else "BUY"
            from backend.app.services.paper_trading.execution_engine import SimulatedExecutionEngine
            closing_costs, _ = SimulatedExecutionEngine._compute_leg_costs(
                market_segment=position.market_segment,
                price=exit_price,
                quantity=position.quantity,
                direction=close_dir,
            )

        total_costs = round(position.total_costs + closing_costs, 2)
        net_pnl = round(gross_pnl - total_costs, 2)
        invested_capital = position.average_entry_price * position.quantity
        return_pct = round((net_pnl / invested_capital) * 100.0, 3) if invested_capital > 0 else 0.0

        entry_time = position.entry_time
        if entry_time is not None:
            if entry_time.tzinfo is None and timestamp.tzinfo is not None:
                entry_time = entry_time.replace(tzinfo=timezone.utc)
            elif entry_time.tzinfo is not None and timestamp.tzinfo is None:
                timestamp = timestamp.replace(tzinfo=timezone.utc)
            duration = max(0.0, (timestamp - entry_time).total_seconds())
        else:
            duration = 0.0

        now_utc = timestamp or datetime.now(timezone.utc)
        # Atomic database conditional update to prevent concurrent double-closure
        stmt = (
            update(SimulatedPosition)
            .where(
                SimulatedPosition.position_id == position.position_id,
                SimulatedPosition.status == "OPEN",
            )
            .values(
                status="CLOSED",
                exit_time=now_utc,
                exit_reason=exit_reason,
                exit_order_id=exit_order_id,
                realized_pnl=net_pnl,
                unrealized_pnl=0.0,
                total_costs=total_costs,
                current_market_price=exit_price,
                updated_at=now_utc,
            )
        )
        res = db.execute(stmt)
        if res.rowcount == 0:
            raise BadRequestError(f"Position '{position.position_id}' is already {position.status}. Double closure prevented.")

        position.status = "CLOSED"
        position.exit_time = now_utc
        position.exit_reason = exit_reason
        position.exit_order_id = exit_order_id
        position.realized_pnl = net_pnl
        position.unrealized_pnl = 0.0
        position.total_costs = total_costs
        position.current_market_price = exit_price
        position.updated_at = now_utc

        # Create Historical Trade Record
        trade_uid = f"strd_{uuid.uuid4().hex[:12]}"
        trade = SimulatedTrade(
            trade_id=trade_uid,
            position_id=position.position_id,
            strategy_id=position.strategy_id,
            symbol=position.symbol,
            direction=position.direction,
            quantity=position.quantity,
            entry_price=position.average_entry_price,
            exit_price=exit_price,
            entry_time=entry_time,
            exit_time=timestamp,
            duration_seconds=duration,
            gross_pnl=gross_pnl,
            total_costs=total_costs,
            net_pnl=net_pnl,
            return_pct=return_pct,
            exit_reason=exit_reason,
            cost_model_version="ESTIMATED_NSE_v2",
            market_regime="INTRADAY",
            is_simulated=True,
            provenance="SIMULATED",
            created_at=timestamp,
        )
        db.add(trade)

        # Release Risk Limit Usage & Record Trade Outcome (Phase 9 Integration)
        notional_exposure = position.average_entry_price * position.quantity
        RiskService.record_trade_outcome(
            db=db,
            pnl=net_pnl,
            exposure_released=notional_exposure,
            release_position=True,
        )

        app_logger.info(
            "Closed position {}: Net P&L ₹{:.2f} ({:.2f}%) via {} in {:.1f}s",
            position.position_id, net_pnl, return_pct, exit_reason, duration
        )
        return trade

    @classmethod
    def _resolve_instrument_key(cls, db: Session, symbol: str) -> str:
        sym_clean = symbol.upper()
        if "NIFTY 50" in sym_clean or "NIFTY50" in sym_clean:
            return "NSE_INDEX|Nifty 50"
        elif "BANKNIFTY" in sym_clean or "NIFTY BANK" in sym_clean:
            return "NSE_INDEX|Nifty Bank"
        inst = db.query(Instrument).filter(
            or_(
                func.upper(Instrument.tradingsymbol) == sym_clean,
                func.upper(Instrument.instrument_key) == sym_clean,
                func.upper(Instrument.name) == sym_clean,
            )
        ).first()
        if inst and inst.instrument_key:
            return inst.instrument_key
        return f"NSE_INDEX|{symbol}"

    @classmethod
    def get_open_positions(cls, db: Session, symbol: Optional[str] = None, strategy_id: Optional[str] = None) -> List[SimulatedPositionResponse]:
        query = db.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN")
        if symbol:
            query = query.filter(SimulatedPosition.symbol == symbol)
        if strategy_id:
            query = query.filter(SimulatedPosition.strategy_id == strategy_id)
        positions = query.order_by(desc(SimulatedPosition.entry_time)).all()
        return [cls._to_position_response(p) for p in positions]

    @classmethod
    def get_trades(
        cls,
        db: Session,
        strategy_id: Optional[str] = None,
        symbol: Optional[str] = None,
        limit: int = 50,
    ) -> List[SimulatedTradeResponse]:
        query = db.query(SimulatedTrade)
        if strategy_id:
            query = query.filter(SimulatedTrade.strategy_id == strategy_id)
        if symbol:
            query = query.filter(SimulatedTrade.symbol == symbol)
        trades = query.order_by(desc(SimulatedTrade.exit_time)).limit(limit).all()
        return [cls._to_trade_response(t) for t in trades]

    @classmethod
    def _to_position_response(cls, pos: SimulatedPosition) -> SimulatedPositionResponse:
        return SimulatedPositionResponse(
            id=pos.id,
            position_id=pos.position_id,
            strategy_id=pos.strategy_id,
            symbol=pos.symbol,
            market_segment=pos.market_segment,
            direction=pos.direction,
            quantity=pos.quantity,
            lot_size=pos.lot_size,
            average_entry_price=pos.average_entry_price,
            current_market_price=pos.current_market_price,
            stop_loss_price=pos.stop_loss_price,
            target_price=pos.target_price,
            trailing_stop_enabled=pos.trailing_stop_enabled,
            trailing_stop_distance=pos.trailing_stop_distance,
            trailing_stop_price=pos.trailing_stop_price,
            highest_price_seen=pos.highest_price_seen,
            lowest_price_seen=pos.lowest_price_seen,
            unrealized_pnl=pos.unrealized_pnl,
            realized_pnl=pos.realized_pnl,
            total_costs=pos.total_costs,
            safety_status=pos.safety_status or "NORMAL",
            mtm_status=pos.mtm_status or "VALID",
            last_valid_market_price=pos.last_valid_market_price,
            last_valid_price_timestamp=pos.last_valid_price_timestamp,
            status=pos.status,
            entry_order_id=pos.entry_order_id,
            exit_order_id=pos.exit_order_id,
            exit_reason=pos.exit_reason,
            entry_time=pos.entry_time,
            exit_time=pos.exit_time,
            is_simulated=pos.is_simulated,
        )

    @classmethod
    def _dispatch_safety_alert_if_needed(cls, db: Session, pos: SimulatedPosition, age_seconds: float, max_seconds: float) -> None:
        """Emits a high-priority operational alert when automated position exit evaluation is suspended due to stale feeds."""
        now = datetime.now(timezone.utc)
        fp = f"DATA_SAFETY_SUSPEND_{pos.position_id}_{now.strftime('%Y%m%d%H%M')}"
        existing = db.query(AlertEvent).filter(AlertEvent.fingerprint == fp).first()
        if existing:
            return

        alert_uid = f"alrt_{uuid.uuid4().hex[:12]}"
        evt = AlertEvent(
            alert_id=alert_uid,
            rule_id=None,
            fingerprint=fp,
            symbol=pos.symbol,
            category="DATA_SAFETY",
            trigger_type="FEED_STALE_POSITION_SUSPENDED",
            direction="NEUTRAL",
            severity="HIGH",
            state="CONFIRMED_ALERT",
            trigger_description=f"Market data for '{pos.symbol}' is STALE (age {age_seconds:.1f}s > {max_seconds}s). Automated exit monitoring for position '{pos.position_id}' suspended.",
            reference_price=pos.last_valid_market_price or pos.current_market_price,
            market_timestamp=pos.last_valid_price_timestamp or now,
            detection_timestamp=now,
            indicator_values_json=json.dumps({"age_seconds": round(age_seconds, 1), "max_allowed_seconds": max_seconds}),
            supporting_evidence_json=json.dumps([f"Position: {pos.position_id}", f"Symbol: {pos.symbol}", "Automated SL/TP/Trailing suspended"]),
            confidence_label="HIGH_CONVICTION",
            data_provenance="SIMULATED",
            is_simulated=True,
            expires_at=now + timedelta(hours=2),
            created_at=now,
            updated_at=now,
        )
        db.add(evt)

    @classmethod
    def _to_trade_response(cls, trade: SimulatedTrade) -> SimulatedTradeResponse:
        return SimulatedTradeResponse(
            id=trade.id,
            trade_id=trade.trade_id,
            position_id=trade.position_id,
            strategy_id=trade.strategy_id,
            symbol=trade.symbol,
            direction=trade.direction,
            quantity=trade.quantity,
            entry_price=trade.entry_price,
            exit_price=trade.exit_price,
            entry_time=trade.entry_time,
            exit_time=trade.exit_time,
            duration_seconds=trade.duration_seconds,
            gross_pnl=trade.gross_pnl,
            total_costs=trade.total_costs,
            net_pnl=trade.net_pnl,
            return_pct=trade.return_pct,
            exit_reason=trade.exit_reason,
            cost_model_version=trade.cost_model_version,
            market_regime=trade.market_regime,
            is_simulated=trade.is_simulated,
            provenance=trade.provenance,
        )
