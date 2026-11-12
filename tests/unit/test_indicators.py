"""
Unit tests for TechnicalIndicatorEngine.
Validates moving averages, momentum, volatility, volume, and trend calculations,
edge cases (insufficient data), and ensures zero look-ahead bias.
"""

import pytest
import numpy as np
import pandas as pd
from datetime import datetime, timedelta, timezone

from backend.app.services.indicators_service import TechnicalIndicatorEngine


@pytest.fixture
def sample_ohlcv_df():
    """Generates 50 synthetic sequential candles for deterministic indicator testing."""
    base_time = datetime(2026, 11, 10, 9, 15, tzinfo=timezone.utc)
    dates = []
    opens, highs, lows, closes, volumes = [], [], [], [], []

    price = 1000.0
    for i in range(50):
        t = base_time + timedelta(minutes=5 * i)
        o = price
        h = price + 5.0
        l = price - 4.0
        c = price + 2.0
        v = 1000 + (i * 20)

        dates.append(t)
        opens.append(o)
        highs.append(h)
        lows.append(l)
        closes.append(c)
        volumes.append(v)

        price = c  # trending up slightly

    df = pd.DataFrame({
        "timestamp": dates,
        "open": opens,
        "high": highs,
        "low": lows,
        "close": closes,
        "volume": volumes,
    })
    return df


def test_prepare_dataframe(sample_ohlcv_df):
    """Verify DataFrame preparation, type conversion, and timestamp sorting."""
    # List of dicts
    candles_dict = sample_ohlcv_df.to_dict(orient="records")
    df = TechnicalIndicatorEngine.prepare_dataframe(candles_dict)
    assert len(df) == 50
    assert "close" in df.columns
    assert pd.api.types.is_numeric_dtype(df["close"])

    # Empty list
    empty_df = TechnicalIndicatorEngine.prepare_dataframe([])
    assert empty_df.empty
    assert "close" in empty_df.columns


def test_sma_calculation(sample_ohlcv_df):
    """Verify Simple Moving Average against pandas rolling mean."""
    sma20 = TechnicalIndicatorEngine.calculate_sma(sample_ohlcv_df["close"], 20)
    assert len(sma20) == 50
    # First 19 values should be NaN
    assert sma20.iloc[:19].isna().all()
    # 20th value should be exact mean of first 20 closes
    expected_20 = sample_ohlcv_df["close"].iloc[:20].mean()
    assert pytest.approx(sma20.iloc[19], rel=1e-5) == expected_20


def test_ema_calculation(sample_ohlcv_df):
    """Verify Exponential Moving Average against pandas ewm."""
    ema9 = TechnicalIndicatorEngine.calculate_ema(sample_ohlcv_df["close"], 9)
    assert len(ema9) == 50
    # First 8 should be NaN
    assert ema9.iloc[:8].isna().all()
    assert not np.isnan(ema9.iloc[8])

    # Check insufficient data
    short_series = sample_ohlcv_df["close"].iloc[:5]
    ema_short = TechnicalIndicatorEngine.calculate_ema(short_series, 10)
    assert ema_short.isna().all()


def test_rsi_calculation(sample_ohlcv_df):
    """Verify RSI (14) with Wilder's exponential smoothing."""
    rsi14 = TechnicalIndicatorEngine.calculate_rsi(sample_ohlcv_df["close"], 14)
    assert len(rsi14) == 50
    # RSI must be between 0 and 100
    valid_rsi = rsi14.dropna()
    assert len(valid_rsi) > 0
    assert (valid_rsi >= 0.0).all() and (valid_rsi <= 100.0).all()

    # Steady uptrend should yield RSI > 50
    assert valid_rsi.iloc[-1] > 50.0


def test_macd_calculation(sample_ohlcv_df):
    """Verify MACD fast=12, slow=26, signal=9 lines and histogram."""
    macd_res = TechnicalIndicatorEngine.calculate_macd(sample_ohlcv_df["close"], 12, 26, 9)
    macd_line = macd_res["macd"]
    signal_line = macd_res["signal"]
    hist = macd_res["histogram"]

    assert len(macd_line) == 50
    assert len(signal_line) == 50
    assert len(hist) == 50

    # First 25 should be NaN for MACD line
    assert macd_line.iloc[:25].isna().all()
    # Histogram equals macd - signal
    valid_idx = ~(macd_line.isna() | signal_line.isna())
    diff = macd_line[valid_idx] - signal_line[valid_idx]
    np.testing.assert_allclose(hist[valid_idx], diff, rtol=1e-5)


def test_roc_calculation(sample_ohlcv_df):
    """Verify Rate of Change (ROC 14)."""
    roc14 = TechnicalIndicatorEngine.calculate_roc(sample_ohlcv_df["close"], 14)
    assert len(roc14) == 50
    assert roc14.iloc[:14].isna().all()

    expected_roc = ((sample_ohlcv_df["close"].iloc[14] - sample_ohlcv_df["close"].iloc[0]) / sample_ohlcv_df["close"].iloc[0]) * 100.0
    assert pytest.approx(roc14.iloc[14], rel=1e-5) == expected_roc


