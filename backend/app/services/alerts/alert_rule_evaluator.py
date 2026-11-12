"""
Alert Rule Evaluator (Module 15).
Evaluates market data, indicators, market structure, options analytics,
and news events across all defined alert rule categories.
Strict invariant: Options data can only provide supporting context;
it must NEVER independently trigger a confirmed breakout alert.
"""

from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Tuple
import pandas as pd

from backend.app.schemas.alerts import AlertRuleResponse


class AlertRuleEvaluator:
    """Evaluates rules against enriched market intelligence slices."""

    @classmethod
    def evaluate_all_categories(
        cls,
        symbol: str,
        current_price: float,
        candles_df: pd.DataFrame,
        indicators: Dict[str, Any],
        structure: Dict[str, Any],
        bias_data: Optional[Dict[str, Any]],
        options_data: Optional[Dict[str, Any]],
        news_events: List[Dict[str, Any]],
        rules: List[AlertRuleResponse],
        provenance: str = "SIMULATED",
    ) -> List[Dict[str, Any]]:
        """
        Evaluates all active rules against current market snapshot.
        Returns a list of raw detected alert candidate dictionaries.
        """
        candidates: List[Dict[str, Any]] = []
        market_time = candles_df.iloc[-1]["timestamp"] if not candles_df.empty else datetime.now(timezone.utc)
        if hasattr(market_time, "to_pydatetime"):
            market_time = market_time.to_pydatetime()
        if market_time.tzinfo is None:
            market_time = market_time.replace(tzinfo=timezone.utc)

        for rule in rules:
            if not rule.is_enabled:
                continue
            if rule.symbol and rule.symbol != symbol:
                continue

            triggered = False
            trigger_desc = ""
            direction = None
            evidence = []
            indicator_vals = {}
            invalidation = None
            severity = rule.severity

            # -------------------------------------------------------------
            # A. MARKET BIAS ALERTS
            # -------------------------------------------------------------
            if rule.category == "MARKET_BIAS" and bias_data:
                score = bias_data.get("combined_score", 0.0)
                classification = bias_data.get("bias_classification", "NEUTRAL")
                conviction = bias_data.get("heuristic_conviction", 0.5)

                if rule.trigger_type == "STRONG_BULLISH_BIAS" and score >= 50.0:
                    triggered = True
                    direction = "BULLISH"
                    trigger_desc = f"Strong Bullish Multi-Factor Bias ({score:+.1f}) reached."
                    evidence.append(f"Bias score +{score:.1f} surpasses strong bullish threshold (+50.0).")
                    invalidation = f"Invalidated if combined bias score falls below +30.0."
                elif rule.trigger_type == "BULLISH_BIAS" and 25.0 <= score < 50.0:
                    triggered = True
                    direction = "BULLISH"
                    trigger_desc = f"Bullish Multi-Factor Bias ({score:+.1f}) confirmed."
                    evidence.append(f"Bias score +{score:.1f} indicates bullish directional alignment.")
                    invalidation = f"Invalidated if bias score falls below +15.0."
                elif rule.trigger_type == "STRONG_BEARISH_BIAS" and score <= -50.0:
                    triggered = True
                    direction = "BEARISH"
                    trigger_desc = f"Strong Bearish Multi-Factor Bias ({score:+.1f}) reached."
                    evidence.append(f"Bias score {score:.1f} breaches strong bearish threshold (-50.0).")
                    invalidation = f"Invalidated if combined bias score rises above -30.0."
                elif rule.trigger_type == "BEARISH_BIAS" and -50.0 < score <= -25.0:
                    triggered = True
                    direction = "BEARISH"
                    trigger_desc = f"Bearish Multi-Factor Bias ({score:+.1f}) confirmed."
                    evidence.append(f"Bias score {score:.1f} indicates bearish directional alignment.")
                    invalidation = f"Invalidated if bias score rises above -15.0."
                elif rule.trigger_type == "NEUTRAL_TO_DIRECTIONAL_TRANSITION":
                    prev_score = bias_data.get("previous_score", 0.0)
                    if abs(prev_score) <= 15.0 and abs(score) >= 20.0:
                        triggered = True
                        direction = "BULLISH" if score > 0 else "BEARISH"
                        trigger_desc = f"Market transitioning from Neutral ({prev_score:+.1f}) to Directional ({score:+.1f})."
                        evidence.append("Regime transition detected from neutral compression to directional expansion.")
                        invalidation = f"Invalidated if score contracts back within [-15, +15]."
                elif rule.trigger_type == "SIGNIFICANT_BIAS_CHANGE":
                    prev_score = bias_data.get("previous_score", 0.0)
                    delta = abs(score - prev_score)
                    threshold = rule.threshold_parameters.get("delta_threshold", 25.0)
                    if delta >= threshold:
                        triggered = True
                        direction = "BULLISH" if score > prev_score else "BEARISH"
                        trigger_desc = f"Significant multi-factor bias shift: {prev_score:+.1f} -> {score:+.1f} (delta={delta:.1f})."
                        evidence.append(f"Multi-factor conviction shifted by {delta:.1f} points.")

                indicator_vals = {"combined_score": score, "classification": classification, "conviction": conviction}

            # -------------------------------------------------------------
            # B. TECHNICAL ALERTS
            # -------------------------------------------------------------
            elif rule.category == "TECHNICAL" and indicators:
                ema9 = indicators.get("ema_9")
                ema20 = indicators.get("ema_20")
                ema50 = indicators.get("ema_50")
                rsi = indicators.get("rsi_14")
                supertrend = indicators.get("supertrend_direction")
                vwap = indicators.get("vwap")
                rvol = indicators.get("relative_volume", 1.0)
                atr = indicators.get("atr_14", 0.0)

                if rule.trigger_type == "EMA_9_20_CROSSOVER" and ema9 and ema20:
                    if ema9 > ema20 and current_price > ema9:
                        triggered = True
                        direction = "BULLISH"
                        trigger_desc = f"Bullish EMA 9 ({ema9:.1f}) crossed above EMA 20 ({ema20:.1f})."
                        evidence.append("Short-term momentum turned positive with EMA 9 > EMA 20.")
                        invalidation = f"Invalidated if price closes below EMA 20 ({ema20:.1f})."
                    elif ema9 < ema20 and current_price < ema9:
                        triggered = True
                        direction = "BEARISH"
                        trigger_desc = f"Bearish EMA 9 ({ema9:.1f}) crossed below EMA 20 ({ema20:.1f})."
                        evidence.append("Short-term momentum turned negative with EMA 9 < EMA 20.")
                        invalidation = f"Invalidated if price closes above EMA 20 ({ema20:.1f})."

                elif rule.trigger_type == "EMA_20_50_CROSSOVER" and ema20 and ema50:
                    if ema20 > ema50:
                        triggered = True
                        direction = "BULLISH"
                        trigger_desc = f"Medium-term Bullish Trend: EMA 20 ({ema20:.1f}) above EMA 50 ({ema50:.1f})."
                        evidence.append("Medium-term moving average alignment is bullish.")
                        invalidation = f"Invalidated if EMA 20 falls below EMA 50."
                    elif ema20 < ema50:
                        triggered = True
                        direction = "BEARISH"
                        trigger_desc = f"Medium-term Bearish Trend: EMA 20 ({ema20:.1f}) below EMA 50 ({ema50:.1f})."
                        evidence.append("Medium-term moving average alignment is bearish.")
                        invalidation = f"Invalidated if EMA 20 rises above EMA 50."

                elif rule.trigger_type == "RSI_THRESHOLD" and rsi is not None:
                    overbought = rule.threshold_parameters.get("overbought", 70.0)
                    oversold = rule.threshold_parameters.get("oversold", 30.0)
                    if rsi >= overbought:
                        triggered = True
                        direction = "BEARISH"
                        trigger_desc = f"RSI (14) entered Overbought territory: {rsi:.1f} (>= {overbought})."
                        evidence.append(f"Momentum oscillator stretched overbought at {rsi:.1f}.")
                        invalidation = f"Invalidated when RSI falls below 65.0."
                    elif rsi <= oversold:
                        triggered = True
                        direction = "BULLISH"
                        trigger_desc = f"RSI (14) entered Oversold territory: {rsi:.1f} (<= {oversold})."
                        evidence.append(f"Momentum oscillator stretched oversold at {rsi:.1f}.")
                        invalidation = f"Invalidated when RSI rises above 35.0."

                elif rule.trigger_type == "VWAP_RECLAIM_OR_BREAKDOWN" and vwap:
                    if current_price > vwap and current_price - vwap <= (current_price * 0.003):
                        triggered = True
                        direction = "BULLISH"
                        trigger_desc = f"Price ({current_price:.1f}) reclaimed Intraday VWAP ({vwap:.1f})."
                        evidence.append("Intraday buyers defending and reclaiming volume-weighted average price.")
                        invalidation = f"Invalidated if price closes back below VWAP ({vwap:.1f})."
                    elif current_price < vwap and vwap - current_price <= (current_price * 0.003):
                        triggered = True
                        direction = "BEARISH"
                        trigger_desc = f"Price ({current_price:.1f}) lost Intraday VWAP ({vwap:.1f})."
                        evidence.append("Intraday sellers pressing below volume-weighted average price.")
                        invalidation = f"Invalidated if price reclaims VWAP ({vwap:.1f})."

                elif rule.trigger_type == "SUPERTREND_DIRECTION_CHANGE" and supertrend:
                    if supertrend == "BULLISH":
                        triggered = True
                        direction = "BULLISH"
                        trigger_desc = f"Supertrend indicator flipped to BULLISH."
                        evidence.append("Volatility-adjusted trailing band flipped to support.")
                    elif supertrend == "BEARISH":
                        triggered = True
                        direction = "BEARISH"
                        trigger_desc = f"Supertrend indicator flipped to BEARISH."
                        evidence.append("Volatility-adjusted trailing band flipped to overhead resistance.")

                elif rule.trigger_type == "RELATIVE_VOLUME_EXPANSION":
                    vol_thresh = rule.threshold_parameters.get("rvol_threshold", 2.0)
                    if rvol >= vol_thresh:
                        triggered = True
                        direction = "BULLISH" if indicators.get("close", current_price) >= indicators.get("open", current_price) else "BEARISH"
                        trigger_desc = f"Unusual Volume Expansion: Relative Volume = {rvol:.1f}x average."
                        evidence.append(f"Institutional participation indicated by {rvol:.1f}x volume surge.")

                indicator_vals = {
                    "ema_9": ema9, "ema_20": ema20, "ema_50": ema50,
                    "rsi_14": rsi, "vwap": vwap, "relative_volume": rvol, "supertrend": supertrend,
                }

            # -------------------------------------------------------------
            # C. MARKET STRUCTURE ALERTS
            # -------------------------------------------------------------
            elif rule.category == "MARKET_STRUCTURE" and structure:
                pdh = structure.get("pdh")
                pdl = structure.get("pdl")
                orh = structure.get("orh")
                orl = structure.get("orl")

                if rule.trigger_type == "PDH_BREAKOUT" and pdh:
                    if current_price > pdh:
                        triggered = True
                        direction = "BULLISH"
                        trigger_desc = f"Previous Day High ({pdh:.1f}) Breakout. Current price: {current_price:.1f}."
                        evidence.append(f"Price exceeded prior session maximum ({pdh:.1f}).")
                        invalidation = f"Invalidated if price closes back below PDH ({pdh:.1f})."
                elif rule.trigger_type == "PDL_BREAKDOWN" and pdl:
                    if current_price < pdl:
                        triggered = True
                        direction = "BEARISH"
                        trigger_desc = f"Previous Day Low ({pdl:.1f}) Breakdown. Current price: {current_price:.1f}."
                        evidence.append(f"Price broke below prior session minimum ({pdl:.1f}).")
                        invalidation = f"Invalidated if price reclaims PDL ({pdl:.1f})."
                elif rule.trigger_type == "OPENING_RANGE_BREAKOUT" and orh and orl:
                    if current_price > orh:
                        triggered = True
                        direction = "BULLISH"
                        trigger_desc = f"Opening Range Breakout above ORH ({orh:.1f})."
                        evidence.append(f"30-minute initial balance high broken upward.")
                        invalidation = f"Invalidated if price drops back below ORH ({orh:.1f})."
                    elif current_price < orl:
                        triggered = True
                        direction = "BEARISH"
                        trigger_desc = f"Opening Range Breakdown below ORL ({orl:.1f})."
                        evidence.append(f"30-minute initial balance low broken downward.")
                        invalidation = f"Invalidated if price rises back above ORL ({orl:.1f})."

                indicator_vals = {"pdh": pdh, "pdl": pdl, "orh": orh, "orl": orl}

            # -------------------------------------------------------------
            # D. OPTIONS ALERTS (Supporting Only - Never Confirmed Breakout)
            # -------------------------------------------------------------
            elif rule.category == "OPTIONS" and options_data:
                pcr_oi = options_data.get("pcr_oi", 1.0)
                call_wall = options_data.get("call_wall", 0.0)
                put_wall = options_data.get("put_wall", 0.0)
                atm_iv = options_data.get("atm_iv", 13.0)

                if rule.trigger_type == "PCR_THRESHOLD":
                    bull_thresh = rule.threshold_parameters.get("pcr_bullish", 1.30)
                    bear_thresh = rule.threshold_parameters.get("pcr_bearish", 0.70)
                    if pcr_oi >= bull_thresh:
                        triggered = True
                        direction = "BULLISH"
                        trigger_desc = f"Put-Call Ratio (OI) Bullish Skew: {pcr_oi:.2f} (>= {bull_thresh})."
                        evidence.append("Heavy put writing indicating strong underlying option floor.")
                    elif pcr_oi <= bear_thresh:
                        triggered = True
                        direction = "BEARISH"
                        trigger_desc = f"Put-Call Ratio (OI) Bearish Skew: {pcr_oi:.2f} (<= {bear_thresh})."
                        evidence.append("Heavy call writing indicating strong overhead option ceiling.")

                elif rule.trigger_type == "OPTIONS_DIVERGENCE":
                    # Underlying price rising near call wall while call OI increases
                    if call_wall > 0 and abs(current_price - call_wall) / call_wall <= 0.005:
                        triggered = True
                        direction = "BEARISH"
                        trigger_desc = f"Options Divergence: Price approaching Call Wall strike ({call_wall:.0f}) with heavy writing."
                        evidence.append("Call resistance concentration likely to cap upward momentum.")

                elif rule.trigger_type == "IV_EXPANSION":
                    iv_thresh = rule.threshold_parameters.get("iv_threshold", 20.0)
                    if atm_iv >= iv_thresh:
                        triggered = True
                        direction = "NEUTRAL"
                        trigger_desc = f"Implied Volatility Surge: ATM IV = {atm_iv:.1f}%."
                        evidence.append("Elevated option premium pricing; event risk elevated.")

                indicator_vals = {"pcr_oi": pcr_oi, "call_wall": call_wall, "put_wall": put_wall, "atm_iv": atm_iv}

            # -------------------------------------------------------------
            # E. NEWS AND EVENT ALERTS
            # -------------------------------------------------------------
            elif rule.category == "NEWS_EVENT" and news_events:
                for event in news_events:
                    ev_severity = event.get("severity", "MEDIUM")
                    ev_title = event.get("title", "")
                    ev_cat = event.get("event_type", "GENERAL")

                    if rule.trigger_type == "HIGH_IMPACT_NEWS" and ev_severity in ["HIGH", "CRITICAL"]:
                        triggered = True
                        direction = event.get("direction", "NEUTRAL")
                        trigger_desc = f"High-Impact Market Event: {ev_title[:80]}..."
                        evidence.append(f"Event category: {ev_cat} | Severity: {ev_severity}")
                        severity = "CRITICAL" if ev_severity == "CRITICAL" else "HIGH"
                        break

                indicator_vals = {"events_detected": len(news_events)}

            if triggered:
                candidates.append({
                    "rule_id": rule.id,
                    "rule_name": rule.rule_name,
                    "symbol": symbol,
                    "category": rule.category,
                    "trigger_type": rule.trigger_type,
                    "direction": direction,
                    "severity": severity,
                    "trigger_description": trigger_desc,
                    "reference_price": round(current_price, 2),
                    "market_timestamp": market_time,
                    "detection_timestamp": datetime.now(timezone.utc),
                    "indicator_values": indicator_vals,
                    "supporting_evidence": evidence,
                    "invalidation_condition": invalidation,
                    "cooldown_minutes": rule.cooldown_minutes,
                    "data_provenance": provenance,
                })

        return candidates
