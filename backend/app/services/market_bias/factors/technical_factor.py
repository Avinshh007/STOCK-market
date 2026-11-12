"""
Module 5: Technical Analysis Factor Evaluator.
Synthesizes moving averages (EMA 9/20/50/200, SMA), momentum (RSI, MACD, ROC),
volatility (ATR, Bollinger Bands), and volume/trend (VWAP, Supertrend, RVOL).
"""

from typing import List, Dict, Any, Optional
import pandas as pd
import numpy as np

from backend.app.services.indicators_service import TechnicalIndicatorEngine
from backend.app.services.market_bias.scoring_framework import FactorEvaluation


class TechnicalFactorEvaluator:
    """Evaluates multi-indicator technical confluence into a -100 to +100 directional score."""

    @classmethod
    def evaluate(cls, candles_df: pd.DataFrame) -> FactorEvaluation:
        if candles_df is None or candles_df.empty or len(candles_df) < 15:
            return FactorEvaluation(
                factor_name="technical",
                display_name="Technical Analysis",
                score=0.0,
                confidence=0.0,
                freshness="MISSING",
                is_available=False,
                missing_reason="Insufficient candle history (<15 bars) to calculate technical indicators.",
            )

        enriched = TechnicalIndicatorEngine.compute_all_indicators(candles_df)
        last = enriched.iloc[-1]
        prev = enriched.iloc[-2] if len(enriched) >= 2 else last

        close = float(last["close"])
        sub_scores: List[float] = []
        supporting: List[str] = []
        conflicting: List[str] = []
        metrics: Dict[str, Any] = {"close": close}

        # 1. Moving Averages Alignment
        ema_9 = last.get("ema_9")
        ema_20 = last.get("ema_20")
        ema_50 = last.get("ema_50")
        ema_200 = last.get("ema_200")

        ma_points = 0.0
        if pd.notna(ema_20):
            metrics["ema_20"] = round(float(ema_20), 2)
            if close > ema_20:
                ma_points += 15.0
                supporting.append(f"Price ({close:,.1f}) trading above 20 EMA ({ema_20:,.1f})")
            else:
                ma_points -= 15.0
                conflicting.append(f"Price ({close:,.1f}) trading below 20 EMA ({ema_20:,.1f})")

        if pd.notna(ema_50):
            metrics["ema_50"] = round(float(ema_50), 2)
            if close > ema_50:
                ma_points += 15.0
                supporting.append(f"Price above medium-term 50 EMA ({ema_50:,.1f})")
            else:
                ma_points -= 15.0
                conflicting.append(f"Price below medium-term 50 EMA ({ema_50:,.1f})")

        if pd.notna(ema_200):
            metrics["ema_200"] = round(float(ema_200), 2)
            if close > ema_200:
                ma_points += 20.0
                supporting.append(f"Price positioned above structural 200 EMA ({ema_200:,.1f})")
            else:
                ma_points -= 20.0
                conflicting.append(f"Price positioned below structural 200 EMA ({ema_200:,.1f})")

        if pd.notna(ema_9) and pd.notna(ema_20):
            metrics["ema_9"] = round(float(ema_9), 2)
            if ema_9 > ema_20:
                ma_points += 10.0
                supporting.append("Fast 9 EMA stacked bullishly above 20 EMA")
            else:
                ma_points -= 10.0
                conflicting.append("Fast 9 EMA stacked bearishly below 20 EMA")

        sub_scores.append(max(-40.0, min(40.0, ma_points)))

        # 2. Supertrend Direction
        st_dir = last.get("supertrend_direction")
        st_val = last.get("supertrend")
        if pd.notna(st_dir):
            metrics["supertrend_direction"] = int(st_dir)
            metrics["supertrend"] = round(float(st_val), 2) if pd.notna(st_val) else None
            if st_dir == 1:
                sub_scores.append(25.0)
                supporting.append(f"Supertrend indicator is BULLISH (Support at {st_val:,.1f})")
            else:
                sub_scores.append(-25.0)
                conflicting.append(f"Supertrend indicator is BEARISH (Resistance at {st_val:,.1f})")

        # 3. Momentum: RSI 14 & MACD
        rsi = last.get("rsi_14")
        if pd.notna(rsi):
            metrics["rsi_14"] = round(float(rsi), 2)
            if 55.0 <= rsi <= 68.0:
                sub_scores.append(15.0)
                supporting.append(f"RSI 14 in constructive bullish expansion zone ({rsi:.1f})")
            elif rsi > 70.0:
                sub_scores.append(5.0)
                conflicting.append(f"RSI 14 is OVERBOUGHT ({rsi:.1f}); cautionary mean-reversion risk")
            elif 32.0 <= rsi <= 45.0:
                sub_scores.append(-15.0)
                conflicting.append(f"RSI 14 in persistent bearish distribution zone ({rsi:.1f})")
            elif rsi < 30.0:
                sub_scores.append(-5.0)
                supporting.append(f"RSI 14 is OVERSOLD ({rsi:.1f}); potential exhaustion bounce")
            else:
                sub_scores.append(0.0)

        macd = last.get("macd")
        macd_sig = last.get("macd_signal")
        macd_hist = last.get("macd_hist")
        if pd.notna(macd) and pd.notna(macd_sig):
            metrics["macd"] = round(float(macd), 2)
            metrics["macd_hist"] = round(float(macd_hist), 2) if pd.notna(macd_hist) else None
            if macd > macd_sig and (pd.isna(macd_hist) or macd_hist >= 0):
                sub_scores.append(15.0)
                supporting.append(f"MACD line ({macd:.2f}) above signal ({macd_sig:.2f}) with positive momentum")
            elif macd < macd_sig and (pd.isna(macd_hist) or macd_hist <= 0):
                sub_scores.append(-15.0)
                conflicting.append(f"MACD line ({macd:.2f}) below signal ({macd_sig:.2f}) with negative momentum")

        # 4. VWAP Anchoring & Relative Volume
        vwap = last.get("vwap")
        if pd.notna(vwap):
            metrics["vwap"] = round(float(vwap), 2)
            if close > vwap:
                sub_scores.append(15.0)
                supporting.append(f"Price holding above intraday VWAP ({vwap:,.1f})")
            else:
                sub_scores.append(-15.0)
                conflicting.append(f"Price suppressed below intraday VWAP ({vwap:,.1f})")

        rvol = last.get("rvol")
        if pd.notna(rvol):
            metrics["rvol"] = round(float(rvol), 2)
            if rvol >= 1.25:
                supporting.append(f"Above-average volume confirmation (RVOL: {rvol:.2f}x)")

        # Aggregate raw score
        total_raw = sum(sub_scores)
        score = round(max(-100.0, min(100.0, total_raw)), 1)

        # Confidence based on indicator consensus
        pos_cnt = sum(1 for s in sub_scores if s > 0)
        neg_cnt = sum(1 for s in sub_scores if s < 0)
        tot_cnt = max(1, len(sub_scores))
        agreement = max(pos_cnt, neg_cnt) / tot_cnt
        confidence = round(min(0.95, max(0.40, 0.45 + 0.50 * agreement)), 2)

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
            factor_name="technical",
            display_name="Technical Analysis",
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
            overlap_notes="Evaluates momentum oscillators (RSI, MACD) and smoothed averages (EMA 9/20/50/200); shares underlying OHLCV with Market Structure.",
        )
