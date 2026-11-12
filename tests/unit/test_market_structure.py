"""
Unit tests for MarketStructureEngine.
Validates Previous session levels, Classic and Fibonacci Pivots,
Swing Highs & Lows with strict zero look-ahead bias validation,
S/R clustering, Opening Range, Gap Classification, Candlestick Patterns, and Trend.
"""

import pytest
import pandas as pd
import numpy as np
from datetime import datetime, timedelta, timezone

from backend.app.services.market_structure_service import MarketStructureEngine


@pytest.fixture
def multi_day_candles_df():
    """Generates two days of 5-minute candles."""
    day1_start = datetime(2026, 11, 9, 9, 15, tzinfo=timezone.utc)
    day2_start = datetime(2026, 11, 10, 9, 15, tzinfo=timezone.utc)

    records = []
    # Day 1: 75 candles (9:15 to 15:30)
    price = 24000.0
    for i in range(75):
        t = day1_start + timedelta(minutes=5 * i)
        records.append({
            "timestamp": t,
            "open": price,
            "high": price + 20.0,
            "low": price - 15.0,
            "close": price + 5.0,
            "volume": 5000,
        })
        price += 5.0

    # Day 2: 75 candles (starts with a gap up to 24500)
    price = 24500.0
    for i in range(75):
        t = day2_start + timedelta(minutes=5 * i)
        records.append({
            "timestamp": t,
            "open": price,
            "high": price + 15.0,
            "low": price - 10.0,
            "close": price + 2.0,
            "volume": 6000,
        })
        price += 2.0

    df = pd.DataFrame(records)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["date"] = df["timestamp"].dt.date
    return df


def test_previous_session_levels(multi_day_candles_df):
    """Verify PDH, PDL, PDO, PDC calculation from preceding day candles."""
    levels = MarketStructureEngine.calculate_previous_session_levels(multi_day_candles_df)
    assert levels["pdh"] is not None
    assert levels["pdl"] is not None
    assert levels["pdo"] is not None
    assert levels["pdc"] is not None
    assert levels["pdh"] > levels["pdl"]

    # In day 1: high reached around 24000 + 75*5 + 20 = ~24395
    assert levels["pdh"] > 24000.0


def test_calculate_pivots_math():
    """Verify Classic Floor Trader and Fibonacci Pivot formulas with known values."""
    high = 100.0
    low = 80.0
    close = 90.0

    pivots = MarketStructureEngine.calculate_pivots(high, low, close)

    # P = (100 + 80 + 90) / 3 = 90.0
    assert pivots["pivot"] == 90.0
    # Range = 20.0
    # R1 = 2*90 - 80 = 100.0
    assert pivots["r1"] == 100.0
    # S1 = 2*90 - 100 = 80.0
    assert pivots["s1"] == 80.0
    # R2 = 90 + 20 = 110.0
    assert pivots["r2"] == 110.0
    # S2 = 90 - 20 = 70.0
    assert pivots["s2"] == 70.0
    # Fibonacci R1 = 90 + 0.382 * 20 = 97.64
    assert pivots["fib_r1"] == 97.64
    # Fibonacci S1 = 90 - 0.382 * 20 = 82.36
    assert pivots["fib_s1"] == 82.36


def test_swing_detection_zero_lookahead_bias():
    """
    CRITICAL TEST: Verify that swing points are confirmed ONLY at bar i + window.
    Bar i cannot be known as a swing point until bar i + window has closed.
    """
    base = datetime(2026, 11, 10, 9, 15, tzinfo=timezone.utc)
    # Construct a definite swing high at index 3 with window=2
    # Bars:
    # 0: high 100
    # 1: high 102
    # 2: high 104
    # 3: high 110  <-- SWING HIGH (higher than 1, 2 and 4, 5)
    # 4: high 105
    # 5: high 103  <-- Confirmation candle for window=2 closes here!
    # 6: high 101
    highs = [100.0, 102.0, 104.0, 110.0, 105.0, 103.0, 101.0]
    lows = [95.0, 96.0, 97.0, 98.0, 97.0, 96.0, 95.0]
    closes = [98.0, 100.0, 102.0, 105.0, 101.0, 99.0, 97.0]
    opens = [96.0, 98.0, 100.0, 102.0, 104.0, 100.0, 98.0]
    timestamps = [base + timedelta(minutes=5 * i) for i in range(7)]

    df = pd.DataFrame({
        "timestamp": timestamps,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": [1000] * 7,
    })

    swing_highs, swing_lows = MarketStructureEngine.detect_confirmed_swings(df, window=2)

    assert len(swing_highs) == 1
    sh = swing_highs[0]
    assert sh["bar_index"] == 3
    assert sh["price"] == 110.0
    # ZERO LOOK-AHEAD BIAS: Confirmation bar MUST be index 3 + 2 = 5
    assert sh["confirmation_bar_index"] == 5
    assert sh["timestamp"] == timestamps[3]
    assert sh["confirmed_at"] == timestamps[5]
    # Timestamp of confirmation is strictly later than candle timestamp
    assert sh["confirmed_at"] > sh["timestamp"]


