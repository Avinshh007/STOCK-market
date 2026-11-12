"""
Walk-Forward Validation & Chronological Dataset Splitter.
Evaluates out-of-sample strategy robustness across rolling windows without time-series leakage.
Properly handles edge cases: negative in-sample baseline, zero trades, undefined ratios,
and insufficient sample sizes without issuing unsupported overfitting diagnoses.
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
        Calculates Walk-Forward Efficiency Ratio (WFE) = Avg OOS Return / Avg IS Return.
        """
        now = datetime.now(timezone.utc)
        total_bars = len(candles_df) if candles_df is not None else 0

        # Edge Case 1: Insufficient Total Observations
        if candles_df is None or total_bars < 30:
            return WalkForwardResponse(
                strategy_name=request.strategy_config.strategy_name,
                symbol=request.symbol,
                timeframe=request.timeframe,
                total_windows=0,
                windows=[],
                avg_in_sample_return_pct=0.0,
                avg_out_of_sample_return_pct=0.0,
                walk_forward_efficiency_ratio=None,
                is_overfitted=False,
                overfitting_verdict="INSUFFICIENT_DATA",
                verdict_explanation=f"Dataset has only {total_bars} bars. Minimum 30 sequential bars required for walk-forward splitting.",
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

            if len(sub_df) < 20:
                continue

            split_point = int(len(sub_df) * train_ratio)
            train_df = sub_df.iloc[:split_point].reset_index(drop=True)
            test_df = sub_df.iloc[split_point:].reset_index(drop=True)

            if len(train_df) < 10 or len(test_df) < 5:
                continue

            # Run In-Sample Backtest
            is_run = EventDrivenBacktestEngine.run_backtest(candles_df=train_df, request=request)
            # Run Out-of-Sample Backtest
            oos_run = EventDrivenBacktestEngine.run_backtest(candles_df=test_df, request=request)

            is_ret = is_run.return_pct
            oos_ret = oos_run.return_pct

            # Window-level robustness ratio
            if is_ret > 0:
                robust_ratio = round(oos_ret / is_ret, 2)
            else:
                robust_ratio = None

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
                    in_sample_trades=is_run.metrics.total_trades,
                    out_of_sample_return_pct=oos_ret,
                    out_of_sample_sharpe=oos_run.metrics.sharpe_ratio,
                    out_of_sample_win_rate_pct=oos_run.metrics.win_rate_pct,
                    out_of_sample_trades=oos_run.metrics.total_trades,
                    robustness_ratio=robust_ratio,
                )
            )

        # Edge Case 2: Insufficient Valid Windows
        if not window_results or len(window_results) < 2:
            return WalkForwardResponse(
                strategy_name=request.strategy_config.strategy_name,
                symbol=request.symbol,
                timeframe=request.timeframe,
                total_windows=len(window_results),
                windows=window_results,
                avg_in_sample_return_pct=0.0,
                avg_out_of_sample_return_pct=0.0,
                walk_forward_efficiency_ratio=None,
                is_overfitted=False,
                overfitting_verdict="INSUFFICIENT_DATA",
                verdict_explanation=f"Only {len(window_results)} valid windows constructed. At least 2 windows required for walk-forward comparison.",
                data_provenance="SIMULATED",
                is_simulated=True,
                timestamp=now,
            )

        total_is_trades = sum(w.in_sample_trades for w in window_results)
        total_oos_trades = sum(w.out_of_sample_trades for w in window_results)
        total_trades = total_is_trades + total_oos_trades

        avg_is = round(sum(w.in_sample_return_pct for w in window_results) / len(window_results), 2)
        avg_oos = round(sum(w.out_of_sample_return_pct for w in window_results) / len(window_results), 2)

        # Edge Case 3: Zero Trades in All Windows
        if total_trades == 0:
            return WalkForwardResponse(
                strategy_name=request.strategy_config.strategy_name,
                symbol=request.symbol,
                timeframe=request.timeframe,
                total_windows=len(window_results),
                windows=window_results,
                avg_in_sample_return_pct=0.0,
                avg_out_of_sample_return_pct=0.0,
                walk_forward_efficiency_ratio=None,
                is_overfitted=False,
                overfitting_verdict="NO_TRADES",
                verdict_explanation="Zero trades were generated across all walk-forward windows. Efficiency ratio is mathematically undefined.",
                data_provenance="SIMULATED",
                is_simulated=True,
                timestamp=now,
            )

        # Edge Case 4: Negative or Zero In-Sample Performance
        if avg_is <= 0.0:
            return WalkForwardResponse(
                strategy_name=request.strategy_config.strategy_name,
                symbol=request.symbol,
                timeframe=request.timeframe,
                total_windows=len(window_results),
                windows=window_results,
                avg_in_sample_return_pct=avg_is,
                avg_out_of_sample_return_pct=avg_oos,
                walk_forward_efficiency_ratio=None,
                is_overfitted=False,
                overfitting_verdict="NEGATIVE_IN_SAMPLE",
                verdict_explanation=(
                    f"In-sample baseline performance is non-positive ({avg_is:+.2f}%). "
                    "Walk-Forward Efficiency (OOS/IS) is mathematically undefined when the in-sample denominator is non-positive. "
                    "Cannot diagnose overfitting on an unviable in-sample baseline."
                ),
                data_provenance="SIMULATED",
                is_simulated=True,
                timestamp=now,
            )

        # Valid In-Sample Baseline (avg_is > 0.0) -> Compute WFE
        wfe = round(avg_oos / avg_is, 2)

        if wfe >= 0.50:
            verdict = "ROBUST"
            overfitted = False
            explanation = f"Strategy demonstrates robust walk-forward efficiency (WFE = {wfe:.2f} >= 0.50). Out-of-sample returns preserve at least 50% of in-sample edge."
        elif wfe >= 0.20:
            verdict = "MODERATELY_DEGRADED"
            overfitted = False
            explanation = f"Strategy demonstrates moderate walk-forward performance degradation (WFE = {wfe:.2f}). Modest parameter decay observed."
        else:
            verdict = "SEVERELY_OVERFITTED"
            overfitted = True
            explanation = f"Strategy exhibits severe out-of-sample performance collapse (WFE = {wfe:.2f} < 0.20). In-sample gains failed to translate out-of-sample."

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
            verdict_explanation=explanation,
            data_provenance="SIMULATED",
            is_simulated=True,
            timestamp=now,
        )
