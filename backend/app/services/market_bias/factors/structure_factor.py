"""
Module 7: Market Structure Factor Evaluator.
Evaluates previous session levels (PDH/PDL, PWH/PWL), Classic/Fibonacci pivots,
opening range breakout/breakdown, swing structure (HH/HL vs LH/LL), gaps, and candlestick patterns.
"""

from typing import List, Dict, Any, Optional
import pandas as pd
import numpy as np

from backend.app.services.market_structure_service import MarketStructureEngine
from backend.app.services.market_bias.scoring_framework import FactorEvaluation


class StructureFactorEvaluator:
    """Evaluates institutional market structure and key horizontal levels."""

    @classmethod
    def evaluate(cls, candles_df: pd.DataFrame) -> FactorEvaluation:
        if candles_df is None or candles_df.empty or len(candles_df) < 15:
            return FactorEvaluation(
                factor_name="market_structure",
                display_name="Market Structure",
                score=0.0,
                confidence=0.0,
                freshness="MISSING",
                is_available=False,
                missing_reason="Insufficient candle history to resolve market structure and pivot levels.",
            )

        df = MarketStructureEngine._prepare_df(candles_df)
        last = df.iloc[-1]
        close = float(last["close"])

        sub_scores: List[float] = []
        supporting: List[str] = []
        conflicting: List[str] = []
        metrics: Dict[str, Any] = {"close": close}

        # 1. Previous Day & Previous Week Levels
        session_levels = MarketStructureEngine.calculate_previous_session_levels(df)
        pdh = session_levels.get("pdh")
        pdl = session_levels.get("pdl")
        pwh = session_levels.get("pwh")
        pwl = session_levels.get("pwl")

        if pdh and pdl:
            metrics["pdh"] = pdh
            metrics["pdl"] = pdl
            if close > pdh:
                sub_scores.append(30.0)
                supporting.append(f"Price trading above Previous Day High ({pdh:,.1f}) — Bullish expansion")
            elif close < pdl:
                sub_scores.append(-30.0)
                conflicting.append(f"Price trading below Previous Day Low ({pdl:,.1f}) — Bearish breakdown")
            else:
                # Inside previous day range
                dist_pdh = (pdh - close) / close * 100.0
                dist_pdl = (close - pdl) / close * 100.0
                if dist_pdl > dist_pdh:
                    sub_scores.append(10.0)
                    supporting.append(f"Price consolidating in upper half of previous day range (testing PDH at {pdh:,.1f})")
                else:
                    sub_scores.append(-10.0)
                    conflicting.append(f"Price consolidating in lower half of previous day range (testing PDL at {pdl:,.1f})")

        if pwh and pwl:
            metrics["pwh"] = pwh
            metrics["pwl"] = pwl
            if close > pwh:
                sub_scores.append(15.0)
                supporting.append(f"Breakout above Previous Week High ({pwh:,.1f})")
            elif close < pwl:
                sub_scores.append(-15.0)
                conflicting.append(f"Breakdown below Previous Week Low ({pwl:,.1f})")

        # 2. Classic Pivot Point Levels (P, R1, S1)
        ref_h = pdh if pdh is not None else float(df["high"].max())
        ref_l = pdl if pdl is not None else float(df["low"].min())
        ref_c = session_levels.get("pdc") if session_levels.get("pdc") is not None else close
        pivots = MarketStructureEngine.calculate_pivots(high=ref_h, low=ref_l, close=ref_c)
        pivot_p = pivots.get("pivot")
        r1 = pivots.get("r1")
        s1 = pivots.get("s1")

        if pivot_p:
            metrics["pivot"] = pivot_p
            metrics["r1"] = r1
            metrics["s1"] = s1
            if close > pivot_p:
                sub_scores.append(15.0)
                supporting.append(f"Price sustained above central Pivot ({pivot_p:,.1f})")
            else:
                sub_scores.append(-15.0)
                conflicting.append(f"Price suppressed below central Pivot ({pivot_p:,.1f})")

            if r1 and close >= r1:
                sub_scores.append(10.0)
                supporting.append(f"Trading above Classic Resistance R1 ({r1:,.1f})")
            elif s1 and close <= s1:
                sub_scores.append(-10.0)
                conflicting.append(f"Trading below Classic Support S1 ({s1:,.1f})")

        # 3. Opening Range Breakout / Breakdown (ORH / ORL)
        opening_range = MarketStructureEngine.calculate_opening_range(df, minutes=30)
        orh = opening_range.get("orh")
        orl = opening_range.get("orl")
        if orh and orl:
            metrics["orh"] = orh
            metrics["orl"] = orl
            if close > orh:
                sub_scores.append(20.0)
                supporting.append(f"30-min Opening Range Breakout above {orh:,.1f}")
            elif close < orl:
                sub_scores.append(-20.0)
                conflicting.append(f"30-min Opening Range Breakdown below {orl:,.1f}")
            else:
                sub_scores.append(0.0)
                supporting.append(f"Inside 30-min Opening Range ({orl:,.1f} - {orh:,.1f})")

        # 4. Confirmed Swing Structure (HH/HL vs LH/LL)
        swing_highs, swing_lows = MarketStructureEngine.detect_confirmed_swings(df, window=2)

        if len(swing_highs) >= 2 and len(swing_lows) >= 2:
            hh = swing_highs[-1]["price"] > swing_highs[-2]["price"]
            hl = swing_lows[-1]["price"] > swing_lows[-2]["price"]
            lh = swing_highs[-1]["price"] < swing_highs[-2]["price"]
            ll = swing_lows[-1]["price"] < swing_lows[-2]["price"]

            if hh and hl:
                sub_scores.append(25.0)
                supporting.append("Confirmed Higher Highs and Higher Lows swing structure")
            elif lh and ll:
                sub_scores.append(-25.0)
                conflicting.append("Confirmed Lower Highs and Lower Lows swing structure")

        # 5. Candlestick Pattern Recognition
        candle_patterns = MarketStructureEngine.detect_candle_patterns(df)
        if candle_patterns:
            recent_patterns = candle_patterns[-3:]  # Look at the most recent patterns
            for pat in recent_patterns:
                p_type = pat.get("type", "")
                p_name = pat.get("pattern", "")
                if p_type == "BULLISH":
                    sub_scores.append(10.0)
                    supporting.append(f"Bullish candlestick confirmation: {p_name}")
                elif p_type == "BEARISH":
                    sub_scores.append(-10.0)
                    conflicting.append(f"Bearish candlestick warning: {p_name}")

        total_raw = sum(sub_scores)
        score = round(max(-100.0, min(100.0, total_raw)), 1)

        pos_cnt = sum(1 for s in sub_scores if s > 0)
        neg_cnt = sum(1 for s in sub_scores if s < 0)
        agreement = max(pos_cnt, neg_cnt) / max(1, len(sub_scores))
        confidence = round(min(0.95, max(0.40, 0.45 + 0.50 * agreement)), 2)

        # Determine data provenance from candles DataFrame
        if "is_simulated" in df.columns:
            sim_series = df["is_simulated"].dropna()
            if sim_series.empty:
                provenance = "UNKNOWN"
                is_sim = True
            elif sim_series.all():
                provenance = "SIMULATED"
                is_sim = True
            elif not sim_series.any():
                provenance = "REAL"
                is_sim = False
            else:
                provenance = "MIXED"
                is_sim = True
        elif df.attrs.get("is_simulated") is not None:
            is_sim = bool(df.attrs["is_simulated"])
            provenance = "SIMULATED" if is_sim else "REAL"
        elif getattr(df, "is_simulated", None) is not None:
            is_sim = bool(df.is_simulated)
            provenance = "SIMULATED" if is_sim else "REAL"
        else:
            provenance = "UNKNOWN"
            is_sim = True

        metrics["provenance"] = provenance
        metrics["is_simulated"] = is_sim

        return FactorEvaluation(
            factor_name="market_structure",
            display_name="Market Structure",
            score=score,
            confidence=confidence,
            freshness="FRESH",
            is_available=True,
            supporting_observations=supporting,
            conflicting_observations=conflicting,
            metrics=metrics,
            is_simulated=is_sim,
            provenance=provenance,
            correlation_cluster="PRICE_ACTION",
            overlap_notes="Evaluates structural price levels, prior day high/low, and swing breakout geometry; distinct from indicator oscillator formulas.",
        )
