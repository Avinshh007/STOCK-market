"""
Technical Indicator Engine.
Computes Moving Averages, Momentum, Volatility, Volume, and Trend indicators.
Strictly prevents look-ahead bias and handles insufficient candle histories gracefully.
"""

from typing import Dict, List, Optional, Any, Union, Tuple
import numpy as np
import pandas as pd
from backend.app.core.logging import app_logger


class TechnicalIndicatorEngine:
    """Modular, vector-optimized technical indicator calculation engine."""

    @staticmethod
    def prepare_dataframe(candles: Union[List[Dict[str, Any]], pd.DataFrame]) -> pd.DataFrame:
        """Converts candle list into sorted datetime-indexed DataFrame with clean float columns."""
        if isinstance(candles, pd.DataFrame):
            df = candles.copy()
        else:
            if not candles:
                return pd.DataFrame(columns=["open", "high", "low", "close", "volume"])
            df = pd.DataFrame(candles)

        if "timestamp" in df.columns:
            df["timestamp"] = pd.to_datetime(df["timestamp"])
            df = df.sort_values("timestamp").reset_index(drop=True)

        for col in ["open", "high", "low", "close", "volume"]:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce")

        return df

    # --- Moving Averages ---

    @staticmethod
    def calculate_sma(series: pd.Series, period: int) -> pd.Series:
        """Calculates Simple Moving Average."""
        if len(series) < period:
            return pd.Series(index=series.index, dtype=float)
        return series.rolling(window=period, min_periods=period).mean()

    @staticmethod
    def calculate_ema(series: pd.Series, period: int) -> pd.Series:
        """Calculates Exponential Moving Average with no look-ahead bias."""
        if len(series) < period:
            return pd.Series(index=series.index, dtype=float)
        return series.ewm(span=period, adjust=False, min_periods=period).mean()

    # --- Momentum ---

    @staticmethod
    def calculate_rsi(series: pd.Series, period: int = 14) -> pd.Series:
        """
        Calculates Relative Strength Index (RSI) using Wilder's exponential smoothing.
        """
        if len(series) <= period:
            return pd.Series(index=series.index, dtype=float)

        delta = series.diff()
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)

        avg_gain = gain.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
        avg_loss = loss.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()

        rs = avg_gain / avg_loss.replace(0, np.nan)
        rsi = 100.0 - (100.0 / (1.0 + rs))
        # Handle 0 loss edge case
        rsi = rsi.where(avg_loss != 0, 100.0)
        rsi = rsi.where(avg_gain != 0, 0.0)
        return rsi

    @staticmethod
    def calculate_macd(
        series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9
    ) -> Dict[str, pd.Series]:
        """Calculates MACD line, Signal line, and Histogram."""
        if len(series) < slow:
            empty = pd.Series(index=series.index, dtype=float)
            return {"macd": empty, "signal": empty, "histogram": empty}

        ema_fast = series.ewm(span=fast, adjust=False, min_periods=fast).mean()
        ema_slow = series.ewm(span=slow, adjust=False, min_periods=slow).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal, adjust=False, min_periods=signal).mean()
        hist = macd_line - signal_line

        return {
            "macd": macd_line,
            "signal": signal_line,
            "histogram": hist,
        }

    @staticmethod
    def calculate_roc(series: pd.Series, period: int = 14) -> pd.Series:
        """Calculates Rate of Change (ROC %): ((Close - Close_n) / Close_n) * 100."""
        if len(series) <= period:
            return pd.Series(index=series.index, dtype=float)
        return series.pct_change(periods=period) * 100.0

    # --- Volatility ---

    @staticmethod
    def calculate_atr(df: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calculates Average True Range (ATR) using Wilder's smoothing."""
        if len(df) < period:
            return pd.Series(index=df.index, dtype=float)

        high = df["high"]
        low = df["low"]
        close = df["close"]
        prev_close = close.shift(1)

        tr1 = high - low
        tr2 = (high - prev_close).abs()
        tr3 = (low - prev_close).abs()

        true_range = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
        atr = true_range.ewm(alpha=1.0 / period, min_periods=period, adjust=False).mean()
        return atr

    @staticmethod
    def calculate_bollinger_bands(
        series: pd.Series, period: int = 20, num_std: float = 2.0
    ) -> Dict[str, pd.Series]:
        """Calculates Bollinger Bands: Upper, Middle, Lower, %B, and Bandwidth."""
        if len(series) < period:
            empty = pd.Series(index=series.index, dtype=float)
            return {
                "upper": empty,
                "middle": empty,
                "lower": empty,
                "percent_b": empty,
                "bandwidth": empty,
            }

        middle = series.rolling(window=period, min_periods=period).mean()
        std = series.rolling(window=period, min_periods=period).std()
        upper = middle + (num_std * std)
        lower = middle - (num_std * std)

        band_range = (upper - lower).replace(0, np.nan)
        percent_b = (series - lower) / band_range
        bandwidth = (band_range / middle) * 100.0

        return {
            "upper": upper,
            "middle": middle,
            "lower": lower,
            "percent_b": percent_b,
            "bandwidth": bandwidth,
        }

    @staticmethod
    def calculate_historical_volatility(series: pd.Series, period: int = 20) -> pd.Series:
        """Calculates Annualized Historical Volatility (%) using log returns."""
        if len(series) <= period:
            return pd.Series(index=series.index, dtype=float)

        log_returns = np.log(series / series.shift(1))
        # Annualized with trading days sqrt(252)
        hv = log_returns.rolling(window=period, min_periods=period).std() * np.sqrt(252) * 100.0
        return hv

    # --- Volume & Trend ---

    @staticmethod
    def calculate_vwap(df: pd.DataFrame) -> pd.Series:
        """
        Calculates Volume-Weighted Average Price (VWAP).
        Resets intraday on each calendar day boundary.
        """
        if df.empty or "volume" not in df.columns:
            return pd.Series(index=df.index, dtype=float)

        typical_price = (df["high"] + df["low"] + df["close"]) / 3.0
        tp_v = typical_price * df["volume"]

        if "timestamp" in df.columns:
            # Group by calendar date for daily reset
            dates = df["timestamp"].dt.date
            cum_tp_v = tp_v.groupby(dates).cumsum()
            cum_v = df["volume"].groupby(dates).cumsum()
        else:
            cum_tp_v = tp_v.cumsum()
            cum_v = df["volume"].cumsum()

        vwap = cum_tp_v / cum_v.replace(0, np.nan)
        return vwap

    @staticmethod
    def calculate_relative_volume(
        volume_series: pd.Series, period: int = 20
    ) -> Tuple[pd.Series, pd.Series]:
        """Calculates Volume Moving Average (SMA) and Relative Volume (RVOL ratio)."""
        if len(volume_series) < period:
            empty = pd.Series(index=volume_series.index, dtype=float)
            return empty, empty

        vol_sma = volume_series.rolling(window=period, min_periods=period).mean()
        rvol = volume_series / vol_sma.replace(0, np.nan)
        return vol_sma, rvol

    @classmethod
    def calculate_supertrend(
        cls, df: pd.DataFrame, period: int = 10, multiplier: float = 3.0
    ) -> Dict[str, pd.Series]:
        """
        Calculates Supertrend line and Direction (+1 for Bullish, -1 for Bearish).
        Strict iterative evaluation prevents future look-ahead bias.
        """
        if len(df) < period:
            empty = pd.Series(index=df.index, dtype=float)
            return {"supertrend": empty, "direction": empty}

        atr = cls.calculate_atr(df, period)
        hl2 = (df["high"] + df["low"]) / 2.0

        basic_upper = hl2 + (multiplier * atr)
        basic_lower = hl2 - (multiplier * atr)

        n = len(df)
        final_upper = np.zeros(n)
        final_lower = np.zeros(n)
        supertrend = np.zeros(n)
        direction = np.zeros(n)

        close = df["close"].values
        b_upper = basic_upper.values
        b_lower = basic_lower.values

        for i in range(period, n):
            # Final Upper Band
            if b_upper[i] < final_upper[i - 1] or close[i - 1] > final_upper[i - 1]:
                final_upper[i] = b_upper[i]
            else:
                final_upper[i] = final_upper[i - 1]

            # Final Lower Band
            if b_lower[i] > final_lower[i - 1] or close[i - 1] < final_lower[i - 1]:
                final_lower[i] = b_lower[i]
            else:
                final_lower[i] = final_lower[i - 1]

            # Supertrend & Direction
            prev_direction = direction[i - 1] if i > period else 1
            if prev_direction == 1:
                if close[i] < final_lower[i]:
                    direction[i] = -1
                    supertrend[i] = final_upper[i]
                else:
                    direction[i] = 1
                    supertrend[i] = final_lower[i]
            else:
                if close[i] > final_upper[i]:
                    direction[i] = 1
                    supertrend[i] = final_lower[i]
                else:
                    direction[i] = -1
                    supertrend[i] = final_upper[i]

        # First 'period' rows are NaN
        final_upper[:period] = np.nan
        final_lower[:period] = np.nan
        supertrend[:period] = np.nan
        direction[:period] = np.nan

        return {
            "supertrend": pd.Series(supertrend, index=df.index),
            "direction": pd.Series(direction, index=df.index),
        }

    @classmethod
    def compute_all_indicators(
        cls, candles: Union[List[Dict[str, Any]], pd.DataFrame]
    ) -> pd.DataFrame:
        """
        Computes the complete suite of technical indicators for the supplied candles.
        Returns enriched DataFrame with all computed indicator columns.
        """
        df = cls.prepare_dataframe(candles)
        if df.empty:
            return df

        close = df["close"]

        # Exponential Moving Averages
        df["ema_9"] = cls.calculate_ema(close, 9)
        df["ema_20"] = cls.calculate_ema(close, 20)
        df["ema_50"] = cls.calculate_ema(close, 50)
        df["ema_200"] = cls.calculate_ema(close, 200)

        # Simple Moving Averages
        df["sma_20"] = cls.calculate_sma(close, 20)
        df["sma_50"] = cls.calculate_sma(close, 50)
        df["sma_200"] = cls.calculate_sma(close, 200)

        # Momentum
        df["rsi_14"] = cls.calculate_rsi(close, 14)
        macd_dict = cls.calculate_macd(close, 12, 26, 9)
        df["macd"] = macd_dict["macd"]
        df["macd_signal"] = macd_dict["signal"]
        df["macd_hist"] = macd_dict["histogram"]
        df["roc_14"] = cls.calculate_roc(close, 14)

        # Volatility
        df["atr_14"] = cls.calculate_atr(df, 14)
        bb_dict = cls.calculate_bollinger_bands(close, 20, 2.0)
        df["bb_upper"] = bb_dict["upper"]
        df["bb_middle"] = bb_dict["middle"]
        df["bb_lower"] = bb_dict["lower"]
        df["bb_percent_b"] = bb_dict["percent_b"]
        df["bb_bandwidth"] = bb_dict["bandwidth"]
        df["hv_20"] = cls.calculate_historical_volatility(close, 20)

        # Volume & Trend
        df["vwap"] = cls.calculate_vwap(df)
        vol_sma, rvol = cls.calculate_relative_volume(df["volume"], 20)
        df["volume_sma_20"] = vol_sma
        df["rvol"] = rvol

        st_dict = cls.calculate_supertrend(df, 10, 3.0)
        df["supertrend"] = st_dict["supertrend"]
        df["supertrend_direction"] = st_dict["direction"]

        return df


# Singleton instance
indicator_engine = TechnicalIndicatorEngine()
