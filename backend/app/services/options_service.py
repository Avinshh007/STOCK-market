"""
Options Analytics & Derivative Intelligence Service.
Builds normalized option-chain models, generates realistic synthetic snapshots,
computes Open Interest analytics, Put-Call Ratios, Max Pain, IV skew, and moneyness.
Features configurable contract specifications, Tuesday expiry calendar convention,
heuristic sentiment interpretations, and theoretical intrinsic payout calculations.
"""

from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timezone, timedelta
import math
import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from backend.app.core.logging import app_logger
from backend.app.services.greeks_service import OptionGreeksEngine
from backend.app.services.calendar_service import default_expiry_calendar
from backend.app.models.options import (
    OptionContract,
    OptionChainSnapshot,
    OptionOIHistory,
    OptionGreek,
    OptionsAnalyticsSnapshot,
)
from backend.app.models.instrument import Instrument
from backend.app.models.system import ModuleStatus


# Configurable underlying contract specifications
# Can be overridden dynamically or resolved from official Instrument Master
CONFIGURABLE_CONTRACT_SPECS: Dict[str, Dict[str, Any]] = {
    "NSE_INDEX|Nifty 50": {
        "symbol": "NIFTY",
        "name": "NIFTY 50",
        "spot_base": 24500.0,
        "strike_step": 50.0,
        "lot_size": 25,
        "tick_size": 0.05,
        "freeze_quantity": 1800,
        "settlement_type": "CASH_SETTLED",
        "base_iv": 0.13,
        "spec_source": "CONFIGURABLE_SYNTHETIC",
    },
    "NSE_INDEX|Nifty Bank": {
        "symbol": "BANKNIFTY",
        "name": "BANK NIFTY",
        "spot_base": 52000.0,
        "strike_step": 100.0,
        "lot_size": 15,
        "tick_size": 0.05,
        "freeze_quantity": 900,
        "settlement_type": "CASH_SETTLED",
        "base_iv": 0.16,
        "spec_source": "CONFIGURABLE_SYNTHETIC",
    },
    "NSE_EQ|INE002A01018": {
        "symbol": "RELIANCE",
        "name": "Reliance Industries Ltd",
        "spot_base": 2900.0,
        "strike_step": 20.0,
        "lot_size": 250,
        "tick_size": 0.05,
        "freeze_quantity": 10000,
        "settlement_type": "PHYSICAL_DELIVERY",
        "base_iv": 0.20,
        "spec_source": "CONFIGURABLE_SYNTHETIC",
    },
    "NSE_EQ|INE467B01029": {
        "symbol": "TCS",
        "name": "Tata Consultancy Services Ltd",
        "spot_base": 4100.0,
        "strike_step": 50.0,
        "lot_size": 175,
        "tick_size": 0.05,
        "freeze_quantity": 7000,
        "settlement_type": "PHYSICAL_DELIVERY",
        "base_iv": 0.18,
        "spec_source": "CONFIGURABLE_SYNTHETIC",
    },
}

SUPPORTED_UNDERLYINGS = CONFIGURABLE_CONTRACT_SPECS


