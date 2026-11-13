"""
Strategy Performance & Comparison Analytics Service (Phase 11: Performance Analytics).
Calculates institutional-grade performance metrics:
- Win Rate, Profit Factor, Mathematical Expectancy
- Gross / Net P&L after statutory ESTIMATED_NSE_v2 costs
- Equity curve and Maximum Drawdown (points & percentage)
- Sharpe Ratio and Sortino Ratio (annualized)
- Trade duration & regime breakdowns
- Strict Statistical Sample Size Guardrail (N < 15 flagged as INSUFFICIENT_SAMPLE)
- Multi-strategy side-by-side comparison under identical cost assumptions
- Daily Portfolio Snapshot accounting (Capital, margin, drawdown)
"""

import math
import json
import uuid
from datetime import datetime, timezone, date
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from backend.app.core.logging import app_logger
from backend.app.models.paper_trading import (
    SimulatedTrade,
    SimulatedPosition,
    SimulatedOrder,
    PortfolioSnapshot,
    StrategyPerformanceSnapshot,
    Strategy,
)
from backend.app.models.risk import RiskProfile
from backend.app.schemas.paper_trading import (
    StrategyPerformanceResponse,
    StrategyComparisonResponse,
    PortfolioSnapshotResponse,
)


class PaperTradingAnalyticsService:
    """Computes strategy performance telemetry, portfolio snapshots, and comparison matrices."""

    MIN_SAMPLE_SIZE = 15  # Strict statistical validity threshold

    @classmethod
    def calculate_strategy_performance(
        cls,
        db: Session,
        strategy_id: str,
        as_of_date: Optional[str] = None,
    ) -> StrategyPerformanceResponse:
        """Computes comprehensive performance metrics for a specific strategy."""
        date_str = as_of_date or date.today().isoformat()
        trades = (
            db.query(SimulatedTrade)
            .filter(SimulatedTrade.strategy_id == strategy_id)
            .order_by(SimulatedTrade.exit_time)
            .all()
        )

        total_trades = len(trades)
        if total_trades == 0:
            return StrategyPerformanceResponse(
                strategy_id=strategy_id,
                as_of_date=date_str,
                total_trades=0,
                winning_trades=0,
                losing_trades=0,
                scratch_trades=0,
                win_rate=0.0,
                profit_factor=0.0,
                expectancy=0.0,
                gross_profit=0.0,
                gross_loss=0.0,
                net_pnl=0.0,
                total_costs=0.0,
                max_drawdown=0.0,
                max_drawdown_pct=0.0,
                sharpe_ratio=0.0,
                sortino_ratio=0.0,
                avg_trade_pnl=0.0,
                avg_holding_time_minutes=0.0,
                is_sample_sufficient=False,
                sample_warning=f"INSUFFICIENT_SAMPLE: 0 closed trades. Minimum {cls.MIN_SAMPLE_SIZE} trades required for statistical significance.",
                regime_breakdown={},
            )

        winning_trades = [t for t in trades if t.net_pnl > 0]
        losing_trades = [t for t in trades if t.net_pnl < 0]
        scratch_trades = [t for t in trades if t.net_pnl == 0]

        n_win = len(winning_trades)
        n_loss = len(losing_trades)
        n_scratch = len(scratch_trades)

        win_rate = round((n_win / total_trades) * 100.0, 2)
        gross_profit = round(sum(t.gross_pnl for t in winning_trades), 2)
        gross_loss = round(sum(abs(t.gross_pnl) for t in losing_trades), 2)
        total_costs = round(sum(t.total_costs for t in trades), 2)
        net_pnl = round(sum(t.net_pnl for t in trades), 2)

        profit_factor = round((gross_profit / gross_loss), 2) if gross_loss > 0 else (99.0 if gross_profit > 0 else 0.0)
        expectancy = round(net_pnl / total_trades, 2)
        avg_trade_pnl = expectancy
        avg_holding_time = round(sum(t.duration_seconds for t in trades) / (total_trades * 60.0), 1)

        # Equity Curve & Maximum Drawdown
        cum_pnl = 0.0
        peak = 0.0
        max_dd = 0.0
        returns: List[float] = []

        for t in trades:
            cum_pnl += t.net_pnl
            if cum_pnl > peak:
                peak = cum_pnl
            dd = peak - cum_pnl
            if dd > max_dd:
                max_dd = dd
            returns.append(t.return_pct / 100.0)

        profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()
        base_capital = profile.simulated_capital if profile else 1000000.0
        max_dd_pct = round((max_dd / base_capital) * 100.0, 2)

        # Sharpe & Sortino Ratios (Annualized assuming ~250 trading sessions)
        sharpe = 0.0
        sortino = 0.0
        if len(returns) > 1:
            mean_ret = sum(returns) / len(returns)
            variance = sum((r - mean_ret) ** 2 for r in returns) / (len(returns) - 1)
            std_dev = math.sqrt(variance) if variance > 0 else 0.0
            if std_dev > 0:
                sharpe = round((mean_ret / std_dev) * math.sqrt(250), 2)

            downside_returns = [r for r in returns if r < 0]
            if downside_returns:
                downside_var = sum(r ** 2 for r in downside_returns) / len(downside_returns)
                downside_std = math.sqrt(downside_var) if downside_var > 0 else 0.0
                if downside_std > 0:
                    sortino = round((mean_ret / downside_std) * math.sqrt(250), 2)

        # Statistical sample size disclosure
        is_sufficient = total_trades >= cls.MIN_SAMPLE_SIZE
        warning = None
        if not is_sufficient:
            warning = f"INSUFFICIENT_SAMPLE: Strategy has only {total_trades} trades. At least {cls.MIN_SAMPLE_SIZE} trades required for statistically meaningful performance inferences."

        # Regime breakdown
        regime_breakdown: Dict[str, Any] = {}
        for t in trades:
            reg = t.market_regime or "INTRADAY"
            if reg not in regime_breakdown:
                regime_breakdown[reg] = {"trades": 0, "net_pnl": 0.0, "wins": 0}
            regime_breakdown[reg]["trades"] += 1
            regime_breakdown[reg]["net_pnl"] = round(regime_breakdown[reg]["net_pnl"] + t.net_pnl, 2)
            if t.net_pnl > 0:
                regime_breakdown[reg]["wins"] += 1

        # Upsert StrategyPerformanceSnapshot
        perf_snap = (
            db.query(StrategyPerformanceSnapshot)
            .filter(
                StrategyPerformanceSnapshot.strategy_id == strategy_id,
                StrategyPerformanceSnapshot.as_of_date == date_str,
            )
            .first()
        )
        now = datetime.now(timezone.utc)
        if not perf_snap:
            perf_snap = StrategyPerformanceSnapshot(
                strategy_id=strategy_id,
                as_of_date=date_str,
                total_trades=total_trades,
                winning_trades=n_win,
                losing_trades=n_loss,
                scratch_trades=n_scratch,
                win_rate=win_rate,
                profit_factor=profit_factor,
                expectancy=expectancy,
                gross_profit=gross_profit,
                gross_loss=gross_loss,
                net_pnl=net_pnl,
                total_costs=total_costs,
                max_drawdown=max_dd,
                max_drawdown_pct=max_dd_pct,
                sharpe_ratio=sharpe,
                sortino_ratio=sortino,
                avg_trade_pnl=avg_trade_pnl,
                avg_holding_time_minutes=avg_holding_time,
                is_sample_sufficient=is_sufficient,
                regime_breakdown_json=json.dumps(regime_breakdown),
                updated_at=now,
            )
            db.add(perf_snap)
        else:
            perf_snap.total_trades = total_trades
            perf_snap.winning_trades = n_win
            perf_snap.losing_trades = n_loss
            perf_snap.scratch_trades = n_scratch
            perf_snap.win_rate = win_rate
            perf_snap.profit_factor = profit_factor
            perf_snap.expectancy = expectancy
            perf_snap.gross_profit = gross_profit
            perf_snap.gross_loss = gross_loss
            perf_snap.net_pnl = net_pnl
            perf_snap.total_costs = total_costs
            perf_snap.max_drawdown = max_dd
            perf_snap.max_drawdown_pct = max_dd_pct
            perf_snap.sharpe_ratio = sharpe
            perf_snap.sortino_ratio = sortino
            perf_snap.avg_trade_pnl = avg_trade_pnl
            perf_snap.avg_holding_time_minutes = avg_holding_time
            perf_snap.is_sample_sufficient = is_sufficient
            perf_snap.regime_breakdown_json = json.dumps(regime_breakdown)
            perf_snap.updated_at = now

        db.commit()

        return StrategyPerformanceResponse(
            strategy_id=strategy_id,
            as_of_date=date_str,
            total_trades=total_trades,
            winning_trades=n_win,
            losing_trades=n_loss,
            scratch_trades=n_scratch,
            win_rate=win_rate,
            profit_factor=profit_factor,
            expectancy=expectancy,
            gross_profit=gross_profit,
            gross_loss=gross_loss,
            net_pnl=net_pnl,
            total_costs=total_costs,
            max_drawdown=max_dd,
            max_drawdown_pct=max_dd_pct,
            sharpe_ratio=sharpe,
            sortino_ratio=sortino,
            avg_trade_pnl=avg_trade_pnl,
            avg_holding_time_minutes=avg_holding_time,
            is_sample_sufficient=is_sufficient,
            sample_warning=warning,
            regime_breakdown=regime_breakdown,
        )

    @classmethod
    def compare_strategies(
        cls, db: Session, strategy_ids: List[str]
    ) -> StrategyComparisonResponse:
        """Contrasts multiple strategies side-by-side under identical cost assumptions."""
        now = datetime.now(timezone.utc)
        today_str = date.today().isoformat()

        metrics_list: List[StrategyPerformanceResponse] = []
        for sid in strategy_ids:
            perf = cls.calculate_strategy_performance(db, strategy_id=sid, as_of_date=today_str)
            metrics_list.append(perf)

        best_pnl = max(metrics_list, key=lambda x: x.net_pnl).strategy_id if metrics_list else None
        best_sharpe = max(metrics_list, key=lambda x: x.sharpe_ratio).strategy_id if metrics_list else None
        best_win = max(metrics_list, key=lambda x: x.win_rate).strategy_id if metrics_list else None

        return StrategyComparisonResponse(
            comparison_timestamp=now,
            strategies=metrics_list,
            best_by_net_pnl=best_pnl,
            best_by_sharpe=best_sharpe,
            best_by_win_rate=best_win,
            cost_model="ESTIMATED_NSE_v2",
            disclaimer=(
                "Simulated paper performance under ESTIMATED_NSE_v2 cost assumptions. "
                "Strictly segregated from historical backtesting and live broker executions. "
                "Sample sizes under 15 trades are flagged as INSUFFICIENT_SAMPLE."
            ),
        )

    @classmethod
    def get_portfolio_snapshot(cls, db: Session) -> PortfolioSnapshotResponse:
        """Generates or retrieves latest portfolio overview snapshot."""
        now = datetime.now(timezone.utc)
        today_str = date.today().isoformat()

        profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()
        base_capital = profile.simulated_capital if profile else 1000000.0

        # Query Open Positions
        open_positions = db.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN").all()
        unrealized_pnl = round(sum(p.unrealized_pnl for p in open_positions), 2)
        allocated_margin = round(sum(p.average_entry_price * p.quantity for p in open_positions), 2)
        available_margin = max(0.0, round(base_capital - allocated_margin + unrealized_pnl, 2))

        # Query Closed Trades Today
        today_start = datetime.combine(date.today(), datetime.min.time(), tzinfo=timezone.utc)
        trades_today = db.query(SimulatedTrade).filter(SimulatedTrade.exit_time >= today_start).all()
        realized_pnl = round(sum(t.net_pnl for t in trades_today), 2)

        # Daily loss % and Drawdown %
        total_pnl = realized_pnl + unrealized_pnl
        daily_loss_pct = round(abs(min(0.0, total_pnl)) / base_capital * 100.0, 2)
        drawdown_pct = daily_loss_pct

        open_orders_count = (
            db.query(SimulatedOrder)
            .filter(SimulatedOrder.status.in_(["OPEN", "PENDING"]))
            .count()
        )

        snap_uid = f"psnap_{uuid.uuid4().hex[:12]}"
        snap = PortfolioSnapshot(
            snapshot_id=snap_uid,
            session_date=today_str,
            total_capital=base_capital,
            available_margin=available_margin,
            allocated_margin=allocated_margin,
            unrealized_pnl=unrealized_pnl,
            realized_pnl=realized_pnl,
            daily_loss_pct=daily_loss_pct,
            drawdown_pct=drawdown_pct,
            open_positions_count=len(open_positions),
            open_orders_count=open_orders_count,
            total_trades_today=len(trades_today),
            is_simulated=True,
            timestamp=now,
        )
        db.add(snap)
        db.commit()
        db.refresh(snap)

        return PortfolioSnapshotResponse(
            id=snap.id,
            snapshot_id=snap.snapshot_id,
            session_date=snap.session_date,
            total_capital=snap.total_capital,
            available_margin=snap.available_margin,
            allocated_margin=snap.allocated_margin,
            unrealized_pnl=snap.unrealized_pnl,
            realized_pnl=snap.realized_pnl,
            daily_loss_pct=snap.daily_loss_pct,
            drawdown_pct=snap.drawdown_pct,
            open_positions_count=snap.open_positions_count,
            open_orders_count=snap.open_orders_count,
            total_trades_today=snap.total_trades_today,
            is_simulated=snap.is_simulated,
            timestamp=snap.timestamp,
        )
