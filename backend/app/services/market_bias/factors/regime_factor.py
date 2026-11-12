"""
Module 8: Market Regime Factor Evaluator.
Identifies trending vs ranging/mean-reverting vs volatile regimes,
Bollinger Bandwidth squeezes, and breakout/breakdown conditions.
"""

from typing import List, Dict, Any, Optional
import pandas as pd
import numpy as np

from backend.app.services.indicators_service import TechnicalIndicatorEngine
from backend.app.services.market_bias.scoring_framework import FactorEvaluation


class RegimeFactorEvaluator:
    """Evaluates macro market regime and volatility environment."""

    @classmethod
    def evaluate(cls, candles_df: pd.DataFrame) -> FactorEvaluation:
        if candles_df is None or candles_df.empty or len(candles_df) < 20:
            return FactorEvaluation(
                factor_name="regime",
                display_name="Market Regime",
                score=0.0,
                confidence=0.0,
                freshness="MISSING",
                is_available=False,
                missing_reason="Insufficient candle history to classify market regime.",
            )

        enriched = TechnicalIndicatorEngine.compute_all_indicators(candles_df)
        last = enriched.iloc[-1]
        close = float(last["close"])

        sub_scores: List[float] = []
        supporting: List[str] = []
        conflicting: List[str] = []
        metrics: Dict[str, Any] = {}

        # 1. Bollinger Bandwidth Expansion / Squeeze
        bw = last.get("bb_bandwidth")
        pct_b = last.get("bb_percent_b")
        bb_upper = last.get("bb_upper")
        bb_lower = last.get("bb_lower")
        bb_middle = last.get("bb_middle")

        if pd.notna(bw):
            metrics["bandwidth"] = round(float(bw), 4)
            metrics["percent_b"] = round(float(pct_b), 4) if pd.notna(pct_b) else None

            # Calculate 20-period average bandwidth to identify squeezes
            avg_bw = enriched["bb_bandwidth"].tail(20).mean()
            metrics["avg_bandwidth"] = round(float(avg_bw), 4) if pd.notna(avg_bw) else None

            if pd.notna(avg_bw) and bw < (avg_bw * 0.70):
                regime_type = "VOLATILITY_SQUEEZE"
                metrics["regime"] = regime_type
                sub_scores.append(0.0)
                supporting.append(f"Market in Volatility Squeeze (Bandwidth {bw:.3f} vs avg {avg_bw:.3f}) — Impending breakout setup")
            elif pd.notna(pct_b) and pct_b >= 0.85:
                regime_type = "BULLISH_EXPANSION"
                metrics["regime"] = regime_type
                sub_scores.append(50.0)
                supporting.append("Bullish Expansion regime: Price riding upper Bollinger Band with expanding volatility")
            elif pd.notna(pct_b) and pct_b <= 0.15:
                regime_type = "BEARISH_EXPANSION"
                metrics["regime"] = regime_type
                sub_scores.append(-50.0)
                conflicting.append("Bearish Expansion regime: Price suppressed against lower Bollinger Band")
            elif pd.notna(bb_middle):
                if close > bb_middle:
                    regime_type = "MILD_UPTREND"
                    metrics["regime"] = regime_type
                    sub_scores.append(20.0)
                    supporting.append("Price holding in upper quadrant of Bollinger range")
                else:
                    regime_type = "MILD_DOWNTREND"
                    metrics["regime"] = regime_type
                    sub_scores.append(-20.0)
                    conflicting.append("Price trading in lower quadrant of Bollinger range")
            else:
                metrics["regime"] = "RANGING_NEUTRAL"
                sub_scores.append(0.0)

        # 2. Historical Volatility & ATR Climate
        hv = last.get("hv_20")
        atr = last.get("atr_14")
        if pd.notna(hv):
            metrics["hv_20"] = round(float(hv), 2)
            if hv > 25.0:
                metrics["volatility_climate"] = "HIGH_VOLATILITY"
                conflicting.append(f"Elevated historical volatility ({hv:.1f}%) warrants wider stop buffers")
            else:
                metrics["volatility_climate"] = "NORMAL_VOLATILITY"
                supporting.append(f"Orderly volatility climate ({hv:.1f}% annualized HV)")

        total_raw = sum(sub_scores)
        score = round(max(-100.0, min(100.0, total_raw)), 1)
        confidence = 0.70 if metrics.get("regime") else 0.50

        # Determine data provenance from candles DataFrame
        if "is_simulated" in candles_df.columns:
            sim_series = candles_df["is_simulated"].dropna()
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
        elif candles_df.attrs.get("is_simulated") is not None:
            is_sim = bool(candles_df.attrs["is_simulated"])
            provenance = "SIMULATED" if is_sim else "REAL"
        elif getattr(candles_df, "is_simulated", None) is not None:
            is_sim = bool(candles_df.is_simulated)
            provenance = "SIMULATED" if is_sim else "REAL"
        else:
            provenance = "UNKNOWN"
            is_sim = True

        metrics["provenance"] = provenance
        metrics["is_simulated"] = is_sim

        return FactorEvaluation(
            factor_name="regime",
            display_name="Market Regime",
            score=score,
            confidence=confidence,
            freshness="FRESH",
            is_available=True,
            supporting_observations=supporting,
            conflicting_observations=conflicting,
            metrics=metrics,
            is_simulated=is_sim,
            provenance=provenance,
            correlation_cluster="VOLATILITY_REGIME",
            overlap_notes="Evaluates Bollinger Bandwidth expansion and annualized historical volatility; independent of directional trend bias.",
        )