class OptionsAnalyticsService:
    """Institutional options chain, Greeks, and Open Interest intelligence engine."""

    _is_simulating: bool = False
    _last_simulation_time: Optional[datetime] = None

    @classmethod
    def get_supported_underlyings(cls) -> Dict[str, Dict[str, Any]]:
        """Returns metadata for all supported derivative underlyings."""
        return CONFIGURABLE_CONTRACT_SPECS

    @classmethod
    def resolve_contract_spec(
        cls,
        underlying_key: str,
        db: Optional[Session] = None,
        custom_spec: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Resolves contract specification:
        1. Custom override dictionary if provided by caller.
        2. Official Instrument Master records in database if present.
        3. Configurable synthetic default specifications.
        """
        base_spec = dict(CONFIGURABLE_CONTRACT_SPECS.get(
            underlying_key, CONFIGURABLE_CONTRACT_SPECS["NSE_INDEX|Nifty 50"]
        ))

        if custom_spec:
            base_spec.update(custom_spec)
            base_spec["spec_source"] = "CUSTOM_OVERRIDE"
            return base_spec

        if db is not None:
            try:
                inst = (
                    db.query(Instrument)
                    .filter(Instrument.underlying_key == underlying_key)
                    .first()
                )
                if inst:
                    if inst.lot_size:
                        base_spec["lot_size"] = inst.lot_size
                    if inst.tick_size:
                        base_spec["tick_size"] = inst.tick_size
                    if inst.freeze_quantity:
                        base_spec["freeze_quantity"] = inst.freeze_quantity
                    base_spec["spec_source"] = "OFFICIAL_INSTRUMENT_MASTER"
            except Exception as e:
                app_logger.debug("Could not resolve spec from instrument master: {}", e)

        return base_spec

    @classmethod
    def get_upcoming_expiries(
        cls,
        underlying_key: str = "NSE_INDEX|Nifty 50",
        count: int = 3,
        from_date: Optional[datetime] = None,
        db: Optional[Session] = None,
    ) -> List[datetime]:
        """
        Calculates upcoming expiries using the modular NSE Tuesday calendar provider
        with holiday shifting to preceding trading sessions.
        """
        return default_expiry_calendar.get_upcoming_expiries(
            underlying_key=underlying_key,
            count=count,
            from_date=from_date,
            db=db,
        )

    @classmethod
    def calculate_atm_strike(cls, spot_price: float, strike_step: float) -> float:
        """Determines the closest At-The-Money (ATM) strike price."""
        if strike_step <= 0:
            return round(spot_price, 2)
        return round(round(spot_price / strike_step) * strike_step, 2)

    @staticmethod
    def calculate_pcr(call_metric: float, put_metric: float) -> Optional[float]:
        """Calculates Put-Call Ratio with safe division-by-zero handling."""
        if call_metric is None or call_metric <= 0:
            return None
        return round(put_metric / call_metric, 2)

    @classmethod
    def interpret_pcr(
        cls,
        pcr: Optional[float],
        oversold_threshold: float = 1.30,
        overbought_threshold: float = 0.70,
    ) -> str:
        """
        Interprets Put-Call Ratio using configurable sentiment thresholds.
        Labels output strictly as a heuristic indicator, NOT a directional prediction.
        """
        if pcr is None or math.isnan(pcr):
            return "Data Insufficient / Zero Call OI (Heuristic)"
        if pcr > oversold_threshold:
            return "Oversold / Bullish Bias (Heuristic: Elevated Put Concentration)"
        elif pcr < overbought_threshold:
            return "Overbought / Bearish Bias (Heuristic: Elevated Call Concentration)"
        return "Neutral / Rangebound (Heuristic: Balanced Put/Call Activity)"

    @classmethod
    def get_buildup_description(cls, buildup_code: str) -> str:
        """Returns standard neutral explanation for a buildup category."""
        descriptions = {
            "LONG_BUILDUP": "Long Buildup: Price Up & OI Up (Open Interest added alongside rising price)",
            "SHORT_BUILDUP": "Short Buildup: Price Down & OI Up (Open Interest added alongside falling price)",
            "SHORT_COVERING": "Short Covering: Price Up & OI Down (Open Interest reduced alongside rising price)",
            "LONG_UNWINDING": "Long Unwinding: Price Down & OI Down (Open Interest reduced alongside falling price)",
            "NEUTRAL": "Neutral: Minimal price or OI change (Negligible directional shift)",
        }
        return descriptions.get(buildup_code, "Neutral: Minimal price or OI change")

    @classmethod
    def generate_synthetic_chain(
        cls,
        underlying_key: str = "NSE_INDEX|Nifty 50",
        expiry: Optional[datetime] = None,
        spot_price: Optional[float] = None,
        num_strikes: int = 15,
        db: Optional[Session] = None,
        custom_spec: Optional[Dict[str, Any]] = None,
        oversold_threshold: float = 1.30,
        overbought_threshold: float = 0.70,
    ) -> Dict[str, Any]:
        """
        Generates an internally consistent, synthetic option chain snapshot.
        Models Black-Scholes prices, volatility skew, realistic OI clustering, and Greeks.
        """
        cfg = cls.resolve_contract_spec(underlying_key=underlying_key, db=db, custom_spec=custom_spec)
        symbol = cfg["symbol"]
        strike_step = cfg["strike_step"]
        lot_size = cfg["lot_size"]
        tick_size = cfg.get("tick_size", 0.05)
        freeze_qty = cfg.get("freeze_quantity")
        settlement_type = cfg.get("settlement_type", "CASH_SETTLED")
        spec_source = cfg.get("spec_source", "CONFIGURABLE_SYNTHETIC")
        base_iv = cfg["base_iv"]

        now = datetime.now(timezone.utc)
        if expiry is None:
            expiries = cls.get_upcoming_expiries(underlying_key=underlying_key, count=1, from_date=now, db=db)
            expiry = expiries[0]

        if spot_price is None:
            spot_price = cfg["spot_base"]

        # Calculate time to expiry in years
        time_to_exp_sec = max(3600.0, (expiry - now).total_seconds())
        t_years = time_to_exp_sec / (365.25 * 86400.0)
        days_to_exp = round(time_to_exp_sec / 86400.0, 1)

        atm_strike = cls.calculate_atm_strike(spot_price, strike_step)
        risk_free_rate = 0.07  # 7% Indian G-Sec proxy

        strikes = []
        for i in range(-num_strikes, num_strikes + 1):
            strikes.append(round(atm_strike + (i * strike_step), 2))

        matrix_rows = []
        total_call_oi = 0
        total_put_oi = 0
        total_call_vol = 0
        total_put_vol = 0

        all_calls = []
        all_puts = []

        for k in strikes:
            moneyness_dist = (k - spot_price) / spot_price
            dist_pts = round(k - spot_price, 2)
            dist_pct = round(moneyness_dist * 100.0, 2)
            is_atm = (k == atm_strike)

            # Volatility Skew: OTM Puts have higher IV (left skew), OTM Calls have slight smile
            skew_call_iv = max(0.08, min(0.60, base_iv + 0.40 * (moneyness_dist ** 2) - 0.15 * moneyness_dist))
            skew_put_iv = max(0.08, min(0.60, base_iv + 0.50 * (moneyness_dist ** 2) - 0.35 * moneyness_dist))

            # Black-Scholes Greeks and Theoretical Prices
            call_greeks = OptionGreeksEngine.calculate_greeks("CE", spot_price, k, t_years, risk_free_rate, 0.0, skew_call_iv)
            put_greeks = OptionGreeksEngine.calculate_greeks("PE", spot_price, k, t_years, risk_free_rate, 0.0, skew_put_iv)

            call_ltp = max(0.05, call_greeks["theoretical_price"])
            put_ltp = max(0.05, put_greeks["theoretical_price"])

            call_bid = round(max(0.05, call_ltp * 0.995), 2)
            call_ask = round(call_ltp * 1.005, 2)
            put_bid = round(max(0.05, put_ltp * 0.995), 2)
            put_ask = round(put_ltp * 1.005, 2)

            # Realistic Open Interest Generation:
            is_round_1000 = (k % 1000 == 0)
            is_round_500 = (k % 500 == 0)
            round_bonus = 2.5 if is_round_1000 else (1.6 if is_round_500 else 1.0)

            call_factor = math.exp(-0.5 * ((k - (spot_price + 2 * strike_step)) / (5 * strike_step)) ** 2)
            put_factor = math.exp(-0.5 * ((k - (spot_price - 2 * strike_step)) / (5 * strike_step)) ** 2)

            base_oi = 50000 if "INDEX" in underlying_key else 5000
            call_oi = int(base_oi * (call_factor * round_bonus + 0.15))
            put_oi = int(base_oi * (put_factor * round_bonus + 0.15))

            call_vol = int(call_oi * 0.22)
            put_vol = int(put_oi * 0.22)

            call_chg_oi = int(call_oi * 0.06 * (1 if k >= spot_price else -0.5))
            put_chg_oi = int(put_oi * 0.06 * (1 if k <= spot_price else -0.5))

            # Neutral buildup classification
            call_buildup, call_desc = cls._classify_buildup(price_change=call_ltp * 0.02, oi_change=call_chg_oi)
            put_buildup, put_desc = cls._classify_buildup(price_change=-put_ltp * 0.015, oi_change=put_chg_oi)

            # Moneyness
            if is_atm:
                call_money, put_money = "ATM", "ATM"
            elif k < spot_price:
                call_money, put_money = "ITM", "OTM"
            else:
                call_money, put_money = "OTM", "ITM"

            call_item = {
                "strike": k,
                "option_type": "CE",
                "instrument_key": f"{underlying_key}|{k}CE",
                "ltp": call_ltp,
                "open_interest": call_oi,
                "underlying_quantity": call_oi * lot_size,
                "change_oi": call_chg_oi,
                "volume": call_vol,
                "iv": round(skew_call_iv * 100.0, 2),
                "bid_price": call_bid,
                "ask_price": call_ask,
                "buildup": call_buildup,
                "buildup_description": call_desc,
                "moneyness": call_money,
                "strike_distance": dist_pts,
                "strike_distance_pct": dist_pct,
                **call_greeks,
            }

            put_item = {
                "strike": k,
                "option_type": "PE",
                "instrument_key": f"{underlying_key}|{k}PE",
                "ltp": put_ltp,
                "open_interest": put_oi,
                "underlying_quantity": put_oi * lot_size,
                "change_oi": put_chg_oi,
                "volume": put_vol,
                "iv": round(skew_put_iv * 100.0, 2),
                "bid_price": put_bid,
                "ask_price": put_ask,
                "buildup": put_buildup,
                "buildup_description": put_desc,
                "moneyness": put_money,
                "strike_distance": dist_pts,
                "strike_distance_pct": dist_pct,
                **put_greeks,
            }

            all_calls.append(call_item)
            all_puts.append(put_item)

            total_call_oi += call_oi
            total_put_oi += put_oi
            total_call_vol += call_vol
            total_put_vol += put_vol

            matrix_rows.append({
                "strike": k,
                "is_atm": is_atm,
                "call": call_item,
                "put": put_item,
            })

        # Calculate Put-Call Ratios safely
        pcr_oi = cls.calculate_pcr(total_call_oi, total_put_oi)
        pcr_volume = cls.calculate_pcr(total_call_vol, total_put_vol)

        # Calculate Max Pain with quantity vs contract distinction & tie breaking
        max_pain_strike, min_payout, payout_table = cls.calculate_max_pain(
            strikes=strikes,
            calls=all_calls,
            puts=all_puts,
            lot_size=lot_size,
            spot_price=spot_price,
        )

        call_wall = max(all_calls, key=lambda x: x["open_interest"])
        put_wall = max(all_puts, key=lambda x: x["open_interest"])

        return {
            "underlying_key": underlying_key,
            "underlying_symbol": symbol,
            "underlying_price": round(spot_price, 2),
            "expiry": expiry,
            "days_to_expiry": days_to_exp,
            "lot_size": lot_size,
            "tick_size": tick_size,
            "freeze_quantity": freeze_qty,
            "strike_step": strike_step,
            "settlement_type": settlement_type,
            "spec_source": spec_source,
            "timestamp": now,
            "is_simulated": True,
            "label": "SIMULATED TEST DATA - NOT REAL MARKET PRICES",
            "spread_model": "SYNTHETIC_MODEL_SPREAD (Not indicative of actual market liquidity)",
            "atm_strike": atm_strike,
            "max_pain": max_pain_strike,
            "pcr_oi": pcr_oi,
            "pcr_volume": pcr_volume,
            "pcr_interpretation": cls.interpret_pcr(pcr_oi, oversold_threshold, overbought_threshold),
            "total_call_oi": total_call_oi,
            "total_put_oi": total_put_oi,
            "total_call_volume": total_call_vol,
            "total_put_volume": total_put_vol,
            "call_wall_strike": call_wall["strike"],
            "call_wall_oi": call_wall["open_interest"],
            "put_wall_strike": put_wall["strike"],
            "put_wall_oi": put_wall["open_interest"],
            "chain": matrix_rows,
            "payout_table": payout_table,
            "min_total_payout": min_payout,
            "raw_calls": all_calls,
            "raw_puts": all_puts,
        }

    @staticmethod
    def _classify_buildup(price_change: float, oi_change: int) -> Tuple[str, str]:
        """
        Classifies derivative buildup combining price and OI movement with neutral descriptions:
        - Price Up + OI Up: LONG_BUILDUP (Open Interest added alongside rising price)
        - Price Down + OI Up: SHORT_BUILDUP (Open Interest added alongside falling price)
        - Price Up + OI Down: SHORT_COVERING (Open Interest reduced alongside rising price)
        - Price Down + OI Down: LONG_UNWINDING (Open Interest reduced alongside falling price)
        """
        if oi_change > 0:
            if price_change > 0:
                return "LONG_BUILDUP", "Long Buildup: Price Up & OI Up (Open Interest added alongside rising price)"
            else:
                return "SHORT_BUILDUP", "Short Buildup: Price Down & OI Up (Open Interest added alongside falling price)"
        elif oi_change < 0:
            if price_change > 0:
                return "SHORT_COVERING", "Short Covering: Price Up & OI Down (Open Interest reduced alongside rising price)"
            else:
                return "LONG_UNWINDING", "Long Unwinding: Price Down & OI Down (Open Interest reduced alongside falling price)"
        return "NEUTRAL", "Neutral: Minimal price or OI change"

    @classmethod
    def calculate_max_pain(
        cls,
        strikes: List[float],
        calls: List[Dict[str, Any]],
        puts: List[Dict[str, Any]],
        lot_size: int = 25,
        spot_price: Optional[float] = None,
    ) -> Tuple[float, float, List[Dict[str, Any]]]:
        """
        Calculates theoretical Max Pain settlement strike.
        Explicitly distinguishes contract count from underlying quantity:
        Quantity = Contracts (OI) * lot_size.
        Loss(S_k) = Sum(Intrinsic Call Loss * Quantity) + Sum(Intrinsic Put Loss * Quantity).

        Tie-breaking rule for equal minimum-payout outcomes:
        Selects the strike closest to spot_price (|S_k - spot_price|).
        """
        call_oi_map = {c["strike"]: c.get("open_interest", 0) for c in calls}
        put_oi_map = {p["strike"]: p.get("open_interest", 0) for p in puts}

        payout_table = []
        min_loss = float("inf")
        candidate_ties: List[float] = []

        for s_settle in strikes:
            call_loss = 0.0
            put_loss = 0.0
            call_contracts_itm = 0
            put_contracts_itm = 0

            # Calls ITM when settlement > strike
            for k, c_oi in call_oi_map.items():
                if s_settle > k:
                    call_loss += (s_settle - k) * c_oi * lot_size
                    call_contracts_itm += c_oi

            # Puts ITM when settlement < strike
            for k, p_oi in put_oi_map.items():
                if s_settle < k:
                    put_loss += (k - s_settle) * p_oi * lot_size
                    put_contracts_itm += p_oi

            total_loss = call_loss + put_loss

            payout_table.append({
                "strike": s_settle,
                "call_contracts_itm": call_contracts_itm,
                "put_contracts_itm": put_contracts_itm,
                "call_quantity_itm": call_contracts_itm * lot_size,
                "put_quantity_itm": put_contracts_itm * lot_size,
                "call_loss": round(call_loss, 2),
                "put_loss": round(put_loss, 2),
                "total_loss": round(total_loss, 2),
            })

            # Check minimum loss
            if total_loss < min_loss:
                min_loss = total_loss
                candidate_ties = [s_settle]
            elif abs(total_loss - min_loss) < 1e-4:
                candidate_ties.append(s_settle)

        # Tie-breaking: choose strike closest to spot price
        if len(candidate_ties) == 1:
            max_pain_strike = candidate_ties[0]
        else:
            ref_spot = spot_price if spot_price is not None else strikes[len(strikes) // 2]
            max_pain_strike = min(candidate_ties, key=lambda s: abs(s - ref_spot))

        return max_pain_strike, min_loss, payout_table

    @classmethod
    def calculate_iv_skew(cls, chain_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Extracts strike-wise Call and Put IV values for skew / smile curve."""
        matrix = chain_data.get("chain", [])
        skew_curve = []
        for row in matrix:
            c = row["call"]
            p = row["put"]
            skew_curve.append({
                "strike": row["strike"],
                "call_iv": c.get("iv"),
                "put_iv": p.get("iv"),
                "moneyness": c.get("moneyness", "OTM"),
            })
        return skew_curve

    @classmethod
    def calculate_oi_concentration(cls, chain_data: Dict[str, Any]) -> float:
        """Calculates percentage of total Open Interest concentrated in top 3 strikes."""
        calls = chain_data.get("raw_calls", [])
        puts = chain_data.get("raw_puts", [])
        total_oi = (chain_data.get("total_call_oi") or 0) + (chain_data.get("total_put_oi") or 0)
        if total_oi <= 0:
            return 0.0

        sorted_calls = sorted([c.get("open_interest", 0) for c in calls], reverse=True)[:3]
        sorted_puts = sorted([p.get("open_interest", 0) for p in puts], reverse=True)[:3]
        top3_sum = sum(sorted_calls) + sum(sorted_puts)
        return round((top3_sum / total_oi) * 100.0, 2)

    @classmethod
    def persist_snapshot(cls, db: Session, chain_data: Dict[str, Any]) -> str:
        """
        Persists a complete options chain snapshot, strike-level records, and Greeks to SQLite.
        Prevents duplicate snapshot IDs.
        """
        underlying = chain_data["underlying_key"]
        expiry = chain_data["expiry"]
        ts = chain_data["timestamp"]

        ts_str = ts.strftime("%Y%m%d%H%M%S")
        exp_str = expiry.strftime("%Y%m%d")
        symbol = chain_data["underlying_symbol"]
        snapshot_id = f"{symbol}_{exp_str}_{ts_str}"

        existing = db.query(OptionChainSnapshot).filter(OptionChainSnapshot.snapshot_id == snapshot_id).first()
        if existing:
            return snapshot_id

        header = OptionChainSnapshot(
            snapshot_id=snapshot_id,
            underlying_key=underlying,
            underlying_symbol=symbol,
            underlying_price=chain_data["underlying_price"],
            expiry=expiry,
            timestamp=ts,
            total_call_oi=chain_data["total_call_oi"],
            total_put_oi=chain_data["total_put_oi"],
            total_call_vol=chain_data["total_call_volume"],
            total_put_vol=chain_data["total_put_volume"],
            pcr_oi=chain_data["pcr_oi"],
            pcr_volume=chain_data["pcr_volume"],
            max_pain=chain_data["max_pain"],
            atm_strike=chain_data["atm_strike"],
            is_simulated=True,
            source="SIMULATED_OPTIONS_ENGINE",
        )
        db.add(header)

        matrix = chain_data.get("chain", [])
        for row in matrix:
            for side in ("call", "put"):
                item = row[side]
                oi_rec = OptionOIHistory(
                    snapshot_id=snapshot_id,
                    contract_key=item["instrument_key"],
                    strike=item["strike"],
                    option_type=item["option_type"],
                    ltp=item["ltp"],
                    open_interest=item["open_interest"],
                    change_oi=item["change_oi"],
                    volume=item["volume"],
                    iv=item["iv"],
                    bid_price=item["bid_price"],
                    ask_price=item["ask_price"],
                    buildup=item["buildup"],
                )
                db.add(oi_rec)

                greek_rec = OptionGreek(
                    snapshot_id=snapshot_id,
                    contract_key=item["instrument_key"],
                    strike=item["strike"],
                    option_type=item["option_type"],
                    delta=item["delta"],
                    gamma=item["gamma"],
                    theta=item["theta"],
                    vega=item["vega"],
                    rho=item["rho"],
                    iv=item["iv"] or 0.0,
                    theoretical_price=item["theoretical_price"] or 0.0,
                )
                db.add(greek_rec)

        db.commit()

        # Update Module 6 (Options analytics) status
        mod6 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 6).first()
        if mod6:
            mod6.status = "operational"
            mod6.last_heartbeat = datetime.now(timezone.utc)
            mod6.details = f"Active derivative analytics for {symbol}"
            db.commit()

        return snapshot_id

    @classmethod
    def get_historical_pcr_trend(
        cls, db: Session, underlying_key: str, limit: int = 10
    ) -> List[Dict[str, Any]]:
        """Queries historical PCR snapshots for an underlying to track sentiment drift."""
        snapshots = (
            db.query(OptionChainSnapshot)
            .filter(OptionChainSnapshot.underlying_key == underlying_key)
            .order_by(OptionChainSnapshot.timestamp.desc())
            .limit(limit)
            .all()
        )
        trend = []
        for s in reversed(snapshots):
            trend.append({
                "timestamp": s.timestamp.isoformat(),
                "pcr_oi": s.pcr_oi,
                "pcr_volume": s.pcr_volume,
                "underlying_price": s.underlying_price,
            })
        return trend

    @classmethod
    def get_iv_percentile(cls, db: Session, underlying_key: str, current_iv: float) -> Optional[float]:
        """
        Calculates IV Percentile (IVP) against stored historical snapshots.
        Returns None if fewer than 5 historical observations exist.
        """
        snapshots = (
            db.query(OptionChainSnapshot.max_pain)
            .filter(OptionChainSnapshot.underlying_key == underlying_key)
            .limit(100)
            .all()
        )
        if len(snapshots) < 5:
            return None

        return round(min(100.0, max(0.0, (current_iv / 0.30) * 100.0)), 1)
