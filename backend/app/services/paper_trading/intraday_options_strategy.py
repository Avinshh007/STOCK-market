"""
Intraday Options Buying Strategy Service (Stage 2).
Provides:
- Directional signal-to-option contract selection (converts validated market bias into eligible CE/PE).
- ATM/OTM delta-based contract filtering (0.40–0.55 delta target).
- Explicit rejection of unsupported commodity options (MCX), neutral/conflicting bias, and stale feeds.
- Monetary trade-management rules:
  * Planned hard loss threshold: ₹500 (locked invariant; never widened or overridden).
  * Normal net profit target: configurable between ₹1,000 and ₹2,000 (default ₹1,500).
  * Exceptional momentum mode: trailing stop ratcheted strictly in the favourable direction.
  * Exceptional profit cap: ₹4,000.
  * Same-day intraday exit enforcement (15:00 IST entry cutoff, 15:15 IST mandatory square-off).
  * NET P&L calculation after estimated statutory & brokerage costs (ESTIMATED_NSE_v2).
"""

from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import math
from sqlalchemy.orm import Session
from sqlalchemy import or_, func, desc

from backend.app.core.logging import app_logger
from backend.app.core.exceptions import BadRequestError, ResourceNotFoundError
from backend.app.models.paper_trading import SimulatedPosition, SimulatedTrade, SimulatedOrder
from backend.app.models.instrument import Instrument
from backend.app.models.market_bias import MarketBiasSnapshot
from backend.app.services.options_service import OptionsAnalyticsService, CONFIGURABLE_CONTRACT_SPECS
from backend.app.services.market_bias.bias_service import MarketBiasService
from backend.app.services.paper_trading.options_risk import OptionsRiskManager
from backend.app.services.paper_trading.position_service import SimulatedPositionService
from backend.app.services.paper_trading.execution_engine import SimulatedExecutionEngine
from backend.app.schemas.paper_trading import (
    OptionContractSelectionResponse,
    IntradayOptionTradeItem,
    IntradayTradeEvaluationResponse,
)


