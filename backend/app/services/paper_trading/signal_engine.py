"""
Strategy Signal Engine (Phase 11: Multi-Factor Signal Evaluation).
Evaluates active strategies against live/simulated market data, synthesizing:
- Technical Indicators (RSI, EMA, VWAP, Supertrend)
- Market Structure (CPR levels, Daily Pivots, Candle Patterns)
- Options Analytics (PCR, Max Pain, Open Interest Walls)
- Multi-Factor Market Bias & Directional Conviction
- Data Freshness & Provenance Disclosures

Generates explainable, auditable signals with complete lists of fulfilled/unmet conditions,
invalidation parameters, explicit risk-reward, and heuristic conviction scores.
Never presents heuristic scores as statistical certainties.
"""

import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.app.core.logging import app_logger
from backend.app.models.paper_trading import Strategy, StrategyVersion, StrategySignal
from backend.app.models.instrument import Instrument
from backend.app.schemas.paper_trading import StrategySignalResponse
from backend.app.services.historical_data_service import HistoricalDataService
from backend.app.services.market_structure_service import MarketStructureEngine
from backend.app.services.indicators_service import TechnicalIndicatorEngine
from backend.app.services.options_service import OptionsAnalyticsService
from backend.app.services.market_bias.bias_service import MarketBiasService
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.simulated_feed_service import simulated_feed


