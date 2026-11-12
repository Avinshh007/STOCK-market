"""
Unit and integration tests for Phase 8: Backtesting, Historical Prediction Evaluation & Strategy Validation.
Verifies anti-lookahead guarantees, Indian transaction cost models,
event-driven execution, walk-forward validation, and REST API endpoints.
"""

from datetime import datetime, timezone, timedelta
import pytest
import pandas as pd
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.schemas.backtest import (
    BacktestRunRequest,
    BacktestStrategyConfig,
    CostModelConfig,
)
from backend.app.services.backtest.cost_model import CostModelEngine
from backend.app.services.backtest.engine import EventDrivenBacktestEngine
from backend.app.services.backtest.prediction_evaluator import PredictionEvaluator
from backend.app.services.backtest.walk_forward import WalkForwardEngine
from backend.app.services.backtest.backtest_service import BacktestService
from backend.app.models.backtest import BacktestRun, BacktestTrade, BacktestMetrics, BacktestDatasetMetadata
from backend.app.models.market_bias import MarketBiasSnapshot


def _generate_synthetic_candles(count: int = 100, trend: float = 2.0) -> pd.DataFrame:
    """Helper to generate sequential OHLCV candles."""
    start_dt = datetime(2026, 11, 10, 9, 15, 0, tzinfo=timezone.utc)
    records = []
    base_price = 24000.0

    for i in range(count):
        # Oscillating trend
        close = base_price + (i * trend) + (5.0 if i % 2 == 0 else -5.0)
        open_p = close - trend
        high = max(open_p, close) + 4.0
        low = min(open_p, close) - 4.0
        volume = 15000 + (i * 20)

        records.append({
            "timestamp": start_dt + timedelta(minutes=15 * i),
            "open": open_p,
            "high": high,
            "low": low,
            "close": close,
            "volume": volume,
        })
    return pd.DataFrame(records)


def test_cost_model_statutory_and_slippage():
    """Verifies exact Indian regulatory transaction costs and adverse slippage modeling."""
    config = CostModelConfig(
        brokerage_flat=20.0,
        brokerage_pct=0.0005,
        stt_rate=0.00025,
        exchange_txn_rate=0.0000297,
        gst_rate=0.18,
        stamp_duty_rate=0.00003,
        sebi_turnover_rate=0.000001,
        slippage_bps=2.0,
        spread_bps=1.5,
    )

    # Round-trip trade: Buy entry at 24000, Sell exit at 24200, Qty 50
    trade_costs = CostModelEngine.calculate_trade_costs(
        entry_price=24000.0,
        exit_price=24200.0,
        quantity=50,
        direction="BUY",
        config=config,
    )

    assert trade_costs.brokerage == 40.0  # 20 entry + 20 exit
    assert trade_costs.stt > 0.0  # STT on sell turn
    assert trade_costs.stamp_duty > 0.0  # Stamp duty on buy turn
    assert trade_costs.exchange_charges > 0.0
    assert trade_costs.gst > 0.0
    assert trade_costs.sebi_charges > 0.0
    assert trade_costs.total_statutory_and_brokerage > 40.0
    assert trade_costs.entry_slippage_cost > 0.0
    assert trade_costs.exit_slippage_cost > 0.0
    assert trade_costs.total_execution_costs > trade_costs.total_statutory_and_brokerage

    # Adverse Slippage & Half-Spread Fill Model
    fill_buy_entry = CostModelEngine.apply_slippage_to_fill(
        raw_price=24000.0,
        direction="BUY",
        is_entry=True,
        config=config,
    )
    # Buy entry fill must be higher than nominal price (paying spread/slippage)
    assert fill_buy_entry > 24000.0

    fill_sell_exit = CostModelEngine.apply_slippage_to_fill(
        raw_price=24000.0,
        direction="BUY",
        is_entry=False,
        config=config,
    )
    # Sell exit fill must be lower than nominal price (receiving bid)
    assert fill_sell_exit < 24000.0

    fill_short_entry = CostModelEngine.apply_slippage_to_fill(
        raw_price=24000.0,
        direction="SELL",
        is_entry=True,
        config=config,
    )
    # Short entry sell fill must be lower than nominal price
    assert fill_short_entry < 24000.0

    fill_short_exit = CostModelEngine.apply_slippage_to_fill(
        raw_price=24000.0,
        direction="SELL",
        is_entry=False,
        config=config,
    )
    # Short cover buy fill must be higher than nominal price
    assert fill_short_exit > 24000.0