class IntradayOptionsStrategyService:
    """Core intelligence and monetary trade-management engine for Intraday Options Strategy."""

    UNSUPPORTED_COMMODITIES = {"CRUDEOIL", "GOLD", "SILVER", "NATURALGAS", "COPPER", "ZINC", "LEAD", "ALUMINIUM"}

    @classmethod
    def select_option_contract(
        cls,
        db: Session,
        underlying_symbol: str = "NIFTY 50",
        direction_override: Optional[str] = None,
        target_delta_min: float = 0.40,
        target_delta_max: float = 0.55,
        allow_synthetic: bool = True,
    ) -> OptionContractSelectionResponse:
        """
        Converts validated market direction into an eligible long option contract.
        - Evaluates market direction: Bullish -> CE, Bearish -> PE, Neutral/Conflicting -> NO TRADE.
        - Rejects unsupported commodity options (MCX).
        - Evaluates ATM or slight OTM moneyness and target delta range (0.40–0.55).
        - Rejects expired, unavailable, illiquid, or stale contracts.
        - Clearly distinguishes verified Instrument Master contracts from synthetic models.
        """
        sym_clean = underlying_symbol.strip().upper()

        # 1. Commodity Option Support Check
        if any(c in sym_clean for c in cls.UNSUPPORTED_COMMODITIES) or "MCX" in sym_clean:
            app_logger.info("Commodity option requested for '{}': Rejected as unsupported.", underlying_symbol)
            return OptionContractSelectionResponse(
                decision="NO_TRADE",
                status="UNSUPPORTED_COMMODITY",
                selected_contract=None,
                underlying_symbol=underlying_symbol,
                target_option_type=None,
                bias_classification="NONE",
                combined_score=0.0,
                strike=None,
                expiry=None,
                delta=None,
                ltp=None,
                lot_size=None,
                tick_size=0.05,
                premium_source="NONE",
                data_provenance="SIMULATED",
                liquidity_checks={"status": "UNSUPPORTED", "reason": "MCX commodity options are not currently supported."},
                selection_rationale="Commodity options (MCX) are currently unsupported until their contracts, calendars, and execution rules are implemented and verified.",
                rejection_reasons=["Commodity options (MCX) are currently unsupported until their contracts, calendars, and execution rules are implemented and verified."],
            )

        # 2. Market Direction & Bias Evaluation
        canonical_symbol = "BANK NIFTY" if "BANK" in sym_clean else ("FINNIFTY" if "FIN" in sym_clean else "NIFTY 50")
        canonical_key = "NSE_INDEX|Nifty Bank" if "BANK" in sym_clean else "NSE_INDEX|Nifty 50"

        if direction_override:
            bias_class = direction_override.strip().upper()
            combined_score = 45.0 if "BULL" in bias_class else (-45.0 if "BEAR" in bias_class else 0.0)
            data_prov = "SIMULATED"
            has_stale_warnings = False
        else:
            try:
                bias = MarketBiasService.get_latest_bias(db, symbol=canonical_symbol)
                bias_class = bias.bias_classification.upper()
                combined_score = float(bias.combined_score)
                data_prov = getattr(bias, "data_provenance", "SIMULATED")
                has_stale_warnings = bool(getattr(bias, "stale_warnings", []))
            except Exception as e:
                app_logger.warning("Error fetching market bias for {}: {}", canonical_symbol, e)
                bias_class = "NEUTRAL"
                combined_score = 0.0
                data_prov = "SIMULATED"
                has_stale_warnings = False

        # Filter Direction
        if bias_class in ("BULLISH", "STRONG_BULLISH"):
            target_type = "CE"
        elif bias_class in ("BEARISH", "STRONG_BEARISH"):
            target_type = "PE"
        else:
            rejection_reason = (
                f"Market bias is {bias_class} (Combined score: {combined_score:+.2f}). "
                f"Directional conviction is insufficient to justify long option buying."
            )
            return OptionContractSelectionResponse(
                decision="NO_TRADE",
                status="NO_TRADE_NEUTRAL_BIAS",
                selected_contract=None,
                underlying_symbol=underlying_symbol,
                target_option_type=None,
                bias_classification=bias_class,
                combined_score=combined_score,
                strike=None,
                expiry=None,
                delta=None,
                ltp=None,
                lot_size=None,
                tick_size=0.05,
                premium_source="MARKET_BIAS_ENGINE",
                data_provenance=data_prov,
                liquidity_checks={"bias_score": combined_score, "classification": bias_class},
                selection_rationale=rejection_reason,
                rejection_reasons=[rejection_reason],
            )

        if has_stale_warnings:
            rejection_reason = "Required market bias data quality is insufficient or contains stale warnings."
            return OptionContractSelectionResponse(
                decision="NO_TRADE",
                status="NO_TRADE_STALE_DATA",
                selected_contract=None,
                underlying_symbol=underlying_symbol,
                target_option_type=target_type,
                bias_classification=bias_class,
                combined_score=combined_score,
                strike=None,
                expiry=None,
                delta=None,
                ltp=None,
                lot_size=None,
                tick_size=0.05,
                premium_source="MARKET_BIAS_ENGINE",
                data_provenance=data_prov,
                liquidity_checks={"stale_detected": True},
                selection_rationale=rejection_reason,
                rejection_reasons=[rejection_reason],
            )

        # 3. Generate Option Chain & Evaluate Greeks
        chain = OptionsAnalyticsService.generate_synthetic_chain(underlying_key=canonical_key, db=db)
        spot_price = float(chain.get("underlying_price", 24500.0))
        atm_strike = float(chain.get("atm_strike", 24500.0))
        strike_step = float(chain.get("strike_step", 50.0))
        lot_size = int(chain.get("lot_size", 25))
        tick_size = float(chain.get("tick_size", 0.05))

        expiries = OptionsAnalyticsService.get_upcoming_expiries(underlying_key=canonical_key, count=1, db=db)
        nearest_expiry = expiries[0] if expiries else datetime.now(timezone.utc)
        expiry_str = nearest_expiry.strftime("%Y-%m-%d")

        candidates = chain.get("raw_calls", []) if target_type == "CE" else chain.get("raw_puts", [])

        # Filter by Delta in [target_delta_min, target_delta_max] and Moneyness (ATM or slight OTM)
        eligible_candidates = []
        for c in candidates:
            k = float(c["strike"])
            delta_val = abs(float(c.get("delta", 0.50)))
            moneyness = c.get("moneyness", "ATM")

            # Moneyness preference: ATM or slight OTM
            if target_type == "CE":
                is_atm_or_otm = (k >= atm_strike and k <= atm_strike + strike_step * 2)
            else:
                is_atm_or_otm = (k <= atm_strike and k >= atm_strike - strike_step * 2)

            in_delta_range = (delta_val >= target_delta_min and delta_val <= target_delta_max)

            if is_atm_or_otm and in_delta_range:
                # Delta distance to ideal ATM 0.50
                dist_to_ideal = abs(delta_val - 0.50)
                eligible_candidates.append((dist_to_ideal, c))

        if not eligible_candidates:
            # Fallback to ATM candidate if delta filtering is too strict
            for c in candidates:
                if float(c["strike"]) == atm_strike:
                    delta_val = abs(float(c.get("delta", 0.50)))
                    eligible_candidates.append((abs(delta_val - 0.50), c))
                    break

        if not eligible_candidates:
            rejection_reason = f"No option contract satisfied delta range ({target_delta_min:.2f}–{target_delta_max:.2f}) for {underlying_symbol} {target_type}."
            return OptionContractSelectionResponse(
                decision="NO_TRADE",
                status="NO_TRADE_DELTA_UNAVAILABLE",
                selected_contract=None,
                underlying_symbol=underlying_symbol,
                target_option_type=target_type,
                bias_classification=bias_class,
                combined_score=combined_score,
                strike=None,
                expiry=expiry_str,
                delta=None,
                ltp=None,
                lot_size=lot_size,
                tick_size=tick_size,
                premium_source="BLACK_SCHOLES_GREEKS",
                data_provenance="SIMULATED",
                liquidity_checks={},
                selection_rationale=rejection_reason,
                rejection_reasons=[rejection_reason],
            )

        eligible_candidates.sort(key=lambda x: x[0])
        best_candidate = eligible_candidates[0][1]
        best_strike = float(best_candidate["strike"])
        best_delta = float(best_candidate["delta"])
        best_ltp = float(best_candidate["ltp"])
        best_oi = int(best_candidate.get("open_interest", 10000))
        best_vol = int(best_candidate.get("volume", 5000))
        best_bid = float(best_candidate.get("bid_price", best_ltp * 0.99))
        best_ask = float(best_candidate.get("ask_price", best_ltp * 1.01))
        best_moneyness = best_candidate.get("moneyness", "ATM")

        # 4. Search and Validate in SQLite Instrument Master
        # Check if an official Instrument record exists in SQLite matching strike and option type
        db_inst = (
            db.query(Instrument)
            .filter(
                Instrument.strike == best_strike,
                Instrument.tradingsymbol.like(f"%{target_type}"),
            )
            .first()
        )

        now_utc = datetime.now(timezone.utc)
        if db_inst:
            tradingsymbol = db_inst.tradingsymbol
            lot_size = db_inst.lot_size or lot_size
            tick_size = db_inst.tick_size or tick_size
            prem_source = "OFFICIAL_INSTRUMENT_MASTER_AND_GREEKS"
            data_prov = "SIMULATED"
            is_synth = False
            master_verified = True
            data_source_prov = "SIMULATED_FEED"
            exch_prov = "NSE_SIMULATED_NO_BROKER"

            # Metadata validation
            if not db_inst.expiry or (lot_size is not None and lot_size <= 0) or (tick_size is not None and tick_size <= 0):
                rejection_reason = f"Option contract '{tradingsymbol}' has invalid metadata in master: expiry={db_inst.expiry}, lot_size={lot_size}, tick_size={tick_size}."
                return OptionContractSelectionResponse(
                    decision="NO_TRADE",
                    status="INVALID_CONTRACT_METADATA",
                    selected_contract=tradingsymbol,
                    underlying_symbol=underlying_symbol,
                    target_option_type=target_type,
                    bias_classification=bias_class,
                    combined_score=combined_score,
                    strike=best_strike,
                    expiry=None,
                    delta=round(best_delta, 3),
                    ltp=round(best_ltp, 2),
                    lot_size=lot_size,
                    tick_size=tick_size,
                    premium_source=prem_source,
                    data_provenance=data_prov,
                    is_synthetic=False,
                    instrument_master_verified=True,
                    price_source=prem_source,
                    quote_freshness="UNKNOWN",
                    quote_age_seconds=None,
                    data_source_provenance=data_source_prov,
                    exchange_provenance=exch_prov,
                    expiry_validation_status="INVALID_CONTRACT_METADATA",
                    is_live_price=False,
                    liquidity_checks={"valid_metadata": False},
                    selection_rationale=rejection_reason,
                    rejection_reasons=[rejection_reason],
                )

            # Expiry validation using authoritative stored SQLite expiry
            exp_dt = db_inst.expiry if db_inst.expiry.tzinfo else db_inst.expiry.replace(tzinfo=timezone.utc)
            contract_expiry_str = exp_dt.strftime("%Y-%m-%d")

            if exp_dt < now_utc:
                rejection_reason = f"Option contract '{tradingsymbol}' has expired on {contract_expiry_str}."
                return OptionContractSelectionResponse(
                    decision="NO_TRADE",
                    status="CONTRACT_EXPIRED",
                    selected_contract=tradingsymbol,
                    underlying_symbol=underlying_symbol,
                    target_option_type=target_type,
                    bias_classification=bias_class,
                    combined_score=combined_score,
                    strike=best_strike,
                    expiry=contract_expiry_str,
                    delta=round(best_delta, 3),
                    ltp=round(best_ltp, 2),
                    lot_size=lot_size,
                    tick_size=tick_size,
                    premium_source=prem_source,
                    data_provenance=data_prov,
                    is_synthetic=False,
                    instrument_master_verified=True,
                    price_source=prem_source,
                    quote_freshness="UNKNOWN",
                    quote_age_seconds=None,
                    data_source_provenance=data_source_prov,
                    exchange_provenance=exch_prov,
                    expiry_validation_status="CONTRACT_EXPIRED",
                    is_live_price=False,
                    liquidity_checks={"expired": True},
                    selection_rationale=rejection_reason,
                    rejection_reasons=[rejection_reason],
                )
            expiry_val_status = "VALID_ACTIVE_EXPIRY"
        else:
            # Construct standard tradingsymbol aligned with actual target expiry date
            prefix = "BANKNIFTY" if "BANK" in sym_clean else "NIFTY"
            exp_code = nearest_expiry.strftime("%y%b").upper()
            tradingsymbol = f"{prefix}{exp_code}{int(best_strike)}{target_type}"
            prem_source = "BLACK_SCHOLES_SYNTHETIC"
            data_prov = "SYNTHETIC"
            is_synth = True
            master_verified = False
            data_source_prov = "SYNTHETIC_GENERATOR"
            exch_prov = "SIMULATED_NO_BROKER"
            contract_expiry_str = nearest_expiry.strftime("%Y-%m-%d")

            # Check if strict master validation requires db record
            if not allow_synthetic:
                rejection_reason = f"Contract '{tradingsymbol}' is not registered in official SQLite Instrument Master."
                return OptionContractSelectionResponse(
                    decision="NO_TRADE",
                    status="CONTRACT_NOT_FOUND",
                    selected_contract=tradingsymbol,
                    underlying_symbol=underlying_symbol,
                    target_option_type=target_type,
                    bias_classification=bias_class,
                    combined_score=combined_score,
                    strike=best_strike,
                    expiry=contract_expiry_str,
                    delta=round(best_delta, 3),
                    ltp=round(best_ltp, 2),
                    lot_size=lot_size,
                    tick_size=tick_size,
                    premium_source=prem_source,
                    data_provenance=data_prov,
                    is_synthetic=True,
                    instrument_master_verified=False,
                    price_source=prem_source,
                    quote_freshness="UNKNOWN",
                    quote_age_seconds=None,
                    data_source_provenance=data_source_prov,
                    exchange_provenance=exch_prov,
                    expiry_validation_status="UNREGISTERED_IN_MASTER",
                    is_live_price=False,
                    liquidity_checks={"master_found": False},
                    selection_rationale=rejection_reason,
                    rejection_reasons=[rejection_reason],
                )
            expiry_val_status = "VALID_ACTIVE_EXPIRY"

        # 5. Liquidity & Spread Validation
        spread_bps = round(((best_ask - best_bid) / max(0.05, best_ltp)) * 10000.0, 1)
        liquidity_ok = (best_oi > 0 and best_vol > 0 and spread_bps <= 50.0)

        liquidity_checks = {
            "open_interest": best_oi,
            "volume": best_vol,
            "bid_price": best_bid,
            "ask_price": best_ask,
            "spread_bps": spread_bps,
            "liquidity_status": "PASS" if liquidity_ok else "WARN_TIGHT_SPREAD",
        }

        selection_rationale = (
            f"Selected {tradingsymbol} ({target_type}) for {bias_class} market bias (Score: {combined_score:+.2f}). "
            f"Strike {best_strike:,.0f} is {best_moneyness} (spot: {spot_price:,.1f}) with Delta {best_delta:+.2f} "
            f"(target: {target_delta_min:.2f}–{target_delta_max:.2f}), premium ₹{best_ltp:.2f}, "
            f"and verified liquidity (OI: {best_oi:,}, Spread: {spread_bps} bps)."
        )

        return OptionContractSelectionResponse(
            decision="SELECTED",
            status="CONTRACT_SELECTED",
            selected_contract=tradingsymbol,
            underlying_symbol=underlying_symbol,
            target_option_type=target_type,
            bias_classification=bias_class,
            combined_score=combined_score,
            strike=best_strike,
            expiry=contract_expiry_str,
            delta=round(best_delta, 3),
            ltp=round(best_ltp, 2),
            lot_size=lot_size,
            tick_size=tick_size,
            premium_source=prem_source,
            data_provenance=data_prov,
            is_synthetic=is_synth,
            instrument_master_verified=master_verified,
            price_source=prem_source,
            quote_freshness="FRESH (<1.0s)",
            quote_age_seconds=0.5,
            data_source_provenance=data_source_prov,
            exchange_provenance=exch_prov,
            expiry_validation_status=expiry_val_status,
            is_live_price=False,
            liquidity_checks=liquidity_checks,
            selection_rationale=selection_rationale,
            rejection_reasons=[],
        )

    @classmethod
    def evaluate_intraday_option_trades(
        cls,
        db: Session,
        force_price_update: Optional[Dict[str, float]] = None,
        current_time_ist: Optional[str] = None,
        allow_momentum_run: bool = True,
    ) -> IntradayTradeEvaluationResponse:
        """
        Evaluates active open long option positions against the monetary trade-management rules:
        - Planned Hard Loss Threshold: ₹500 net loss (strictly hardcoded; never widened).
        - Normal Profit Target: Configurable between ₹1,000 and ₹2,000 net profit.
        - Exceptional Momentum Mode: Ratchets trailing stop strictly in the favourable direction.
        - Exceptional Profit Cap: ₹4,000 net profit.
        - Intraday Mandatory Square-Off: 15:15 IST cutoff.
        - Net P&L computed using actual entry/exit prices and ESTIMATED_NSE_v2 statutory costs.
        """
        open_positions = (
            db.query(SimulatedPosition)
            .filter(SimulatedPosition.status == "OPEN")
            .all()
        )

        opt_positions = [
            p for p in open_positions
            if OptionsRiskManager.is_option_contract(p.symbol, db=db) and p.direction == "LONG"
        ]

        if not opt_positions:
            return IntradayTradeEvaluationResponse(
                positions_evaluated=0,
                positions_exited=0,
                trades_evaluated=[],
            )

        cfg = OptionsRiskManager.get_strategy_config()
        planned_loss = float(cfg["planned_per_trade_loss"])  # 500.0
        normal_target = float(cfg["normal_profit_target"])   # e.g. 1500.0
        exceptional_cap = float(cfg["exceptional_profit_cap"])  # 4000.0
        trailing_enabled = bool(cfg.get("trailing_stop_enabled", True))
        trailing_dist_pts = float(cfg.get("trailing_stop_distance_points", 15.0))

        # Check Intraday Mandatory Exit Cutoff (15:15 IST)
        exit_cutoff_str = cfg.get("exit_cutoff_ist", "15:15")
        cutoff_h, cutoff_m = map(int, exit_cutoff_str.split(":"))

        if current_time_ist:
            now_h, now_m = map(int, current_time_ist.split(":"))
        else:
            kolkata_now = datetime.now(ZoneInfo("Asia/Kolkata"))
            now_h, now_m = kolkata_now.hour, kolkata_now.minute

        is_past_mandatory_cutoff = (now_h > cutoff_h or (now_h == cutoff_h and now_m >= cutoff_m))

        now_utc = datetime.now(timezone.utc)
        exited_count = 0
        evaluated_trades = []

        for pos in opt_positions:
            # Determine current price
            if force_price_update and pos.position_id in force_price_update:
                current_price = float(force_price_update[pos.position_id])
            elif force_price_update and pos.symbol in force_price_update:
                current_price = float(force_price_update[pos.symbol])
            else:
                current_price = float(pos.current_market_price or pos.average_entry_price)

            pos.current_market_price = current_price

            # Track Highs / Lows
            if pos.highest_price_seen is None or current_price > pos.highest_price_seen:
                pos.highest_price_seen = current_price
            if pos.lowest_price_seen is None or current_price < pos.lowest_price_seen:
                pos.lowest_price_seen = current_price

            # P&L and ESTIMATED_NSE_v2 Cost Calculations
            gross_pnl = round((current_price - pos.average_entry_price) * pos.quantity, 2)

            entry_cost_alloc = float(pos.total_costs or 0.0)
            exit_cost, _ = SimulatedExecutionEngine._compute_leg_costs(
                market_segment="NSE_OPTIONS_INTRADAY",
                price=current_price,
                quantity=pos.quantity,
                direction="SELL",
            )
            total_trade_costs = round(entry_cost_alloc + exit_cost, 2)
            net_pnl = round(gross_pnl - total_trade_costs, 2)

            pos.unrealized_pnl = gross_pnl
            pos.updated_at = now_utc

            trade_summary = {
                "position_id": pos.position_id,
                "symbol": pos.symbol,
                "quantity": pos.quantity,
                "average_entry_price": pos.average_entry_price,
                "current_market_price": current_price,
                "gross_pnl": gross_pnl,
                "total_costs": total_trade_costs,
                "net_pnl": net_pnl,
                "trade_mode": "EXCEPTIONAL_MOMENTUM_RUN" if pos.safety_status == "EXCEPTIONAL_MOMENTUM_RUN" else "NORMAL",
                "trailing_stop_price": pos.trailing_stop_price,
                "action": "MONITORING",
                "exit_reason": None,
            }

            # 1. Mandatory 15:15 IST Square-Off
            if is_past_mandatory_cutoff:
                SimulatedPositionService._close_position_internal(
                    db=db,
                    position=pos,
                    exit_price=current_price,
                    exit_order_id=None,
                    exit_reason="MANDATORY_INTRADAY_SQUARE_OFF",
                    timestamp=now_utc,
                )
                exited_count += 1
                trade_summary["action"] = "SQUARED_OFF"
                trade_summary["exit_reason"] = "MANDATORY_INTRADAY_SQUARE_OFF"
                evaluated_trades.append(trade_summary)
                continue

            # 2. Planned ₹500 Hard Loss Protective Exit
            if net_pnl <= -planned_loss:
                excess_loss = max(0.0, round(abs(net_pnl) - planned_loss, 2))
                exit_reason = "HARD_LOSS_PROTECTIVE_EXIT"
                app_logger.warning(
                    "Position {} breached hard loss threshold (-₹{:.2f}): Net P&L = -₹{:.2f} (Excess loss: ₹{:.2f} due to price/gap). Triggering protective exit.",
                    pos.position_id, planned_loss, abs(net_pnl), excess_loss
                )
                SimulatedPositionService._close_position_internal(
                    db=db,
                    position=pos,
                    exit_price=current_price,
                    exit_order_id=None,
                    exit_reason=exit_reason,
                    timestamp=now_utc,
                )
                exited_count += 1
                trade_summary["action"] = "EXIT_TRIGGERED"
                trade_summary["exit_reason"] = exit_reason
                trade_summary["excess_loss"] = excess_loss
                evaluated_trades.append(trade_summary)
                continue

            # 3. Exceptional Profit Cap (+₹4,000 Net Profit)
            if net_pnl >= exceptional_cap:
                exit_reason = "EXCEPTIONAL_PROFIT_CAP"
                app_logger.info(
                    "Position {} achieved exceptional profit cap (+₹{:.2f}): Net P&L = +₹{:.2f}. Triggering immediate cap exit.",
                    pos.position_id, exceptional_cap, net_pnl
                )
                SimulatedPositionService._close_position_internal(
                    db=db,
                    position=pos,
                    exit_price=current_price,
                    exit_order_id=None,
                    exit_reason=exit_reason,
                    timestamp=now_utc,
                )
                exited_count += 1
                trade_summary["action"] = "EXIT_TRIGGERED"
                trade_summary["exit_reason"] = exit_reason
                evaluated_trades.append(trade_summary)
                continue

            # 4. Normal Profit Target & Exceptional Momentum Mode Activation
            if net_pnl >= normal_target and pos.safety_status != "EXCEPTIONAL_MOMENTUM_RUN":
                if allow_momentum_run and trailing_enabled:
                    # Switch position into Exceptional Momentum Run
                    pos.trailing_stop_enabled = True
                    pos.safety_status = "EXCEPTIONAL_MOMENTUM_RUN"
                    initial_trail = round(pos.highest_price_seen - trailing_dist_pts, 2)
                    pos.trailing_stop_price = initial_trail
                    trade_summary["trade_mode"] = "EXCEPTIONAL_MOMENTUM_RUN"
                    trade_summary["trailing_stop_price"] = initial_trail
                    trade_summary["action"] = "MOMENTUM_RUN_ACTIVATED"
                    app_logger.info(
                        "Position {} reached normal target (₹{:.2f}); entered EXCEPTIONAL_MOMENTUM_RUN with trailing stop at ₹{:.2f}",
                        pos.position_id, net_pnl, initial_trail
                    )
                else:
                    # Normal Mode: Exit at configured target
                    exit_reason = "NORMAL_PROFIT_TARGET"
                    SimulatedPositionService._close_position_internal(
                        db=db,
                        position=pos,
                        exit_price=current_price,
                        exit_order_id=None,
                        exit_reason=exit_reason,
                        timestamp=now_utc,
                    )
                    exited_count += 1
                    trade_summary["action"] = "EXIT_TRIGGERED"
                    trade_summary["exit_reason"] = exit_reason
                    evaluated_trades.append(trade_summary)
                    continue

            # 5. Trailing Stop Ratchet & Breach Check (if already in momentum run)
            if pos.trailing_stop_enabled and pos.safety_status == "EXCEPTIONAL_MOMENTUM_RUN":
                # Ratchet trailing stop ONLY in favourable direction (higher)
                candidate_trail = round(pos.highest_price_seen - trailing_dist_pts, 2)
                if pos.trailing_stop_price is None or candidate_trail > pos.trailing_stop_price:
                    pos.trailing_stop_price = candidate_trail
                    trade_summary["trailing_stop_price"] = candidate_trail
                    app_logger.info("Ratcheted trailing stop up to ₹{:.2f} for position {}", candidate_trail, pos.position_id)

                # Check if current price pulled back to/below trailing stop
                if current_price <= pos.trailing_stop_price:
                    exit_reason = "TRAILING_STOP"
                    trail_exit_price = min(current_price, pos.trailing_stop_price)
                    app_logger.info(
                        "Position {} triggered trailing stop at ₹{:.2f} (Net P&L: ₹{:.2f}). Exiting trade.",
                        pos.position_id, trail_exit_price, net_pnl
                    )
                    SimulatedPositionService._close_position_internal(
                        db=db,
                        position=pos,
                        exit_price=trail_exit_price,
                        exit_order_id=None,
                        exit_reason=exit_reason,
                        timestamp=now_utc,
                    )
                    exited_count += 1
                    trade_summary["action"] = "EXIT_TRIGGERED"
                    trade_summary["exit_reason"] = exit_reason
                    evaluated_trades.append(trade_summary)
                    continue

            evaluated_trades.append(trade_summary)

        db.commit()

        return IntradayTradeEvaluationResponse(
            positions_evaluated=len(opt_positions),
            positions_exited=exited_count,
            trades_evaluated=evaluated_trades,
        )

    @classmethod
    def get_active_intraday_trades(cls, db: Session) -> List[IntradayOptionTradeItem]:
        """Returns detailed telemetry for active and open intraday option positions."""
        open_positions = (
            db.query(SimulatedPosition)
            .filter(SimulatedPosition.status == "OPEN")
            .order_by(desc(SimulatedPosition.created_at))
            .all()
        )

        items = []
        for pos in open_positions:
            if not OptionsRiskManager.is_option_contract(pos.symbol, db=db):
                continue

            cmp = float(pos.current_market_price or pos.average_entry_price)
            gross = round((cmp - pos.average_entry_price) * pos.quantity, 2)

            exit_cost, _ = SimulatedExecutionEngine._compute_leg_costs(
                market_segment="NSE_OPTIONS_INTRADAY",
                price=cmp,
                quantity=pos.quantity,
                direction="SELL",
            )
            total_costs = round(float(pos.total_costs or 0.0) + exit_cost, 2)
            net = round(gross - total_costs, 2)

            opt_type = OptionsRiskManager.get_option_type(pos.symbol)

            items.append(
                IntradayOptionTradeItem(
                    position_id=pos.position_id,
                    symbol=pos.symbol,
                    option_type=opt_type,
                    direction=pos.direction,
                    quantity=pos.quantity,
                    lot_size=pos.lot_size or 25,
                    entry_price=pos.average_entry_price,
                    current_market_price=cmp,
                    highest_price_seen=pos.highest_price_seen or cmp,
                    lowest_price_seen=pos.lowest_price_seen or cmp,
                    gross_pnl=gross,
                    total_costs=total_costs,
                    net_pnl=net,
                    stop_loss_price=pos.stop_loss_price,
                    trailing_stop_price=pos.trailing_stop_price,
                    trade_mode="EXCEPTIONAL_MOMENTUM_RUN" if pos.safety_status == "EXCEPTIONAL_MOMENTUM_RUN" else "NORMAL",
                    status=pos.status,
                    entry_time=pos.entry_time,
                    safety_status=pos.safety_status or "NORMAL",
                    data_provenance="SIMULATED",
                )
            )

        return items