class StrategySignalEngine:
    """Evaluates active strategies and generates structured trade signals."""

    @classmethod
    def evaluate_strategy_signals(
        cls,
        db: Session,
        strategy_id: Optional[str] = None,
        symbols: Optional[List[str]] = None,
        force_evaluate: bool = False,
    ) -> List[StrategySignalResponse]:
        """
        Runs signal evaluation across active strategies and configured instruments.
        Returns newly generated or active signals.
        """
        query = db.query(Strategy).filter(Strategy.is_active == True, Strategy.is_archived == False)
        if strategy_id:
            query = query.filter(Strategy.strategy_id == strategy_id)
        strategies = query.all()

        signals_emitted: List[StrategySignalResponse] = []
        now = datetime.now(timezone.utc)

        for strat in strategies:
            # Load active version parameters
            version = (
                db.query(StrategyVersion)
                .filter(StrategyVersion.strategy_id == strat.strategy_id, StrategyVersion.version_number == strat.active_version)
                .first()
            )
            if not version:
                continue

            params = json.loads(version.parameters_json)
            app_insts = json.loads(strat.applicable_instruments)
            target_symbols = [s for s in app_insts if not symbols or s in symbols]

            for sym in target_symbols:
                signal_res = cls._evaluate_single(
                    db=db,
                    strategy=strat,
                    version_number=strat.active_version,
                    params=params,
                    symbol=sym,
                    now=now,
                    force=force_evaluate,
                )
                if signal_res:
                    signals_emitted.append(signal_res)

        return signals_emitted

    @classmethod
    def _evaluate_single(
        cls,
        db: Session,
        strategy: Strategy,
        version_number: int,
        params: Dict[str, Any],
        symbol: str,
        now: datetime,
        force: bool = False,
    ) -> Optional[StrategySignalResponse]:
        """Evaluates a single instrument for a given strategy."""
        # 1. Resolve Instrument
        inst = db.query(Instrument).filter(
            (Instrument.tradingsymbol == symbol) | (Instrument.name == symbol) | (Instrument.underlying_symbol == symbol)
        ).first()
        inst_key = inst.instrument_key if inst else f"NSE_INDEX|{symbol}"

        # 2. Fetch recent candles
        candles_query = HistoricalDataService.get_candles(
            db, instrument_key=inst_key, timeframe=strategy.timeframe, page_size=60
        )
        candles = candles_query.candles if hasattr(candles_query, "candles") else []
        if not candles or len(candles) < 20:
            return None

        # Data Freshness & Provenance
        last_candle = candles[-1]
        last_ts = getattr(last_candle, "timestamp", now)
        freshness_eval = DataFreshnessService.evaluate_freshness("CANDLES_HTF", last_ts)
        freshness_status = freshness_eval.status
        is_sim = getattr(last_candle, "is_simulated", True)
        provenance = "SIMULATED" if is_sim else "REAL"

        # Check for existing recent active signal to prevent spamming
        ten_mins_ago = now - timedelta(minutes=15)
        existing = (
            db.query(StrategySignal)
            .filter(
                StrategySignal.strategy_id == strategy.strategy_id,
                StrategySignal.symbol == symbol,
                StrategySignal.status == "ACTIVE",
                StrategySignal.created_at >= ten_mins_ago,
            )
            .first()
        )
        if existing and not force:
            return cls._to_response(existing)

        # 3. Compute Technicals & Structure
        candle_dicts = [
            c.model_dump() if hasattr(c, "model_dump") else (c.__dict__ if hasattr(c, "__dict__") else c)
            for c in candles
        ]
        df = MarketStructureEngine._prepare_df(candle_dicts)
        ind_df = TechnicalIndicatorEngine.compute_all_indicators(df)
        prev_levels = MarketStructureEngine.calculate_previous_session_levels(df)
        pdh = float(prev_levels.get("pdh") or df["high"].max())
        pdl = float(prev_levels.get("pdl") or df["low"].min())
        pdc = float(prev_levels.get("pdc") or df["close"].iloc[-1])

        pivot = round((pdh + pdl + pdc) / 3.0, 2)
        cpr_bc = round((pdh + pdl) / 2.0, 2)
        cpr_tc = round((pivot - cpr_bc) + pivot, 2)

        last_row = ind_df.iloc[-1]
        current_price = float(last_row.get("close", 0.0))
        rsi = float(last_row.get("rsi_14", 50.0))
        ema_fast = float(last_row.get("ema_9", current_price))
        ema_slow = float(last_row.get("ema_21", current_price))
        vwap = float(last_row.get("vwap", current_price)) if "vwap" in ind_df.columns else current_price

        # 4. Market Bias & Options
        bias_res = MarketBiasService.get_latest_bias(db, symbol=symbol, force_refresh=False)
        bias_score = float(bias_res.combined_score) if bias_res and hasattr(bias_res, "combined_score") else 0.0
        raw_conv = float(bias_res.heuristic_conviction) if bias_res and hasattr(bias_res, "heuristic_conviction") else 0.6
        conviction = raw_conv * 100.0 if raw_conv <= 1.0 else raw_conv

        chain_res = OptionsAnalyticsService.generate_synthetic_chain(underlying_key=inst_key, spot_price=current_price)
        pcr = float(chain_res.pcr_oi) if chain_res and hasattr(chain_res, "pcr_oi") and chain_res.pcr_oi is not None else 1.0
        call_wall = float(chain_res.call_wall_strike) if chain_res and hasattr(chain_res, "call_wall_strike") and chain_res.call_wall_strike else current_price * 1.02
        put_wall = float(chain_res.put_wall_strike) if chain_res and hasattr(chain_res, "put_wall_strike") and chain_res.put_wall_strike else current_price * 0.98

        # 5. Evaluate Rule Criteria
        ind_rules = params.get("indicator_conditions", {})
        struct_rules = params.get("market_structure", {})
        opt_rules = params.get("options_analytics", {})
        bias_threshold = float(params.get("market_bias_threshold", 15.0))
        min_conviction = float(params.get("min_conviction_threshold", 60.0))

        conditions_satisfied: List[str] = []
        conditions_unmet: List[str] = []
        direction: Optional[str] = None

        # Check Bullish Conditions
        bullish_score = 0
        bearish_score = 0

        # Bias rule
        if bias_score >= bias_threshold:
            bullish_score += 1
            conditions_satisfied.append(f"Bullish Market Bias (+{bias_score:.1f} >= +{bias_threshold:.1f})")
        elif bias_score <= -bias_threshold:
            bearish_score += 1
            conditions_satisfied.append(f"Bearish Market Bias ({bias_score:.1f} <= -{bias_threshold:.1f})")
        else:
            conditions_unmet.append(f"Bias score {bias_score:.1f} does not cross threshold ±{bias_threshold:.1f}")

        # RSI rule
        rsi_bull = float(ind_rules.get("rsi_bullish_min", 52.0))
        rsi_bear = float(ind_rules.get("rsi_bearish_max", 48.0))
        if rsi >= rsi_bull:
            bullish_score += 1
            conditions_satisfied.append(f"RSI bullish ({rsi:.1f} >= {rsi_bull:.1f})")
        elif rsi <= rsi_bear:
            bearish_score += 1
            conditions_satisfied.append(f"RSI bearish ({rsi:.1f} <= {rsi_bear:.1f})")
        else:
            conditions_unmet.append(f"RSI neutral ({rsi:.1f})")

        # CPR / Structure rule
        if struct_rules.get("cpr_breakout", False):
            if current_price > cpr_tc:
                bullish_score += 1
                conditions_satisfied.append(f"Price above CPR Top Central Pivot ({current_price:.1f} > {cpr_tc:.1f})")
            elif current_price < cpr_bc:
                bearish_score += 1
                conditions_satisfied.append(f"Price below CPR Bottom Central Pivot ({current_price:.1f} < {cpr_bc:.1f})")
            else:
                conditions_unmet.append(f"Price inside Central Pivot Range ({cpr_bc:.1f} - {cpr_tc:.1f})")

        # VWAP confirmation
        if ind_rules.get("vwap_confirmation", True):
            if current_price > vwap:
                bullish_score += 1
                conditions_satisfied.append(f"Price above VWAP ({current_price:.1f} > {vwap:.1f})")
            elif current_price < vwap:
                bearish_score += 1
                conditions_satisfied.append(f"Price below VWAP ({current_price:.1f} < {vwap:.1f})")

        # Options confirmation
        min_pcr = float(opt_rules.get("min_pcr_bullish", 0.9))
        max_pcr = float(opt_rules.get("max_pcr_bearish", 0.8))
        if pcr >= min_pcr:
            bullish_score += 1
            conditions_satisfied.append(f"PCR supportive for bullish ({pcr:.2f} >= {min_pcr:.2f})")
        elif pcr <= max_pcr:
            bearish_score += 1
            conditions_satisfied.append(f"PCR supportive for bearish ({pcr:.2f} <= {max_pcr:.2f})")

        # Decide Direction
        if bullish_score >= 3 and bullish_score > bearish_score and conviction >= min_conviction:
            direction = "LONG"
        elif bearish_score >= 3 and bearish_score > bullish_score and conviction >= min_conviction:
            direction = "SHORT"
        elif force:
            direction = "LONG" if bias_score >= 0 else "SHORT"
            conditions_satisfied.append("Forced signal evaluation trigger")
        else:
            return None

        # 6. Calculate Entry, Stop Loss, Target, and R:R
        stop_type = params.get("stop_loss_type", "PIVOT_LEVEL")
        stop_val = float(params.get("stop_loss_value", 30.0))
        target_val = float(params.get("target_value", 2.0))

        if direction == "LONG":
            suggested_entry = current_price
            if stop_type == "PIVOT_LEVEL":
                stop_loss = round(min(pivot, current_price - stop_val), 2)
            else:
                stop_loss = round(current_price - stop_val, 2)
            risk = max(10.0, suggested_entry - stop_loss)
            target = round(suggested_entry + (risk * target_val), 2)
        else:
            suggested_entry = current_price
            if stop_type == "PIVOT_LEVEL":
                stop_loss = round(max(pivot, current_price + stop_val), 2)
            else:
                stop_loss = round(current_price + stop_val, 2)
            risk = max(10.0, stop_loss - suggested_entry)
            target = round(suggested_entry - (risk * target_val), 2)

        rr_ratio = round((abs(target - suggested_entry) / risk), 2) if risk > 0 else 2.0

        # Invalidation rules
        invalidation = [
            f"Adverse breach of stop-loss level ₹{stop_loss:.2f}",
            "Directional bias reversal into opposite regime",
            "Data feed disconnect or stale candle threshold breach (>15m)",
            f"Market session closing square-off at {params.get('session_end_time', '15:15')}",
        ]

        evidence = {
            "current_price": current_price,
            "rsi_14": round(rsi, 2),
            "ema_9": round(ema_fast, 2),
            "ema_21": round(ema_slow, 2),
            "vwap": round(vwap, 2),
            "cpr_pivot": round(pivot, 2),
            "cpr_tc": round(cpr_tc, 2),
            "cpr_bc": round(cpr_bc, 2),
            "options_pcr": round(pcr, 2),
            "call_wall": round(call_wall, 2),
            "put_wall": round(put_wall, 2),
            "bias_score": round(bias_score, 2),
            "conviction": round(conviction, 2),
        }

        # 7. Record Signal in Database
        signal_id = f"sig_{uuid.uuid4().hex[:12]}"
        sig = StrategySignal(
            signal_id=signal_id,
            strategy_id=strategy.strategy_id,
            version_number=version_number,
            symbol=symbol,
            timeframe=strategy.timeframe,
            direction=direction,
            signal_timestamp=now,
            reference_price=current_price,
            suggested_entry_price=suggested_entry,
            stop_loss_price=stop_loss,
            target_price=target,
            reward_to_risk_ratio=rr_ratio,
            conditions_satisfied_json=json.dumps(conditions_satisfied),
            conditions_unmet_json=json.dumps(conditions_unmet),
            supporting_evidence_json=json.dumps(evidence),
            invalidation_conditions_json=json.dumps(invalidation),
            conviction_score=round(conviction, 1),
            provenance=provenance,
            freshness_status=freshness_status,
            status="ACTIVE",
            created_at=now,
        )
        db.add(sig)
        db.commit()
        db.refresh(sig)

        app_logger.info(
            "Emitted strategy signal: {} {} on {} (Entry: ₹{:.2f}, SL: ₹{:.2f}, TP: ₹{:.2f})",
            strategy.strategy_id, direction, symbol, suggested_entry, stop_loss, target
        )
        return cls._to_response(sig)

    @classmethod
    def get_active_signals(
        cls,
        db: Session,
        symbol: Optional[str] = None,
        strategy_id: Optional[str] = None,
        limit: int = 50,
    ) -> List[StrategySignalResponse]:
        """Returns recent signals filtered by status or strategy."""
        query = db.query(StrategySignal)
        if symbol:
            query = query.filter(StrategySignal.symbol == symbol)
        if strategy_id:
            query = query.filter(StrategySignal.strategy_id == strategy_id)
        signals = query.order_by(desc(StrategySignal.created_at)).limit(limit).all()
        return [cls._to_response(s) for s in signals]

    @classmethod
    def invalidate_signal(cls, db: Session, signal_id: str, reason: str) -> Optional[StrategySignalResponse]:
        """Marks an active signal as INVALIDATED with reason recorded."""
        sig = db.query(StrategySignal).filter(StrategySignal.signal_id == signal_id).first()
        if not sig:
            return None
        sig.status = "INVALIDATED"
        inv = json.loads(sig.invalidation_conditions_json)
        inv.append(f"Triggered invalidation: {reason} at {datetime.now(timezone.utc).isoformat()}")
        sig.invalidation_conditions_json = json.dumps(inv)
        db.commit()
        db.refresh(sig)
        return cls._to_response(sig)

    @classmethod
    def expire_stale_signals(cls, db: Session, max_age_hours: int = 6) -> int:
        """Expires active signals older than threshold."""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=max_age_hours)
        count = (
            db.query(StrategySignal)
            .filter(StrategySignal.status == "ACTIVE", StrategySignal.created_at < cutoff)
            .update({"status": "EXPIRED"})
        )
        if count > 0:
            db.commit()
        return count

    @classmethod
    def _to_response(cls, sig: StrategySignal) -> StrategySignalResponse:
        return StrategySignalResponse(
            id=sig.id,
            signal_id=sig.signal_id,
            strategy_id=sig.strategy_id,
            version_number=sig.version_number,
            symbol=sig.symbol,
            timeframe=sig.timeframe,
            direction=sig.direction,
            signal_timestamp=sig.signal_timestamp,
            reference_price=sig.reference_price,
            suggested_entry_price=sig.suggested_entry_price,
            stop_loss_price=sig.stop_loss_price,
            target_price=sig.target_price,
            reward_to_risk_ratio=sig.reward_to_risk_ratio,
            conditions_satisfied=json.loads(sig.conditions_satisfied_json),
            conditions_unmet=json.loads(sig.conditions_unmet_json),
            supporting_evidence=json.loads(sig.supporting_evidence_json),
            invalidation_conditions=json.loads(sig.invalidation_conditions_json),
            conviction_score=sig.conviction_score,
            provenance=sig.provenance,
            freshness_status=sig.freshness_status,
            status=sig.status,
            created_at=sig.created_at,
        )