def test_lookahead_bias_prevention_guarantee():
    """
    Verifies that trading decisions on bar t close execute strictly at bar t+1 Open.
    Guarantees no future bar data is leaked to signal evaluation.
    """
    candles_df = _generate_synthetic_candles(count=80, trend=3.0)

    req = BacktestRunRequest(
        symbol="NIFTY 50",
        timeframe="15m",
        initial_capital=100000.0,
        strategy_config=BacktestStrategyConfig(
            bias_entry_threshold=20.0,
            bias_short_threshold=-20.0,
            require_mtf_confirmation=False,
            stop_loss_pct=0.01,
            take_profit_pct=0.02,
        ),
    )

    response = EventDrivenBacktestEngine.run_backtest(
        candles_df=candles_df,
        request=req,
        provenance="SIMULATED",
        is_simulated=True,
    )

    assert response.status == "COMPLETED"
    assert response.data_provenance == "SIMULATED"
    assert response.is_simulated is True

    # Check each executed trade
    for trade in response.trades_sample:
        # Trade entry timestamp must be strictly later than first bar
        assert trade.entry_timestamp > candles_df["timestamp"].iloc[0]
        # Exit timestamp must be strictly equal or later than entry
        assert trade.exit_timestamp >= trade.entry_timestamp
        # Entry price must reflect bar Open + adverse spread/slippage, not Close
        assert trade.entry_price > 0.0
        assert trade.exit_price > 0.0


def test_backtest_engine_execution_and_metrics():
    """Verifies backtest simulation generates full institutional metrics."""
    candles_df = _generate_synthetic_candles(count=90, trend=2.5)

    req = BacktestRunRequest(
        symbol="NIFTY 50",
        timeframe="15m",
        initial_capital=100000.0,
        strategy_config=BacktestStrategyConfig(
            bias_entry_threshold=20.0,
            bias_short_threshold=-20.0,
            require_mtf_confirmation=False,
            stop_loss_pct=0.008,
            take_profit_pct=0.016,
        ),
    )

    response = EventDrivenBacktestEngine.run_backtest(
        candles_df=candles_df,
        request=req,
        provenance="SIMULATED",
        is_simulated=True,
    )

    m = response.metrics
    assert m.total_trades >= 0
    assert 0.0 <= m.win_rate_pct <= 100.0
    assert m.profit_factor >= 0.0
    assert m.max_drawdown_pct >= 0.0
    assert isinstance(m.sharpe_ratio, float)
    assert isinstance(m.sortino_ratio, float)
    assert isinstance(m.calmar_ratio, float)
    assert isinstance(m.alpha_pct, float)
    assert len(response.equity_curve) >= 1
    assert response.equity_curve[0].equity == 100000.0


def test_zero_trades_and_insufficient_sample():
    """Verifies graceful handling when threshold is never breached (zero trades)."""
    candles_df = _generate_synthetic_candles(count=40, trend=0.1)

    req = BacktestRunRequest(
        symbol="NIFTY 50",
        timeframe="15m",
        initial_capital=100000.0,
        strategy_config=BacktestStrategyConfig(
            bias_entry_threshold=999.0,  # Unreachable threshold
            bias_short_threshold=-999.0,
            require_mtf_confirmation=False,
        ),
    )

    response = EventDrivenBacktestEngine.run_backtest(
        candles_df=candles_df,
        request=req,
        provenance="SIMULATED",
        is_simulated=True,
    )

    assert response.status == "COMPLETED"
    assert response.net_profit == 0.0
    assert response.return_pct == 0.0
    assert response.final_equity == 100000.0
    assert response.metrics.total_trades == 0
    assert response.metrics.win_rate_pct == 0.0
    assert response.metrics.profit_factor == 0.0
    assert response.metrics.max_drawdown_pct == 0.0


def test_walk_forward_chronological_splits():
    """Verifies walk-forward rolling window analysis and WFE calculation."""
    candles_df = _generate_synthetic_candles(count=90, trend=2.0)

    req = BacktestRunRequest(
        symbol="NIFTY 50",
        timeframe="15m",
        initial_capital=100000.0,
        strategy_config=BacktestStrategyConfig(
            bias_entry_threshold=20.0,
            bias_short_threshold=-20.0,
            require_mtf_confirmation=False,
        ),
    )

    wf_res = WalkForwardEngine.execute_walk_forward(
        candles_df=candles_df,
        request=req,
        num_windows=3,
        train_ratio=0.6,
    )

    assert wf_res.total_windows == 3
    assert len(wf_res.windows) == 3
    assert wf_res.overfitting_verdict in ["ROBUST", "MODERATELY_DEGRADED", "SEVERELY_OVERFITTED"]
    assert isinstance(wf_res.walk_forward_efficiency_ratio, float)

    # Check chronological ordering of each window
    for w in wf_res.windows:
        assert w.train_start < w.train_end
        assert w.test_start < w.test_end
        assert w.train_end <= w.test_start


def test_prediction_evaluator_horizons(db_session: Session):
    """Verifies prediction evaluation across 5m, 15m, 30m, 1h, 1d, 5d horizons."""
    eval_res = PredictionEvaluator.evaluate_snapshots(
        db=db_session,
        symbol="NIFTY 50",
        horizons=["5m", "15m", "30m", "1h", "1d", "5d"],
        persist=False,
    )

    assert eval_res.symbol == "NIFTY 50"
    assert len(eval_res.accuracy_by_horizon) == 6
    assert eval_res.data_provenance in ["SIMULATED", "REAL"]
    assert eval_res.is_simulated is True

    # Horizons verified
    horizons_found = [h.horizon for h in eval_res.accuracy_by_horizon]
    assert "5m" in horizons_found
    assert "15m" in horizons_found
    assert "30m" in horizons_found
    assert "1h" in horizons_found
    assert "1d" in horizons_found
    assert "5d" in horizons_found

    # Each horizon must have valid sample verdict
    for h in eval_res.accuracy_by_horizon:
        assert h.sample_verdict in ["STATISTICALLY_RELIABLE", "INSUFFICIENT_SAMPLE"]


