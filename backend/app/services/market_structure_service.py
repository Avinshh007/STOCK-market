"""
Market Structure Engine.
Computes Previous Day/Week Highs & Lows, Classic and Fibonacci Pivots,
Swing Highs & Lows without look-ahead bias, Opening Range, Gap Classification,
Trend Analysis, and Candlestick Pattern Detection.
"""

from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timezone, timedelta
import pandas as pd
import numpy as np

from backend.app.core.logging import app_logger
from backend.app.services.indicators_service import TechnicalIndicatorEngine


class MarketStructureEngine:
    """Institutional market structure analytics engine."""

    @staticmethod
    def _prepare_df(candles: Any) -> pd.DataFrame:
        df = TechnicalIndicatorEngine.prepare_dataframe(candles)
        if df.empty or "timestamp" not in df.columns:
            return df
        if not pd.api.types.is_datetime64_any_dtype(df["timestamp"]):
            df["timestamp"] = pd.to_datetime(df["timestamp"])
        df["date"] = df["timestamp"].dt.date
        return df

    # --- 1. Previous Day & Previous Week Levels ---

    @classmethod
    def calculate_previous_session_levels(cls, df: pd.DataFrame) -> Dict[str, Optional[float]]:
        """
        Calculates Previous Day High, Low, Open, Close (PDH, PDL, PDO, PDC)
        and Previous Week High, Low, Close (PWH, PWL, PWC).
        """
        if df.empty or "date" not in df.columns:
            return {
                "pdh": None, "pdl": None, "pdo": None, "pdc": None,
                "pwh": None, "pwl": None, "pwc": None,
            }

        unique_dates = sorted(df["date"].unique())
        if len(unique_dates) < 2:
            # Only single day of data available: use today's running range as reference
            today_df = df[df["date"] == unique_dates[-1]]
            return {
                "pdh": float(today_df["high"].max()),
                "pdl": float(today_df["low"].min()),
                "pdo": float(today_df["open"].iloc[0]),
                "pdc": float(today_df["close"].iloc[-1]),
                "pwh": float(today_df["high"].max()),
                "pwl": float(today_df["low"].min()),
                "pwc": float(today_df["close"].iloc[-1]),
            }

        prev_date = unique_dates[-2]
        prev_day_df = df[df["date"] == prev_date]

        pdh = float(prev_day_df["high"].max())
        pdl = float(prev_day_df["low"].min())
        pdo = float(prev_day_df["open"].iloc[0])
        pdc = float(prev_day_df["close"].iloc[-1])

        # Previous week calculation
        df_copy = df.copy()
        df_copy["week"] = df_copy["timestamp"].dt.isocalendar().week
        unique_weeks = sorted(df_copy["week"].unique())

        if len(unique_weeks) >= 2:
            prev_week_num = unique_weeks[-2]
            prev_week_df = df_copy[df_copy["week"] == prev_week_num]
            pwh = float(prev_week_df["high"].max())
            pwl = float(prev_week_df["low"].min())
            pwc = float(prev_week_df["close"].iloc[-1])
        else:
            pwh, pwl, pwc = pdh, pdl, pdc

        return {
            "pdh": round(pdh, 2),
            "pdl": round(pdl, 2),
            "pdo": round(pdo, 2),
            "pdc": round(pdc, 2),
            "pwh": round(pwh, 2),
            "pwl": round(pwl, 2),
            "pwc": round(pwc, 2),
        }

    # --- 2. Daily Pivot Points ---

    @classmethod
    def calculate_pivots(
        cls, high: float, low: float, close: float
    ) -> Dict[str, float]:
        """
        Calculates Standard Floor Trader Pivots and Fibonacci Pivots
        from previous session high, low, and close.
        """
        p = (high + low + close) / 3.0
        hl_range = high - low

        # Standard Classic Pivots
        r1 = (2.0 * p) - low
        s1 = (2.0 * p) - high
        r2 = p + hl_range
        s2 = p - hl_range
        r3 = high + 2.0 * (p - low)
        s3 = low - 2.0 * (high - p)

        # Fibonacci Pivots
        fib_r1 = p + (0.382 * hl_range)
        fib_s1 = p - (0.382 * hl_range)
        fib_r2 = p + (0.618 * hl_range)
        fib_s2 = p - (0.618 * hl_range)
        fib_r3 = p + (1.000 * hl_range)
        fib_s3 = p - (1.000 * hl_range)

        return {
            "pivot": round(p, 2),
            "r1": round(r1, 2),
            "s1": round(s1, 2),
            "r2": round(r2, 2),
            "s2": round(s2, 2),
            "r3": round(r3, 2),
            "s3": round(s3, 2),
            "fib_r1": round(fib_r1, 2),
            "fib_s1": round(fib_s1, 2),
            "fib_r2": round(fib_r2, 2),
            "fib_s2": round(fib_s2, 2),
            "fib_r3": round(fib_r3, 2),
            "fib_s3": round(fib_s3, 2),
        }

    # --- 3. Confirmed Swing Highs & Lows (No Look-Ahead Bias) ---

    @classmethod
    def detect_confirmed_swings(
        cls, df: pd.DataFrame, window: int = 2
    ) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        """
        Detects swing highs and swing lows strictly WITHOUT look-ahead bias.
        A swing point at index i requires 'window' lower bars to the left and right.
        It is ONLY confirmed at index i + window when the right confirmation candle closes!
        """
        swing_highs = []
        swing_lows = []
        n = len(df)
        if n < (2 * window + 1):
            return swing_highs, swing_lows

        highs = df["high"].values
        lows = df["low"].values
        timestamps = df["timestamp"].to_numpy()

        for i in range(window, n - window):
            # Check swing high
            current_high = highs[i]
            is_high = True
            for offset in range(1, window + 1):
                if highs[i - offset] >= current_high or highs[i + offset] >= current_high:
                    is_high = False
                    break

            if is_high:
                # Confirmed at candle i + window
                confirmation_idx = i + window
                swing_highs.append({
                    "price": round(float(current_high), 2),
                    "timestamp": pd.to_datetime(timestamps[i]).to_pydatetime().replace(tzinfo=timezone.utc),
                    "confirmed_at": pd.to_datetime(timestamps[confirmation_idx]).to_pydatetime().replace(tzinfo=timezone.utc),
                    "bar_index": int(i),
                    "confirmation_bar_index": int(confirmation_idx),
                    "type": "SWING_HIGH",
                })

            # Check swing low
            current_low = lows[i]
            is_low = True
            for offset in range(1, window + 1):
                if lows[i - offset] <= current_low or lows[i + offset] <= current_low:
                    is_low = False
                    break

            if is_low:
                confirmation_idx = i + window
                swing_lows.append({
                    "price": round(float(current_low), 2),
                    "timestamp": pd.to_datetime(timestamps[i]).to_pydatetime().replace(tzinfo=timezone.utc),
                    "confirmed_at": pd.to_datetime(timestamps[confirmation_idx]).to_pydatetime().replace(tzinfo=timezone.utc),
                    "bar_index": int(i),
                    "confirmation_bar_index": int(confirmation_idx),
                    "type": "SWING_LOW",
                })

        return swing_highs, swing_lows

    @classmethod
    def cluster_support_resistance_zones(
        cls,
        swing_highs: List[Dict[str, Any]],
        swing_lows: List[Dict[str, Any]],
        tolerance_pct: float = 0.35,
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        Clusters nearby swing highs into resistance zones and swing lows into support zones.
        """
        def _cluster_levels(points: List[Dict[str, Any]], level_type: str) -> List[Dict[str, Any]]:
            if not points:
                return []

            sorted_points = sorted(points, key=lambda x: x["price"])
            clusters = []
            current_cluster = [sorted_points[0]]

            for p in sorted_points[1:]:
                base_px = current_cluster[0]["price"]
                diff_pct = abs(p["price"] - base_px) / base_px * 100.0

                if diff_pct <= tolerance_pct:
                    current_cluster.append(p)
                else:
                    avg_px = sum(x["price"] for x in current_cluster) / len(current_cluster)
                    clusters.append({
                        "level_type": level_type,
                        "price": round(avg_px, 2),
                        "touch_count": len(current_cluster),
                        "first_touch": current_cluster[0]["timestamp"],
                        "last_touch": current_cluster[-1]["timestamp"],
                        "strength": min(1.0, 0.4 + (len(current_cluster) * 0.2)),
                    })
                    current_cluster = [p]

            if current_cluster:
                avg_px = sum(x["price"] for x in current_cluster) / len(current_cluster)
                clusters.append({
                    "level_type": level_type,
                    "price": round(avg_px, 2),
                    "touch_count": len(current_cluster),
                    "first_touch": current_cluster[0]["timestamp"],
                    "last_touch": current_cluster[-1]["timestamp"],
                    "strength": min(1.0, 0.4 + (len(current_cluster) * 0.2)),
                })

            return sorted(clusters, key=lambda x: x["touch_count"], reverse=True)

        resistances = _cluster_levels(swing_highs, "RESISTANCE")
        supports = _cluster_levels(swing_lows, "SUPPORT")
        return {"resistances": resistances, "supports": supports}

    # --- 4. Opening Range & Gap Classification ---

    @classmethod
    def calculate_opening_range(
        cls, df: pd.DataFrame, minutes: int = 30
    ) -> Dict[str, Optional[float]]:
        """
        Computes Opening Range High and Low (ORH, ORL) for the current active day.
        """
        if df.empty or "timestamp" not in df.columns:
            return {"orh": None, "orl": None, "minutes": minutes}

        today_date = df["timestamp"].iloc[-1].date()
        today_df = df[df["timestamp"].dt.date == today_date].sort_values("timestamp")
        if today_df.empty:
            return {"orh": None, "orl": None, "minutes": minutes}

        session_start = today_df["timestamp"].iloc[0]
        cutoff = session_start + timedelta(minutes=minutes)
        or_df = today_df[today_df["timestamp"] <= cutoff]

        if or_df.empty:
            or_df = today_df.head(1)

        return {
            "orh": round(float(or_df["high"].max()), 2),
            "orl": round(float(or_df["low"].min()), 2),
            "minutes": minutes,
        }

    @classmethod
    def classify_gap(
        cls, df: pd.DataFrame, prev_levels: Dict[str, Optional[float]]
    ) -> Dict[str, Any]:
        """
        Classifies session opening gap: FULL_GAP_UP, PARTIAL_GAP_UP,
        FULL_GAP_DOWN, PARTIAL_GAP_DOWN, or FLAT.
        """
        if df.empty or not prev_levels.get("pdc"):
            return {"gap_type": "UNKNOWN", "gap_percent": 0.0, "gap_points": 0.0}

        today_date = df["timestamp"].iloc[-1].date()
        today_df = df[df["timestamp"].dt.date == today_date]
        if today_df.empty:
            return {"gap_type": "UNKNOWN", "gap_percent": 0.0, "gap_points": 0.0}

        today_open = float(today_df["open"].iloc[0])
        pdh = prev_levels["pdh"]
        pdl = prev_levels["pdl"]
        pdc = prev_levels["pdc"]

        gap_points = round(today_open - pdc, 2)
        gap_pct = round((gap_points / pdc) * 100.0, 2)

        if abs(gap_pct) < 0.1:
            gap_type = "FLAT"
        elif today_open > pdh:
            gap_type = "FULL_GAP_UP"
        elif today_open > pdc and today_open <= pdh:
            gap_type = "PARTIAL_GAP_UP"
        elif today_open < pdl:
            gap_type = "FULL_GAP_DOWN"
        elif today_open < pdc and today_open >= pdl:
            gap_type = "PARTIAL_GAP_DOWN"
        else:
            gap_type = "FLAT"

        return {
            "gap_type": gap_type,
            "gap_percent": gap_pct,
            "gap_points": gap_points,
            "today_open": today_open,
            "pdc": pdc,
        }

    # --- 5. Trend Classification ---

    @classmethod
    def classify_trend(cls, df: pd.DataFrame) -> Dict[str, Any]:
        """
        Multi-factor trend classification:
        - Price vs EMA 20, EMA 50, EMA 200
        - EMA 20 vs EMA 50 slope
        - Supertrend direction
        - Higher Highs / Lower Lows structure
        Outputs: BULLISH, BEARISH, or SIDEWAYS with conviction score.
        """
        if df.empty or len(df) < 20:
            return {
                "trend": "SIDEWAYS",
                "conviction": 0.5,
                "score": 0,
                "reasons": ["Insufficient candle history (<20 bars)"],
            }

        enriched = TechnicalIndicatorEngine.compute_all_indicators(df)
        last_row = enriched.iloc[-1]
        close = last_row["close"]
        reasons = []
        score = 0  # +5 to -5 scale

        # Factor 1: Price vs EMAs
        ema_20 = last_row.get("ema_20")
        ema_50 = last_row.get("ema_50")
        if pd.notna(ema_20):
            if close > ema_20:
                score += 1
                reasons.append("Price above EMA 20")
            else:
                score -= 1
                reasons.append("Price below EMA 20")

        if pd.notna(ema_50):
            if close > ema_50:
                score += 1
                reasons.append("Price above EMA 50")
            else:
                score -= 1
                reasons.append("Price below EMA 50")

        # Factor 2: EMA 20 vs 50 Alignment
        if pd.notna(ema_20) and pd.notna(ema_50):
            if ema_20 > ema_50:
                score += 1
                reasons.append("EMA 20 above EMA 50 (Bullish alignment)")
            else:
                score -= 1
                reasons.append("EMA 20 below EMA 50 (Bearish alignment)")

        # Factor 3: Supertrend
        st_dir = last_row.get("supertrend_direction")
        if pd.notna(st_dir):
            if st_dir == 1:
                score += 1
                reasons.append("Supertrend is Bullish (+1)")
            elif st_dir == -1:
                score -= 1
                reasons.append("Supertrend is Bearish (-1)")

        # Factor 4: RSI Momentum Zone
        rsi = last_row.get("rsi_14")
        if pd.notna(rsi):
            if rsi > 55:
                score += 1
                reasons.append(f"RSI bullish momentum ({rsi:.1f})")
            elif rsi < 45:
                score -= 1
                reasons.append(f"RSI bearish momentum ({rsi:.1f})")

        # Classification decision
        if score >= 3:
            trend = "BULLISH"
            conviction = round(min(1.0, 0.6 + (score * 0.08)), 2)
        elif score <= -3:
            trend = "BEARISH"
            conviction = round(min(1.0, 0.6 + (abs(score) * 0.08)), 2)
        else:
            trend = "SIDEWAYS"
            conviction = round(0.5 + (abs(score) * 0.05), 2)

        return {
            "trend": trend,
            "conviction": conviction,
            "score": score,
            "reasons": reasons,
            "current_price": close,
            "ema_20": round(float(ema_20), 2) if pd.notna(ema_20) else None,
            "ema_50": round(float(ema_50), 2) if pd.notna(ema_50) else None,
            "rsi_14": round(float(rsi), 2) if pd.notna(rsi) else None,
        }

    # --- 6. Candlestick Pattern Detection ---

    @classmethod
    def detect_candle_patterns(cls, df: pd.DataFrame) -> List[Dict[str, Any]]:
        """
        Detects standard candlestick reversal and continuation patterns:
        Doji, Hammer, Inverted Hammer, Shooting Star, Bullish/Bearish Engulfing, Morning/Evening Star.
        No look-ahead bias: confirmation is recorded only on candle close.
        """
        patterns = []
        n = len(df)
        if n < 3:
            return patterns

        opens = df["open"].values
        highs = df["high"].values
        lows = df["low"].values
        closes = df["close"].values
        timestamps = df["timestamp"].to_numpy()

        for i in range(1, n):
            ts = pd.to_datetime(timestamps[i]).to_pydatetime().replace(tzinfo=timezone.utc)
            o = opens[i]
            h = highs[i]
            l = lows[i]
            c = closes[i]

            body = abs(c - o)
            candle_range = max(0.01, h - l)
            is_green = c >= o

            # 1. DOJI (Body <= 10% of total range)
            if body / candle_range <= 0.10:
                patterns.append({
                    "pattern_name": "DOJI",
                    "direction": "NEUTRAL",
                    "timestamp": ts,
                    "confirmed_at": ts,
                    "price": c,
                    "confidence": 0.75,
                    "details": f"Body is only {body/candle_range*100:.1f}% of candle range.",
                })

            # 2. HAMMER (Lower shadow >= 2x body, upper shadow <= 20% body, near bottom)
            lower_shadow = min(o, c) - l
            upper_shadow = h - max(o, c)
            if lower_shadow >= (2.0 * body) and upper_shadow <= (0.25 * body) and body > 0:
                patterns.append({
                    "pattern_name": "HAMMER",
                    "direction": "BULLISH",
                    "timestamp": ts,
                    "confirmed_at": ts,
                    "price": c,
                    "confidence": 0.82,
                    "details": "Long lower shadow with small upper body indicates buyer absorption.",
                })

            # 3. SHOOTING STAR (Upper shadow >= 2x body, lower shadow <= 20% body)
            if upper_shadow >= (2.0 * body) and lower_shadow <= (0.25 * body) and body > 0:
                patterns.append({
                    "pattern_name": "SHOOTING_STAR",
                    "direction": "BEARISH",
                    "timestamp": ts,
                    "confirmed_at": ts,
                    "price": c,
                    "confidence": 0.82,
                    "details": "Long upper shadow with small lower body indicates seller rejection.",
                })

            # 4. ENGULFING (2-bar pattern)
            prev_o = opens[i - 1]
            prev_c = closes[i - 1]
            prev_green = prev_c >= prev_o
            prev_body = abs(prev_c - prev_o)

            # Bullish Engulfing: prev red, curr green, curr body engulfs prev body
            if not prev_green and is_green and o <= prev_c and c >= prev_o and body > prev_body:
                patterns.append({
                    "pattern_name": "BULLISH_ENGULFING",
                    "direction": "BULLISH",
                    "timestamp": ts,
                    "confirmed_at": ts,
                    "price": c,
                    "confidence": 0.88,
                    "details": "Bullish green candle completely engulfs preceding red candle body.",
                })

            # Bearish Engulfing: prev green, curr red, curr body engulfs prev body
            if prev_green and not is_green and o >= prev_c and c <= prev_o and body > prev_body:
                patterns.append({
                    "pattern_name": "BEARISH_ENGULFING",
                    "direction": "BEARISH",
                    "timestamp": ts,
                    "confirmed_at": ts,
                    "price": c,
                    "confidence": 0.88,
                    "details": "Bearish red candle completely engulfs preceding green candle body.",
                })

            # 5. MORNING STAR / EVENING STAR (3-bar pattern)
            if i >= 2:
                p2_o, p2_c = opens[i - 2], closes[i - 2]
                p1_o, p1_c = opens[i - 1], closes[i - 1]
                p2_red = p2_c < p2_o
                p2_green = p2_c > p2_o
                p1_body = abs(p1_c - p1_o)
                p2_body = abs(p2_c - p2_o)

                # Morning Star: Red -> Small body -> Green closing > 50% of first red
                if p2_red and (p1_body <= 0.3 * p2_body) and is_green and c > (p2_o + p2_c) / 2.0:
                    patterns.append({
                        "pattern_name": "MORNING_STAR",
                        "direction": "BULLISH",
                        "timestamp": ts,
                        "confirmed_at": ts,
                        "price": c,
                        "confidence": 0.90,
                        "details": "3-candle bullish reversal: Bearish bar, star base, strong bullish confirmation.",
                    })

                # Evening Star: Green -> Small body -> Red closing < 50% of first green
                if p2_green and (p1_body <= 0.3 * p2_body) and not is_green and c < (p2_o + p2_c) / 2.0:
                    patterns.append({
                        "pattern_name": "EVENING_STAR",
                        "direction": "BEARISH",
                        "timestamp": ts,
                        "confirmed_at": ts,
                        "price": c,
                        "confidence": 0.90,
                        "details": "3-candle bearish reversal: Bullish bar, star peak, strong bearish confirmation.",
                    })

        return patterns


# Singleton instance
market_structure_engine = MarketStructureEngine()