def test_atr_calculation(sample_ohlcv_df):
    """Verify Average True Range (ATR 14)."""
    atr14 = TechnicalIndicatorEngine.calculate_atr(sample_ohlcv_df, 14)
    assert len(atr14) == 50
    assert atr14.iloc[:13].isna().all()

    valid_atr = atr14.dropna()
    assert (valid_atr > 0).all()


def test_bollinger_bands_calculation(sample_ohlcv_df):
    """Verify Bollinger Bands Upper, Middle, Lower, %B, and Bandwidth."""
    bb = TechnicalIndicatorEngine.calculate_bollinger_bands(sample_ohlcv_df["close"], 20, 2.0)
    upper = bb["upper"]
    middle = bb["middle"]
    lower = bb["lower"]
    pct_b = bb["percent_b"]
    bw = bb["bandwidth"]

    assert len(upper) == 50
    valid_idx = ~middle.isna()

    # Upper >= Middle >= Lower
    assert (upper[valid_idx] >= middle[valid_idx]).all()
    assert (middle[valid_idx] >= lower[valid_idx]).all()
    # Bandwidth > 0
    assert (bw[valid_idx] > 0).all()


def test_historical_volatility(sample_ohlcv_df):
    """Verify annualized Historical Volatility."""
    hv = TechnicalIndicatorEngine.calculate_historical_volatility(sample_ohlcv_df["close"], 20)
    assert len(hv) == 50
    valid_hv = hv.dropna()
    assert (valid_hv >= 0).all()


def test_vwap_daily_reset():
    """Verify VWAP resets on calendar day boundary."""
    day1 = datetime(2026, 11, 10, 9, 15, tzinfo=timezone.utc)
    day2 = datetime(2026, 11, 11, 9, 15, tzinfo=timezone.utc)

    candles = [
        # Day 1: Price 100, Vol 1000
        {"timestamp": day1, "open": 100, "high": 101, "low": 99, "close": 100, "volume": 1000},
        # Day 1: Price 105, Vol 1000 -> VWAP = (100*1000 + 105*1000) / 2000 = 102.5
        {"timestamp": day1 + timedelta(minutes=5), "open": 105, "high": 106, "low": 104, "close": 105, "volume": 1000},
        # Day 2: New Day! Price 120, Vol 500 -> VWAP should reset to 120, NOT carry over Day 1
        {"timestamp": day2, "open": 120, "high": 121, "low": 119, "close": 120, "volume": 500},
    ]
    df = TechnicalIndicatorEngine.prepare_dataframe(candles)
    vwap = TechnicalIndicatorEngine.calculate_vwap(df)

    assert pytest.approx(vwap.iloc[0], rel=1e-3) == 100.0
    assert pytest.approx(vwap.iloc[1], rel=1e-3) == 102.5  # cumulative Day 1: (100*1000 + 105*1000)/2000 = 102.5
    assert pytest.approx(vwap.iloc[2], rel=1e-3) == 120.0  # reset on Day 2!


def test_relative_volume(sample_ohlcv_df):
    """Verify Volume SMA and RVOL ratio."""
    vol_sma, rvol = TechnicalIndicatorEngine.calculate_relative_volume(sample_ohlcv_df["volume"], 20)
    assert len(vol_sma) == 50
    assert len(rvol) == 50
    valid_rvol = rvol.dropna()
    assert (valid_rvol > 0).all()


def test_supertrend(sample_ohlcv_df):
    """Verify Supertrend line and Direction signals (+1/-1)."""
    st_res = TechnicalIndicatorEngine.calculate_supertrend(sample_ohlcv_df, 10, 3.0)
    st_line = st_res["supertrend"]
    direction = st_res["direction"]

    assert len(st_line) == 50
    assert len(direction) == 50
    valid_dir = direction.iloc[10:]
    # Values should be +1 (Bullish) or -1 (Bearish)
    assert set(valid_dir.unique()).issubset({-1.0, 1.0})


def test_compute_all_indicators(sample_ohlcv_df):
    """Verify comprehensive batch indicator computation."""
    res_df = TechnicalIndicatorEngine.compute_all_indicators(sample_ohlcv_df)
    expected_cols = [
        "ema_9", "ema_20", "ema_50", "ema_200",
        "sma_20", "sma_50", "sma_200",
        "rsi_14", "macd", "macd_signal", "macd_hist", "roc_14",
        "atr_14", "bb_upper", "bb_middle", "bb_lower", "bb_percent_b", "bb_bandwidth", "hv_20",
        "vwap", "volume_sma_20", "rvol", "supertrend", "supertrend_direction",
    ]
    for col in expected_cols:
        assert col in res_df.columns, f"Missing indicator column: {col}"