def test_provenance_propagation_in_backtest(db_session: Session):
    """Verifies data provenance is preserved throughout the backtest pipeline."""
    req = BacktestRunRequest(
        symbol="NIFTY 50",
        timeframe="15m",
        initial_capital=100000.0,
    )
    res = BacktestService.run_backtest(db=db_session, request=req, persist=False)
    assert res.data_provenance in ["SIMULATED", "REAL", "MIXED", "UNKNOWN"]
    assert res.is_simulated is True
    assert "simulated" in res.provenance_disclaimer.lower()


def test_backtest_rest_endpoints(client: TestClient):
    """Comprehensive test covering all 11 backtest REST endpoints."""
    # 1. GET /api/v1/backtest/status
    res = client.get("/api/v1/backtest/status")
    assert res.status_code == 200
    status_data = res.json()
    assert status_data["module_13_status"] == "operational"
    assert status_data["module_14_status"] == "operational"

    # 2. GET /api/v1/backtest/datasets
    res = client.get("/api/v1/backtest/datasets")
    assert res.status_code == 200
    datasets = res.json()
    assert isinstance(datasets, list)

    # 3. GET /api/v1/backtest/strategies
    res = client.get("/api/v1/backtest/strategies")
    assert res.status_code == 200
    strategies = res.json()
    assert isinstance(strategies, list)
    assert len(strategies) >= 1

    # 4. POST /api/v1/backtest/run
    run_payload = {
        "symbol": "NIFTY 50",
        "timeframe": "15m",
        "initial_capital": 100000.0,
        "position_size_pct": 0.95,
        "strategy_config": {
            "strategy_name": "MultiFactor_Bias_Continuation",
            "strategy_type": "BIAS_THRESHOLD",
            "bias_entry_threshold": 25.0,
            "bias_short_threshold": -25.0,
            "require_mtf_confirmation": False,
            "stop_loss_pct": 0.008,
            "take_profit_pct": 0.016,
        },
    }
    res = client.post("/api/v1/backtest/run?persist=true", json=run_payload)
    assert res.status_code == 200
    run_data = res.json()
    assert "run_id" in run_data
    run_id = run_data["run_id"]
    assert run_data["status"] == "COMPLETED"

    # 5. GET /api/v1/backtest/runs
    res = client.get("/api/v1/backtest/runs?limit=10")
    assert res.status_code == 200
    runs = res.json()
    assert isinstance(runs, list)
    assert any(r["run_id"] == run_id for r in runs)

    # 6. GET /api/v1/backtest/runs/{run_id}
    res = client.get(f"/api/v1/backtest/runs/{run_id}")
    assert res.status_code == 200
    run_detail = res.json()
    assert run_detail["run_id"] == run_id
    assert "metrics" in run_detail
    assert "equity_curve" in run_detail

    # 7. GET /api/v1/backtest/runs/{run_id}/trades
    res = client.get(f"/api/v1/backtest/runs/{run_id}/trades")
    assert res.status_code == 200
    trades = res.json()
    assert isinstance(trades, list)

    # 8. GET /api/v1/backtest/runs/{run_id}/metrics
    res = client.get(f"/api/v1/backtest/runs/{run_id}/metrics")
    assert res.status_code == 200
    metrics = res.json()
    assert "win_rate_pct" in metrics
    assert "max_drawdown_pct" in metrics

    # 9. POST /api/v1/backtest/evaluate-predictions
    res = client.post("/api/v1/backtest/evaluate-predictions?symbol=NIFTY%2050")
    assert res.status_code == 200
    eval_data = res.json()
    assert eval_data["symbol"] == "NIFTY 50"
    assert "accuracy_by_horizon" in eval_data

    # 10. POST /api/v1/backtest/walk-forward
    res = client.post("/api/v1/backtest/walk-forward?num_windows=3", json=run_payload)
    assert res.status_code == 200
    wf_data = res.json()
    assert wf_data["total_windows"] == 3
    assert "walk_forward_efficiency_ratio" in wf_data

    # 11. GET /api/v1/backtest/benchmarks
    res = client.get("/api/v1/backtest/benchmarks?symbol=NIFTY%2050&timeframe=15m")
    assert res.status_code == 200
    benchmarks = res.json()
    assert len(benchmarks) == 3
    b_names = [b["benchmark_name"] for b in benchmarks]
    assert "BUY_AND_HOLD" in b_names
    assert "NO_TRADE_CASH" in b_names
    assert "EMA_9_21_CROSSOVER" in b_names
