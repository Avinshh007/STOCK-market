"""
Event-Driven Backtest Simulation Engine.
Implements strict anti-lookahead execution, Indian market transaction cost modeling,
position state machines, and multi-metric statistical evaluation.
"""

import math
import uuid
from typing import List, Dict, Tuple, Optional, Any
from datetime import datetime, timezone, timedelta
import pandas as pd
import numpy as np

from backend.app.schemas.backtest import (
    BacktestStrategyConfig,
    CostModelConfig,
    BacktestRunRequest,
    BacktestTradeSchema,
    BacktestMetricsSchema,
    EquityPointSchema,
    BacktestRunResponse,
)
from backend.app.services.backtest.cost_model import CostModelEngine, TradeCostBreakdown
from backend.app.services.indicators_service import TechnicalIndicatorEngine


class EventDrivenBacktestEngine:
    """
    Executes chronological event-driven backtesting with strict anti-lookahead guarantees.
    """

    @classmethod
    def run_backtest(
        cls,
        candles_df: pd.DataFrame,
        request: BacktestRunRequest,
        provenance: str = "SIMULATED",
        is_simulated: bool = True,
    ) -> BacktestRunResponse:
        """
        Executes backtest over provided candle series.
        Candles DataFrame must contain columns: [timestamp, open, high, low, close, volume].
        """
        start_exec = datetime.now(timezone.utc)
        run_id = f"run_{uuid.uuid4().hex[:12]}"

        if candles_df is None or candles_df.empty or len(candles_df) < 15:
            # Insufficient candles
            empty_metrics = cls._calculate_metrics([], request.initial_capital, request.initial_capital, candles_df)
            return BacktestRunResponse(
                run_id=run_id,
                strategy_name=request.strategy_config.strategy_name,
                symbol=request.symbol,
                timeframe=request.timeframe,
                start_date=datetime.now(timezone.utc),
                end_date=datetime.now(timezone.utc),
                initial_capital=request.initial_capital,
                final_equity=request.initial_capital,
                net_profit=0.0,
                gross_profit=0.0,
                gross_loss=0.0,
                total_costs=0.0,
                return_pct=0.0,
                status="FAILED",
                execution_time_seconds=0.0,
                data_provenance=provenance,
                is_simulated=is_simulated,
                cost_model_version=request.cost_config.cost_model_label,
                market_segment=request.cost_config.market_segment,
                bias_config_version="1.0.0",
                metrics=empty_metrics,
                trades_sample=[],
                equity_curve=[],
                created_at=start_exec,
            )

        # Ensure sorted chronologically
        df = candles_df.sort_values("timestamp").reset_index(drop=True)
        # Precompute indicators up-front, but only reveal slice 0:t to each bar's signal logic
        enriched_df = TechnicalIndicatorEngine.compute_all_indicators(df)

        cfg = request.strategy_config
        cost_cfg = request.cost_config
        capital = request.initial_capital
        equity = capital
        trades: List[BacktestTradeSchema] = []
        equity_curve: List[EquityPointSchema] = []

        # Position tracking state
        in_position = False
        pos_direction = "BUY"
        pos_entry_price = 0.0
        pos_qty = 0
        pos_entry_time = None
        pos_entry_bar = 0
        pos_target_price = 0.0
        pos_stop_price = 0.0
        pos_entry_reason = ""
        highest_favorable_price = 0.0
        lowest_favorable_price = 0.0

        n = len(enriched_df)
        trade_counter = 0
        peak_equity = capital

        equity_curve.append(
            EquityPointSchema(
                timestamp=enriched_df.iloc[0]["timestamp"],
                equity=capital,
                drawdown_pct=0.0,
                trade_number=0,
            )
        )

        # Chronological Event Loop
        for i in range(15, n - 1):
            curr_bar = enriched_df.iloc[i]
            next_bar = enriched_df.iloc[i + 1]  # Next bar is where orders fill
            bar_time = curr_bar["timestamp"]
            curr_close = float(curr_bar["close"])

            # -------------------------------------------------------------
            # 1. POSITION MANAGEMENT & EXIT LOGIC (Evaluated on next_bar)
            # -------------------------------------------------------------
            if in_position:
                holding_bars = (i + 1) - pos_entry_bar
                next_open = float(next_bar["open"])
                next_high = float(next_bar["high"])
                next_low = float(next_bar["low"])
                exit_triggered = False
                exit_price = next_open
                exit_reason = "SESSION_CLOSE"

                # Check Session Square-off (15:15 IST / 09:45 UTC or date change)
                is_session_end = False
                if cfg.session_close_exit:
                    if hasattr(bar_time, "hour"):
                        if (bar_time.hour == 9 and bar_time.minute >= 45) or (bar_time.hour >= 10):
                            is_session_end = True
                    if hasattr(bar_time, "date") and hasattr(next_bar["timestamp"], "date"):
                        if bar_time.date() != next_bar["timestamp"].date():
                            is_session_end = True

                is_ambiguous = False
                is_gap = False

                if pos_direction == "BUY":
                    # Update trailing stop
                    if cfg.use_trailing_stop:
                        if next_high > highest_favorable_price:
                            highest_favorable_price = next_high
                            new_trail = highest_favorable_price * (1.0 - cfg.trailing_stop_pct)
                            if new_trail > pos_stop_price:
                                pos_stop_price = new_trail

                    # 1. Check Intrabar Ambiguity: Both Target and Stop touched in same candle
                    if next_high >= pos_target_price and next_low <= pos_stop_price:
                        # Conservative institutional risk assumption: Stop-loss was hit first
                        exit_triggered = True
                        is_ambiguous = True
                        exit_reason = "STOP_LOSS"
                        if next_open <= pos_stop_price:
                            exit_price = next_open
                            is_gap = True
                        else:
                            exit_price = pos_stop_price
                    # 2. Check Stop Loss with Gap detection
                    elif next_open <= pos_stop_price:
                        exit_triggered = True
                        exit_price = next_open
                        is_gap = True
                        exit_reason = "STOP_LOSS"
                    elif next_low <= pos_stop_price:
                        exit_triggered = True
                        exit_price = pos_stop_price
                        exit_reason = "STOP_LOSS"
                    # 3. Check Target Hit with Gap detection
                    elif next_open >= pos_target_price:
                        exit_triggered = True
                        exit_price = next_open
                        is_gap = True
                        exit_reason = "TARGET"
                    elif next_high >= pos_target_price:
                        exit_triggered = True
                        exit_price = pos_target_price
                        exit_reason = "TARGET"
                    # 4. Check Time-based Exit
                    elif holding_bars >= cfg.max_holding_bars:
                        exit_triggered = True
                        exit_price = next_open
                        exit_reason = "TIME_LIMIT"
                    # 5. Check Session Square-off
                    elif is_session_end:
                        exit_triggered = True
                        exit_price = next_open
                        exit_reason = "SESSION_CLOSE"

                else:  # Short Position (SELL)
                    if cfg.use_trailing_stop:
                        if next_low < lowest_favorable_price:
                            lowest_favorable_price = next_low
                            new_trail = lowest_favorable_price * (1.0 + cfg.trailing_stop_pct)
                            if new_trail < pos_stop_price:
                                pos_stop_price = new_trail

                    # 1. Check Intrabar Ambiguity: Both Target and Stop touched in same candle
                    if next_low <= pos_target_price and next_high >= pos_stop_price:
                        exit_triggered = True
                        is_ambiguous = True
                        exit_reason = "STOP_LOSS"
                        if next_open >= pos_stop_price:
                            exit_price = next_open
                            is_gap = True
                        else:
                            exit_price = pos_stop_price
                    # 2. Check Stop Loss with Gap detection
                    elif next_open >= pos_stop_price:
                        exit_triggered = True
                        exit_price = next_open
                        is_gap = True
                        exit_reason = "STOP_LOSS"
                    elif next_high >= pos_stop_price:
                        exit_triggered = True
                        exit_price = pos_stop_price
                        exit_reason = "STOP_LOSS"
                    # 3. Check Target Hit with Gap detection
                    elif next_open <= pos_target_price:
                        exit_triggered = True
                        exit_price = next_open
                        is_gap = True
                        exit_reason = "TARGET"
                    elif next_low <= pos_target_price:
                        exit_triggered = True
                        exit_price = pos_target_price
                        exit_reason = "TARGET"
                    elif holding_bars >= cfg.max_holding_bars:
                        exit_triggered = True
                        exit_price = next_open
                        exit_reason = "TIME_LIMIT"
                    elif is_session_end:
                        exit_triggered = True
                        exit_price = next_open
                        exit_reason = "SESSION_CLOSE"

                if exit_triggered:
                    # Apply realistic slippage to exit fill
                    fill_exit = CostModelEngine.apply_slippage_to_fill(
                        raw_price=exit_price,
                        direction=pos_direction,
                        is_entry=False,
                        config=cost_cfg,
                    )
                    cost_breakdown = CostModelEngine.calculate_trade_costs(
                        entry_price=pos_entry_price,
                        exit_price=fill_exit,
                        quantity=pos_qty,
                        direction=pos_direction,
                        config=cost_cfg,
                    )

                    if pos_direction == "BUY":
                        gross_pnl = round((fill_exit - pos_entry_price) * pos_qty, 2)
                    else:
                        gross_pnl = round((pos_entry_price - fill_exit) * pos_qty, 2)

                    net_pnl = round(gross_pnl - cost_breakdown.total_statutory_and_brokerage, 2)
                    equity += net_pnl
                    peak_equity = max(peak_equity, equity)
                    dd_pct = round(((peak_equity - equity) / peak_equity) * 100.0, 2) if peak_equity > 0 else 0.0

                    trade_counter += 1
                    exit_time = next_bar["timestamp"]
                    dur_mins = 15.0 * holding_bars  # Approximate minutes

                    trade_obj = BacktestTradeSchema(
                        trade_number=trade_counter,
                        symbol=request.symbol,
                        direction=pos_direction,
                        entry_timestamp=pos_entry_time,
                        entry_price=pos_entry_price,
                        entry_slippage=cost_breakdown.entry_slippage_cost,
                        quantity=pos_qty,
                        entry_reason=pos_entry_reason,
                        exit_timestamp=exit_time,
                        exit_price=fill_exit,
                        exit_slippage=cost_breakdown.exit_slippage_cost,
                        exit_reason=exit_reason,
                        holding_duration_minutes=dur_mins,
                        gross_pnl=gross_pnl,
                        total_transaction_costs=cost_breakdown.total_execution_costs,
                        net_pnl=net_pnl,
                        pnl_percentage=round((net_pnl / (pos_entry_price * pos_qty)) * 100.0, 2),
                        is_winning_trade=net_pnl > 0,
                        is_ambiguous_bar=is_ambiguous,
                        is_gap_exit=is_gap,
                    )
                    trades.append(trade_obj)
                    equity_curve.append(
                        EquityPointSchema(
                            timestamp=exit_time,
                            equity=round(equity, 2),
                            drawdown_pct=dd_pct,
                            trade_number=trade_counter,
                        )
                    )
                    in_position = False
                    continue  # Once exited, do not immediately re-enter on the same bar

            # -------------------------------------------------------------
            # 2. SIGNAL GENERATION (Evaluated strictly on completed curr_bar)
            # -------------------------------------------------------------
            if not in_position:
                signal_dir, reason = cls._evaluate_signal(
                    enriched_slice=enriched_df.iloc[: i + 1],
                    cfg=cfg,
                )

                if signal_dir in ["BUY", "SELL"]:
                    # Order placed at close of bar i -> Fills at Open of bar i + 1
                    next_open = float(next_bar["open"])
                    fill_entry = CostModelEngine.apply_slippage_to_fill(
                        raw_price=next_open,
                        direction=signal_dir,
                        is_entry=True,
                        config=cost_cfg,
                    )

                    allocated_capital = equity * request.position_size_pct
                    lot = max(1, cost_cfg.lot_size)
                    raw_qty = int(allocated_capital // fill_entry) if fill_entry > 0 else 0
                    qty = max(lot, (raw_qty // lot) * lot)

                    in_position = True
                    pos_direction = signal_dir
                    pos_entry_price = fill_entry
                    pos_qty = qty
                    pos_entry_time = next_bar["timestamp"]
                    pos_entry_bar = i + 1
                    pos_entry_reason = reason
                    highest_favorable_price = fill_entry
                    lowest_favorable_price = fill_entry

                    if signal_dir == "BUY":
                        pos_stop_price = round(fill_entry * (1.0 - cfg.stop_loss_pct), 2)
                        pos_target_price = round(fill_entry * (1.0 + cfg.take_profit_pct), 2)
                    else:
                        pos_stop_price = round(fill_entry * (1.0 + cfg.stop_loss_pct), 2)
                        pos_target_price = round(fill_entry * (1.0 - cfg.take_profit_pct), 2)

        # Force-close position if still open at the end of the candle dataset
        if in_position:
            final_bar = df.iloc[-1]
            final_close = float(final_bar["close"])
            holding_bars = n - pos_entry_bar

            fill_exit = CostModelEngine.apply_slippage_to_fill(
                raw_price=final_close,
                direction=pos_direction,
                is_entry=False,
                config=cost_cfg,
            )
            cost_breakdown = CostModelEngine.calculate_trade_costs(
                entry_price=pos_entry_price,
                exit_price=fill_exit,
                quantity=pos_qty,
                direction=pos_direction,
                config=cost_cfg,
            )
            if pos_direction == "BUY":
                gross_pnl = round((fill_exit - pos_entry_price) * pos_qty, 2)
            else:
                gross_pnl = round((pos_entry_price - fill_exit) * pos_qty, 2)

            net_pnl = round(gross_pnl - cost_breakdown.total_statutory_and_brokerage, 2)
            equity += net_pnl
            peak_equity = max(peak_equity, equity)
            dd_pct = round(((peak_equity - equity) / peak_equity) * 100.0, 2) if peak_equity > 0 else 0.0

            trade_counter += 1
            exit_time = final_bar["timestamp"]
            dur_mins = 15.0 * holding_bars

            trade_obj = BacktestTradeSchema(
                trade_number=trade_counter,
                symbol=request.symbol,
                direction=pos_direction,
                entry_timestamp=pos_entry_time,
                entry_price=pos_entry_price,
                entry_slippage=cost_breakdown.entry_slippage_cost,
                quantity=pos_qty,
                entry_reason=pos_entry_reason,
                exit_timestamp=exit_time,
                exit_price=fill_exit,
                exit_slippage=cost_breakdown.exit_slippage_cost,
                exit_reason="DATASET_END",
                holding_duration_minutes=dur_mins,
                gross_pnl=gross_pnl,
                total_transaction_costs=cost_breakdown.total_execution_costs,
                net_pnl=net_pnl,
                pnl_percentage=round((net_pnl / (pos_entry_price * pos_qty)) * 100.0, 2),
                is_winning_trade=net_pnl > 0,
                is_ambiguous_bar=False,
                is_gap_exit=False,
            )
            trades.append(trade_obj)
            equity_curve.append(
                EquityPointSchema(
                    timestamp=exit_time,
                    equity=round(equity, 2),
                    drawdown_pct=dd_pct,
                    trade_number=trade_counter,
                )
            )
            in_position = False

        # Final Close of Run
        final_equity = round(equity, 2)
        net_profit = round(final_equity - request.initial_capital, 2)
        gross_prof = round(sum(t.gross_pnl for t in trades if t.gross_pnl > 0), 2)
        gross_loss = round(abs(sum(t.gross_pnl for t in trades if t.gross_pnl < 0)), 2)
        total_costs = round(sum(t.total_transaction_costs for t in trades), 2)
        ret_pct = round((net_profit / request.initial_capital) * 100.0, 2)

        metrics = cls._calculate_metrics(trades, request.initial_capital, final_equity, df)
        exec_duration = (datetime.now(timezone.utc) - start_exec).total_seconds()

        return BacktestRunResponse(
            run_id=run_id,
            strategy_name=cfg.strategy_name,
            symbol=request.symbol,
            timeframe=request.timeframe,
            start_date=df.iloc[0]["timestamp"],
            end_date=df.iloc[-1]["timestamp"],
            initial_capital=request.initial_capital,
            final_equity=final_equity,
            net_profit=net_profit,
            gross_profit=gross_prof,
            gross_loss=gross_loss,
            total_costs=total_costs,
            return_pct=ret_pct,
            status="COMPLETED",
            execution_time_seconds=round(exec_duration, 2),
            data_provenance=provenance,
            is_simulated=is_simulated,
            cost_model_version=cost_cfg.cost_model_label,
            market_segment=cost_cfg.market_segment,
            bias_config_version="1.0.0",
            metrics=metrics,
            trades_sample=trades,
            equity_curve=equity_curve,
            created_at=start_exec,
        )

    @classmethod
    def _evaluate_signal(
        cls,
        enriched_slice: pd.DataFrame,
        cfg: BacktestStrategyConfig,
    ) -> Tuple[Optional[str], str]:
        """
        Generates trading signal using only historical data available up to current bar.
        Zero future lookahead permitted.
        """
        last = enriched_slice.iloc[-1]
        prev = enriched_slice.iloc[-2] if len(enriched_slice) >= 2 else last

        close = float(last["close"])
        ema9 = last.get("ema_9")
        ema20 = last.get("ema_20")
        rsi14 = last.get("rsi_14", 50.0)
        supertrend = last.get("supertrend_direction", "NEUTRAL")

        # Compute synthetic bias score strictly from available indicator slice
        sub_scores = []
        if pd.notna(ema9) and pd.notna(ema20):
            if ema9 > ema20:
                sub_scores.append(30.0)
            else:
                sub_scores.append(-30.0)

        if pd.notna(rsi14):
            if rsi14 >= 55.0:
                sub_scores.append(25.0)
            elif rsi14 <= 45.0:
                sub_scores.append(-25.0)

        if supertrend == "BULLISH":
            sub_scores.append(25.0)
        elif supertrend == "BEARISH":
            sub_scores.append(-25.0)

        bias_score = sum(sub_scores) if sub_scores else 0.0

        # Long Entry Confirmation
        if bias_score >= cfg.bias_entry_threshold:
            # Multi-timeframe confirmation check (Fast EMA above Slow EMA)
            if cfg.require_mtf_confirmation:
                if pd.notna(ema9) and pd.notna(ema20) and ema9 <= ema20:
                    return None, ""
            return "BUY", f"Bullish Bias Confluence ({bias_score:+.1f})"

        # Short Entry Confirmation
        elif bias_score <= cfg.bias_short_threshold:
            if cfg.require_mtf_confirmation:
                if pd.notna(ema9) and pd.notna(ema20) and ema9 >= ema20:
                    return None, ""
            return "SELL", f"Bearish Bias Confluence ({bias_score:+.1f})"

        return None, ""

    @classmethod
    def _calculate_metrics(
        cls,
        trades: List[BacktestTradeSchema],
        initial_capital: float,
        final_equity: float,
        df: pd.DataFrame,
    ) -> BacktestMetricsSchema:
        """Computes institutional statistical, performance, and risk metrics."""
        total_trades = len(trades)
        if total_trades == 0:
            return BacktestMetricsSchema(
                total_trades=0,
                winning_trades=0,
                losing_trades=0,
                breakeven_trades=0,
                win_rate_pct=0.0,
                gross_profit=0.0,
                gross_loss=0.0,
                net_profit=0.0,
                profit_factor=0.0,
                expectancy=0.0,
                average_trade_pnl=0.0,
                average_winning_trade=0.0,
                average_losing_trade=0.0,
                win_loss_ratio=0.0,
                max_drawdown=0.0,
                max_drawdown_pct=0.0,
                average_drawdown_pct=0.0,
                sharpe_ratio=0.0,
                sortino_ratio=0.0,
                calmar_ratio=0.0,
                max_consecutive_wins=0,
                max_consecutive_losses=0,
                avg_holding_duration_minutes=0.0,
                exposure_pct=0.0,
                benchmark_symbol="NIFTY 50",
                benchmark_return_pct=0.0,
                alpha_pct=0.0,
            )

        wins = [t for t in trades if t.net_pnl > 0]
        losses = [t for t in trades if t.net_pnl < 0]
        breakevens = [t for t in trades if t.net_pnl == 0]

        win_count = len(wins)
        loss_count = len(losses)
        win_rate = round((win_count / total_trades) * 100.0, 1)

        gross_profit = sum(t.gross_pnl for t in wins)
        gross_loss = abs(sum(t.gross_pnl for t in losses))
        net_profit = sum(t.net_pnl for t in trades)

        profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else (99.0 if gross_profit > 0 else 0.0)
        avg_trade = round(net_profit / total_trades, 2)
        avg_win = round(sum(t.net_pnl for t in wins) / win_count, 2) if win_count > 0 else 0.0
        avg_loss = round(abs(sum(t.net_pnl for t in losses)) / loss_count, 2) if loss_count > 0 else 0.0
        win_loss_ratio = round(avg_win / avg_loss, 2) if avg_loss > 0 else 0.0

        # Mathematical Expectancy = (Win% * Avg Win) - (Loss% * Avg Loss)
        win_prob = win_count / total_trades
        loss_prob = loss_count / total_trades
        expectancy = round((win_prob * avg_win) - (loss_prob * avg_loss), 2)

        # Max Drawdown calculation across trade equity curve
        peak = initial_capital
        eq = initial_capital
        max_dd = 0.0
        max_dd_pct = 0.0
        dd_pcts = []

        cur_wins = 0
        cur_losses = 0
        max_consec_wins = 0
        max_consec_losses = 0

        for t in trades:
            eq += t.net_pnl
            if eq > peak:
                peak = eq
            dd = peak - eq
            dd_pct = (dd / peak) * 100.0 if peak > 0 else 0.0
            dd_pcts.append(dd_pct)
            if dd > max_dd:
                max_dd = dd
                max_dd_pct = dd_pct

            if t.net_pnl > 0:
                cur_wins += 1
                cur_losses = 0
                max_consec_wins = max(max_consec_wins, cur_wins)
            elif t.net_pnl < 0:
                cur_losses += 1
                cur_wins = 0
                max_consec_losses = max(max_consec_losses, cur_losses)

        avg_dd_pct = round(sum(dd_pcts) / len(dd_pcts), 2) if dd_pcts else 0.0

        # Sharpe & Sortino (using per-trade return percentages)
        returns = [t.pnl_percentage / 100.0 for t in trades]
        mean_ret = np.mean(returns) if returns else 0.0
        std_ret = np.std(returns) if len(returns) > 1 else 0.0

        downside_returns = [r for r in returns if r < 0]
        downside_std = np.std(downside_returns) if len(downside_returns) > 1 else 0.0

        # Annualization factor for intraday (~252 trading days, ~20 trades/day avg)
        ann_factor = math.sqrt(252)
        sharpe = round(float((mean_ret / std_ret) * ann_factor), 2) if std_ret > 0 else 0.0
        sortino = round(float((mean_ret / downside_std) * ann_factor), 2) if downside_std > 0 else 0.0

        ret_pct = (net_profit / initial_capital) * 100.0
        calmar = round(ret_pct / max_dd_pct, 2) if max_dd_pct > 0 else 0.0

        avg_holding = round(sum(t.holding_duration_minutes for t in trades) / total_trades, 1)

        # Benchmark Comparison: Buy & Hold return across the entire candle series
        first_close = float(df.iloc[0]["close"])
        last_close = float(df.iloc[-1]["close"])
        bmark_ret = round(((last_close - first_close) / first_close) * 100.0, 2)
        alpha = round(ret_pct - bmark_ret, 2)

        return BacktestMetricsSchema(
            total_trades=total_trades,
            winning_trades=win_count,
            losing_trades=loss_count,
            breakeven_trades=len(breakevens),
            win_rate_pct=win_rate,
            gross_profit=round(gross_profit, 2),
            gross_loss=round(gross_loss, 2),
            net_profit=round(net_profit, 2),
            profit_factor=profit_factor,
            expectancy=expectancy,
            average_trade_pnl=avg_trade,
            average_winning_trade=avg_win,
            average_losing_trade=avg_loss,
            win_loss_ratio=win_loss_ratio,
            max_drawdown=round(max_dd, 2),
            max_drawdown_pct=round(max_dd_pct, 2),
            average_drawdown_pct=avg_dd_pct,
            sharpe_ratio=sharpe,
            sortino_ratio=sortino,
            calmar_ratio=calmar,
            max_consecutive_wins=max_consec_wins,
            max_consecutive_losses=max_consec_losses,
            avg_holding_duration_minutes=avg_holding,
            exposure_pct=round(min(100.0, (total_trades * avg_holding) / (len(df) * 15.0) * 100.0), 1),
            benchmark_symbol="NIFTY 50",
            benchmark_return_pct=bmark_ret,
            alpha_pct=alpha,
        )
