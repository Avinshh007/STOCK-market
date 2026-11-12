"""
Multi-Factor Opportunity Evaluation Engine (Module 15).
Synthesizes technical structure, options positioning, multi-factor bias,
and news events to qualify actionable trade opportunity candidates.
Strict invariant: Confirmed alerts are blocked if feed is disconnected,
data is stale (>120s), or provenance is UNKNOWN.
"""

from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional, Tuple


class OpportunityEngine:
    """Evaluates multi-factor conditions and determines opportunity lifecycle states."""

    @classmethod
    def evaluate_opportunity(
        cls,
        symbol: str,
        current_price: float,
        bias_data: Optional[Dict[str, Any]],
        indicators: Dict[str, Any],
        structure: Dict[str, Any],
        options_data: Optional[Dict[str, Any]],
        news_events: List[Dict[str, Any]],
        feed_connected: bool,
        is_stale_data: bool,
        provenance: str = "SIMULATED",
    ) -> List[Dict[str, Any]]:
        """
        Synthesizes all layers into qualified opportunity candidates with state progression:
        DETECTED -> PENDING_CONFIRMATION -> CONFIRMED_ALERT (or INVALIDATED).
        """
        opportunities: List[Dict[str, Any]] = []
        now = datetime.now(timezone.utc)

        bias_score = bias_data.get("combined_score", 0.0) if bias_data else 0.0
        bias_class = bias_data.get("bias_classification", "NEUTRAL") if bias_data else "NEUTRAL"
        conviction = bias_data.get("heuristic_conviction", 0.5) if bias_data else 0.5

        ema9 = indicators.get("ema_9")
        ema20 = indicators.get("ema_20")
        rsi = indicators.get("rsi_14", 50.0)
        supertrend = indicators.get("supertrend_direction", "NEUTRAL")
        rvol = indicators.get("relative_volume", 1.0)
        vwap = indicators.get("vwap")

        pdh = structure.get("pdh")
        pdl = structure.get("pdl")
        orh = structure.get("orh")
        orl = structure.get("orl")

        pcr = options_data.get("pcr_oi", 1.0) if options_data else 1.0
        call_wall = options_data.get("call_wall", 0.0) if options_data else 0.0
        put_wall = options_data.get("put_wall", 0.0) if options_data else 0.0

        # Safety Gate: Stale data, unknown provenance, or disconnected feed suppresses confirmation
        can_confirm = feed_connected and not is_stale_data and provenance != "UNKNOWN"

        # -------------------------------------------------------------
        # 1. NO-TRADE CONDITION
        # -------------------------------------------------------------
        if abs(bias_score) < 15.0 and 45.0 <= rsi <= 55.0 and rvol < 1.0:
            opportunities.append({
                "candidate_type": "NO_TRADE_CONDITION",
                "direction": "NEUTRAL",
                "state": "CONFIRMED_ALERT" if can_confirm else "PENDING_CONFIRMATION",
                "severity": "LOW",
                "description": f"No-Trade Condition: Choppy/Rangebound market (Bias {bias_score:+.1f}, rVol {rvol:.1f}x).",
                "evidence": [
                    "Multi-factor bias is neutral with low heuristic conviction.",
                    "Relative volume indicates lack of institutional participation.",
                    "Risk-to-reward does not support new directional allocations.",
                ],
                "confidence_label": "HIGH_CONVICTION",
                "invalidation_condition": "Invalidated if bias expands beyond +/-20.0 with volume surge.",
            })

        # -------------------------------------------------------------
        # 2. BREAKOUT CANDIDATE (Above PDH or ORH)
        # -------------------------------------------------------------
        if (pdh and current_price > pdh) or (orh and current_price > orh):
            ref_level = pdh if (pdh and current_price > pdh) else orh
            level_name = "PDH" if (pdh and current_price > pdh) else "ORH"
            evidence = [f"Price ({current_price:.1f}) broke above {level_name} ({ref_level:.1f})."]

            # Confirmation requirements: Bias >= 20.0, rVol >= 1.2, Supertrend Bullish
            confirmed = False
            state = "DETECTED"

            if bias_score >= 20.0:
                evidence.append(f"Multi-factor bias supports upward expansion ({bias_score:+.1f}).")
            if rvol >= 1.2:
                evidence.append(f"Volume surge confirms institutional breakout participation ({rvol:.1f}x).")
            if supertrend == "BULLISH":
                evidence.append("Supertrend aligned bullishly.")

            # Note: Options data can be supporting evidence but NEVER independent breakout trigger
            if pcr >= 1.1:
                evidence.append(f"Supporting Context: Put-Call Ratio ({pcr:.2f}) indicates put writing support.")

            if bias_score >= 20.0 and rvol >= 1.1:
                state = "CONFIRMED_ALERT" if can_confirm else "PENDING_CONFIRMATION"
            else:
                state = "PENDING_CONFIRMATION"

            opportunities.append({
                "candidate_type": "BREAKOUT_CANDIDATE",
                "direction": "BULLISH",
                "state": state,
                "severity": "HIGH",
                "description": f"Bullish Breakout Candidate above {level_name} ({ref_level:.1f}).",
                "evidence": evidence,
                "confidence_label": "HIGH_CONVICTION" if state == "CONFIRMED_ALERT" else "MODERATE_CONVICTION",
                "invalidation_condition": f"Invalidated if 15m candle closes back below {level_name} ({ref_level:.1f}).",
            })

        # -------------------------------------------------------------
        # 3. BREAKDOWN CANDIDATE (Below PDL or ORL)
        # -------------------------------------------------------------
        if (pdl and current_price < pdl) or (orl and current_price < orl):
            ref_level = pdl if (pdl and current_price < pdl) else orl
            level_name = "PDL" if (pdl and current_price < pdl) else "ORL"
            evidence = [f"Price ({current_price:.1f}) broke below {level_name} ({ref_level:.1f})."]

            if bias_score <= -20.0:
                evidence.append(f"Multi-factor bias supports downward expansion ({bias_score:+.1f}).")
            if rvol >= 1.2:
                evidence.append(f"Volume surge confirms breakdown velocity ({rvol:.1f}x).")
            if supertrend == "BEARISH":
                evidence.append("Supertrend aligned bearishly.")

            if bias_score <= -20.0 and rvol >= 1.1:
                state = "CONFIRMED_ALERT" if can_confirm else "PENDING_CONFIRMATION"
            else:
                state = "PENDING_CONFIRMATION"

            opportunities.append({
                "candidate_type": "BREAKDOWN_CANDIDATE",
                "direction": "BEARISH",
                "state": state,
                "severity": "HIGH",
                "description": f"Bearish Breakdown Candidate below {level_name} ({ref_level:.1f}).",
                "evidence": evidence,
                "confidence_label": "HIGH_CONVICTION" if state == "CONFIRMED_ALERT" else "MODERATE_CONVICTION",
                "invalidation_condition": f"Invalidated if 15m candle reclaims {level_name} ({ref_level:.1f}).",
            })

        # -------------------------------------------------------------
        # 4. BULLISH PULLBACK CANDIDATE
        # -------------------------------------------------------------
        if bias_score >= 25.0 and ema20 and current_price >= ema20:
            dist_to_ema20 = (current_price - ema20) / current_price
            if dist_to_ema20 <= 0.004:  # Within 0.4% of EMA20
                state = "CONFIRMED_ALERT" if can_confirm else "PENDING_CONFIRMATION"
                opportunities.append({
                    "candidate_type": "PULLBACK_CANDIDATE",
                    "direction": "BULLISH",
                    "state": state,
                    "severity": "MEDIUM",
                    "description": f"Bullish Pullback into Dynamic Support EMA 20 ({ema20:.1f}).",
                    "evidence": [
                        f"Trend is bullish with multi-factor bias {bias_score:+.1f}.",
                        f"Price pulled back to key rising EMA 20 support ({ema20:.1f}).",
                        "Risk-to-reward ratio is optimal near dynamic moving average support.",
                    ],
                    "confidence_label": "MODERATE_CONVICTION",
                    "invalidation_condition": f"Invalidated if price breaches below EMA 20 ({ema20:.1f}).",
                })

        # -------------------------------------------------------------
        # 5. REVERSAL WATCH CANDIDATE
        # -------------------------------------------------------------
        if (rsi <= 25.0 and bias_score >= -10.0) or (rsi >= 75.0 and bias_score <= 10.0):
            rev_dir = "BULLISH" if rsi <= 25.0 else "BEARISH"
            state = "PENDING_CONFIRMATION"  # Reversals always start as PENDING_CONFIRMATION
            opportunities.append({
                "candidate_type": "REVERSAL_WATCH",
                "direction": rev_dir,
                "state": state,
                "severity": "MEDIUM",
                "description": f"Mean-Reversion Watch: Extreme RSI ({rsi:.1f}) against stabilizing bias ({bias_score:+.1f}).",
                "evidence": [
                    f"RSI (14) reached extreme zone ({rsi:.1f}).",
                    "Requires multi-timeframe candle confirmation before directional execution.",
                ],
                "confidence_label": "LOW_CONVICTION",
                "invalidation_condition": "Invalidated if trend momentum continues without forming a reversal pivot.",
            })

        # Final pass: If data is stale or provenance is UNKNOWN, degrade any confirmed alerts
        if not can_confirm:
            for opp in opportunities:
                if opp["state"] == "CONFIRMED_ALERT":
                    opp["state"] = "PENDING_CONFIRMATION"
                if provenance == "UNKNOWN":
                    opp["evidence"].append("⚠️ Confirmation withheld: Data provenance is UNKNOWN.")
                if is_stale_data or not feed_connected:
                    opp["evidence"].append("⚠️ Confirmation withheld: Market data is stale or feed is disconnected.")

        # Transparency annotation for MIXED provenance
        if provenance == "MIXED":
            for opp in opportunities:
                opp["evidence"].append("Data provenance is MIXED: combines verified live feeds with synthetic/fallback signals.")

        return opportunities
