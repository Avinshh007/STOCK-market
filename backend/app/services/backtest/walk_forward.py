"""
Walk-Forward Validation & Chronological Dataset Splitter.
Evaluates out-of-sample strategy robustness across rolling windows without time-series leakage.
"""

from typing import List, Dict, Tuple, Optional
from datetime import datetime, timezone
import pandas as pd

from backend.app.schemas.backtest import (
    BacktestRunRequest,
    WalkForwardWindowResult,
    WalkForwardResponse,
)
from backend.app.services.backtest.engine import EventDrivenBacktestEngine


class WalkForwardEngine:
    """Performs chronological walk-forward analysis with zero future contamination."""

    @classmethod
    def execute_walk_forward(
        cls,
        candles_df: pd.DataFrame,
        request: BacktestRunRequest,
        num_windows: int = 3,
        train_ratio: float = 0.60,
    ) -> WalkForwardResponse:
        """
        Splits candle dataset into sequential rolling windows.
        Each window has an In-Sample (training/optimization) slice and an Out-of-Sample (test) slice.
        """
        now = datetime.now(timezone.utc)
        total_bars = len(candles_df)

        if candles_df is None or total_bars < 60:
            return WalkForwardResponse(
                strategy_name=request.strategy_config.strategy_name,
                symbol=request.symbol,
                timeframe=request.timeframe,
                total_windows=0,
                windows=[],
                avg_in_sample_return_pct=0.0,
                avg_out_of_sample_return_pct=0.0,
                walk_forward_efficiency_ratio=0.0,
                is_overfitted=False,
                overfitting_verdict="INSUFFICIENT_SAMPLE",
                data_provenance="SIMULATED",
                is_simulated=True,
                timestamp=now,
            )

        df = candles_df.sort_values("timestamp").reset_index(drop=True)

        # Calculate window length
        window_size = int(total_bars // num_windows)
        window_results: List[WalkForwardWindowResult] = []

        for w_idx in range(num_windows):
            start_idx = w_idx * (window_size // 2) if num_windows > 1 else 0
            end_idx = min(total_bars, start_idx + window_size)
            sub_df = df.iloc[start_idx:end_idx].reset_index(drop=True)

            if len(sub_df) < 25:
                continue

            split_point = int(len(sub_df) * train_ratio)
            train_df = sub_df.iloc[:split_point].reset_index(drop=True)
            test_df = sub_df.iloc[split_point:].reset_index(drop=True)

            if len(train_df) < 15 or len(test_df) < 10:
                continue

            # Run In-Sample Backtest
            is_run = EventDrivenBacktestEngine.run_backtest(candles_df=train_df, request=request)
            # Run Out-of-Sample Backtest
            oos_run = EventDrivenBacktestEngine.run_backtest(candles_df=test_df, request=request)

            is_ret = is_run.return_pct
            oos_ret = oos_run.return_pct
            robust_ratio = round(oos_ret / is_ret, 2) if is_ret > 0 else (1.0 if oos_ret >= 0 else 0.0)

            window_results.append(
                WalkForwardWindowResult(
                    window_index=w_idx + 1,
                    train_start=train_df.iloc[0]["timestamp"],
                    train_end=train_df.iloc[-1]["timestamp"],
                    test_start=test_df.iloc[0]["timestamp"],
                    test_end=test_df.iloc[-1]["timestamp"],
                    in_sample_return_pct=is_ret,
                    in_sample_sharpe=is_run.metrics.sharpe_ratio,
                    in_sample_win_rate_pct=is_run.metrics.win_rate_pct,
                    out_of_sample_return_pct=oos_ret,
                    out_of_sample_sharpe=oos_run.metrics.sharpe_ratio,
                    out_of_sample_win_rate_pct=oos_run.metrics.win_rate_pct,
                    robustness_ratio=robust_ratio,
                )
            )

        if not window_results:
            return WalkForwardResponse(
                strategy_name=request.strategy_config.strategy_name,
                symbol=request.symbol,
                timeframe=request.timeframe,
                total_windows=0,
                windows=[],
                avg_in_sample_return_pct=0.0,
                avg_out_of_sample_return_pct=0.0,
                walk_forward_efficiency_ratio=0.0,
                is_overfitted=False,
                overfitting_verdict="INSUFFICIENT_SAMPLE",
                data_provenance="SIMULATED",
                is_simulated=True,
                timestamp=now,
            )

        avg_is = round(sum(w.in_sample_return_pct for w in window_results) / len(window_results), 2)
        avg_oos = round(sum(w.out_of_sample_return_pct for w in window_results) / len(window_results), 2)
        wfe = round(avg_oos / avg_is, 2) if avg_is > 0 else (1.0 if avg_oos >= 0 else 0.0)

        if wfe >= 0.60:
            verdict = "ROBUST"
            overfitted = False
        elif wfe >= 0.30:
            verdict = "MODERATELY_DEGRADED"
            overfitted = False
        else:
            verdict = "SEVERELY_OVERFITTED"
            overfitted = True

        return WalkForwardResponse(
            strategy_name=request.strategy_config.strategy_name,
            symbol=request.symbol,
            timeframe=request.timeframe,
            total_windows=len(window_results),
            windows=window_results,
            avg_in_sample_return_pct=avg_is,
            avg_out_of_sample_return_pct=avg_oos,
            walk_forward_efficiency_ratio=wfe,
            is_overfitted=overfitted,
            overfitting_verdict=verdict,
            data_provenance="SIMULATED",
            is_simulated=True,
            timestamp=now,
        )