def test_cluster_support_resistance_zones():
    """Verify swing clustering into resistance and support price zones."""
    base = datetime(2026, 11, 10, 9, 15, tzinfo=timezone.utc)
    # Three swing highs close to each other (around 24100)
    swing_highs = [
        {"price": 24100.0, "timestamp": base, "confirmed_at": base + timedelta(minutes=10), "type": "SWING_HIGH"},
        {"price": 24105.0, "timestamp": base + timedelta(hours=1), "confirmed_at": base + timedelta(hours=1, minutes=10), "type": "SWING_HIGH"},
        {"price": 24095.0, "timestamp": base + timedelta(hours=2), "confirmed_at": base + timedelta(hours=2, minutes=10), "type": "SWING_HIGH"},
    ]
    swing_lows = [
        {"price": 23900.0, "timestamp": base, "confirmed_at": base + timedelta(minutes=10), "type": "SWING_LOW"},
    ]

    zones = MarketStructureEngine.cluster_support_resistance_zones(swing_highs, swing_lows, tolerance_pct=0.35)
    resistances = zones["resistances"]
    supports = zones["supports"]

    assert len(resistances) == 1
    assert resistances[0]["touch_count"] == 3
    assert pytest.approx(resistances[0]["price"], rel=1e-3) == 24100.0
    assert resistances[0]["strength"] == 1.0  # max strength

    assert len(supports) == 1
    assert supports[0]["touch_count"] == 1


def test_opening_range_calculation(multi_day_candles_df):
    """Verify 30-minute Opening Range calculation."""
    or_result = MarketStructureEngine.calculate_opening_range(multi_day_candles_df, minutes=30)
    assert or_result["orh"] is not None
    assert or_result["orl"] is not None
    assert or_result["orh"] >= or_result["orl"]


def test_gap_classification(multi_day_candles_df):
    """Verify FULL_GAP_UP classification for Day 2."""
    prev_levels = MarketStructureEngine.calculate_previous_session_levels(multi_day_candles_df)
    gap_info = MarketStructureEngine.classify_gap(multi_day_candles_df, prev_levels)

    # In our fixture, day 2 opened at 24500 which is > day 1 high (~24395)
    assert gap_info["gap_type"] == "FULL_GAP_UP"
    assert gap_info["gap_points"] > 0
    assert gap_info["gap_percent"] > 0


def test_detect_candlestick_patterns():
    """Verify detection of Doji, Hammer, Shooting Star, and Engulfing patterns."""
    base = datetime(2026, 11, 10, 9, 15, tzinfo=timezone.utc)

    # 1. DOJI candle: Open=100.0, High=105.0, Low=95.0, Close=100.2 (Body 0.2, Range 10.0 -> 2% body)
    doji_df = pd.DataFrame([
        {"timestamp": base, "open": 98.0, "high": 99.0, "low": 97.0, "close": 98.5, "volume": 100},
        {"timestamp": base + timedelta(minutes=5), "open": 100.0, "high": 105.0, "low": 95.0, "close": 100.2, "volume": 100},
        {"timestamp": base + timedelta(minutes=10), "open": 100.5, "high": 101.0, "low": 100.0, "close": 100.8, "volume": 100},
    ])
    doji_patterns = MarketStructureEngine.detect_candle_patterns(doji_df)
    assert any(p["pattern_name"] == "DOJI" for p in doji_patterns)

    # 2. HAMMER candle: Open=100.0, High=100.5, Low=90.0, Close=101.0 (Body 1.0, Lower shadow 10.0 >= 2x body)
    hammer_df = pd.DataFrame([
        {"timestamp": base, "open": 105.0, "high": 106.0, "low": 100.0, "close": 101.0, "volume": 100},
        {"timestamp": base + timedelta(minutes=5), "open": 100.0, "high": 100.5, "low": 90.0, "close": 101.0, "volume": 100},
        {"timestamp": base + timedelta(minutes=10), "open": 101.0, "high": 103.0, "low": 100.5, "close": 102.5, "volume": 100},
    ])
    hammer_patterns = MarketStructureEngine.detect_candle_patterns(hammer_df)
    assert any(p["pattern_name"] == "HAMMER" for p in hammer_patterns)

    # 3. BULLISH ENGULFING: Candle 1 is Red (100 to 95), Candle 2 is Green (94 to 102)
    engulf_df = pd.DataFrame([
        {"timestamp": base, "open": 100.0, "high": 100.5, "low": 94.5, "close": 95.0, "volume": 100},
        {"timestamp": base + timedelta(minutes=5), "open": 94.0, "high": 102.5, "low": 93.5, "close": 102.0, "volume": 200},
        {"timestamp": base + timedelta(minutes=10), "open": 102.0, "high": 103.0, "low": 101.5, "close": 102.8, "volume": 150},
    ])
    engulf_patterns = MarketStructureEngine.detect_candle_patterns(engulf_df)
    assert any(p["pattern_name"] == "BULLISH_ENGULFING" for p in engulf_patterns)


def test_classify_trend(multi_day_candles_df):
    """Verify multi-factor trend classification."""
    trend_res = MarketStructureEngine.classify_trend(multi_day_candles_df)
    assert trend_res["trend"] in ["BULLISH", "BEARISH", "SIDEWAYS"]
    assert 0.0 <= trend_res["conviction"] <= 1.0
    assert len(trend_res["reasons"]) > 0
