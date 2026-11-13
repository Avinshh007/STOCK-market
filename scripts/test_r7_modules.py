"""
Automated Verification Suite for Milestone R7:
- Strategy Backtesting & Walk-Forward Validation (Modules 13 & 14)
- Opportunity Alerting & Alert Lifecycle (Module 15)
- Independent Risk Management & Guardrails (Module 16)
- Emergency Safety Controls & Kill Switch (Module 16)
"""

import sys
from pathlib import Path

# Add project root to path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import json
import urllib.request
import urllib.parse
from datetime import datetime

BASE_URL = "http://127.0.0.1:8000/api/v1"


def get_admin_token() -> str:
    url = f"{BASE_URL}/auth/operator/login"
    data = json.dumps({"username": "admin", "password": "MarketAnalyzerAdmin2026!"}).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        assert resp.status == 200, "Admin login failed"
        token = json.loads(resp.read().decode())["token"]
        return token


def api_get(path: str, params: dict = None, token: str = None) -> dict:
    url = f"{BASE_URL}{path}"
    if params:
        url += f"?{urllib.parse.urlencode(params)}"
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=15) as resp:
        assert resp.status == 200, f"Expected 200 from {url}, got {resp.status}"
        return json.loads(resp.read().decode())


def api_post(path: str, payload: dict = None, token: str = None) -> dict:
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload or {}).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=15) as resp:
        assert resp.status == 200, f"Expected 200 from {url}, got {resp.status}"
        return json.loads(resp.read().decode())


def api_put(path: str, payload: dict = None, token: str = None) -> dict:
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload or {}).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method="PUT")
    with urllib.request.urlopen(req, timeout=15) as resp:
        assert resp.status == 200, f"Expected 200 from {url}, got {resp.status}"
        return json.loads(resp.read().decode())


def test_backtesting_engine():
    print("=== TEST 1: Backtesting Engine & Strategy Validation ===")

    # 1. Backtest Telemetry & Datasets
    status_resp = api_get("/backtest/status")
    print(f"  [✓] /backtest/status: Module 13={status_resp.get('module_13_status')}, Datasets={status_resp.get('total_available_datasets')}, Runs={status_resp.get('total_backtest_runs')}")
    assert status_resp.get("module_13_status") == "operational"

    datasets = api_get("/backtest/datasets")
    print(f"  [✓] /backtest/datasets: Retrieved {len(datasets)} historical datasets")
    assert len(datasets) > 0, "Expected at least 1 validated historical dataset"

    # 2. Strategy Templates
    strategies = api_get("/backtest/strategies")
    print(f"  [✓] /backtest/strategies: Retrieved {len(strategies)} registered strategies")
    assert len(strategies) >= 3, "Expected at least 3 strategy templates"

    # 3. Backtest Runs List & Detail
    runs = api_get("/backtest/runs", {"limit": 10})
    print(f"  [✓] /backtest/runs: Retrieved {len(runs)} historical runs")
    assert len(runs) > 0, "Expected at least 1 historical backtest run"

    first_run_id = runs[0]["run_id"]
    run_detail = api_get(f"/backtest/runs/{first_run_id}")
    print(f"  [✓] /backtest/runs/{first_run_id}: Final Equity=₹{run_detail.get('final_equity')}, Return={run_detail.get('return_pct')}%, Trades={len(run_detail.get('trades_sample', []))}")
    assert "metrics" in run_detail and "equity_curve" in run_detail
    assert run_detail.get("is_simulated") is True

    # 4. Trigger Event-Driven Backtest Run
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
            "min_conviction": 0.60,
            "require_mtf_confirmation": True,
            "options_context_filter": True,
            "stop_loss_pct": 0.008,
            "take_profit_pct": 0.016,
            "use_trailing_stop": False,
            "trailing_stop_pct": 0.005,
            "max_holding_bars": 30,
            "session_close_exit": True
        }
    }
    fresh_run = api_post("/backtest/run", run_payload)
    print(f"  [✓] POST /backtest/run: Executed Run ID={fresh_run.get('run_id')}, Return={fresh_run.get('return_pct')}%, Execution Time={fresh_run.get('execution_time_seconds')}s")
    assert fresh_run.get("status") == "COMPLETED"
    assert fresh_run.get("final_equity") > 0

    # 5. Out-of-Sample Walk-Forward Validation
    wf_payload = {
        "symbol": "NIFTY 50",
        "timeframe": "15m",
        "initial_capital": 100000.0,
        "position_size_pct": 0.95
    }
    wf_resp = api_post("/backtest/walk-forward?num_windows=3", wf_payload)
    print(f"  [✓] POST /backtest/walk-forward: Total Windows={wf_resp.get('total_windows')}, Verdict={wf_resp.get('overfitting_verdict')}")
    assert len(wf_resp.get("windows", [])) == 3

    # 6. Empirical Prediction Evaluation
    pred_resp = api_post("/backtest/evaluate-predictions?symbol=NIFTY%2050")
    print(f"  [✓] POST /backtest/evaluate-predictions: Evaluated Snapshots={pred_resp.get('unique_snapshots_evaluated')}, Accuracy={pred_resp.get('overall_directional_accuracy_pct')}%")
    assert "accuracy_by_horizon" in pred_resp


def test_alert_management(token: str):
    print("=== TEST 2: Opportunity Alerting & Alert Lifecycle ===")

    # 1. Alert Status & Stats
    alert_status = api_get("/alerts/status")
    print(f"  [✓] /alerts/status: Module 15={alert_status.get('module_15_status')}, Rules={alert_status.get('total_rules_registered')}")
    assert alert_status.get("module_15_status") == "operational"

    stats = api_get("/alerts/stats")
    print(f"  [✓] /alerts/stats: Generated={stats.get('total_alerts_generated')}, Confirmed={stats.get('active_confirmed_alerts')}, Acknowledged={stats.get('acknowledged_alerts')}")
    assert "total_alerts_generated" in stats

    # 2. Alert History & Items
    history = api_get("/alerts/history", {"page": 1, "page_size": 10})
    alerts = history.get("alerts", [])
    print(f"  [✓] /alerts/history: Total Count={history.get('total_count')}, Retrieved={len(alerts)}")
    assert len(alerts) > 0, "Expected at least 1 alert event in database"

    target_alert = alerts[0]
    alert_id = target_alert["alert_id"]

    # 3. Alert Lifecycle Operations (Acknowledge, Snooze, Resolve)
    ack_resp = api_post(f"/alerts/{alert_id}/acknowledge", {"operator": "admin", "note": "Test acknowledgement"}, token=token)
    print(f"  [✓] POST /alerts/{alert_id}/acknowledge: State={ack_resp.get('state')}")
    assert ack_resp.get("state") == "ACKNOWLEDGED"

    snooze_resp = api_post(f"/alerts/{alert_id}/snooze", {"snooze_duration_minutes": 15, "operator": "admin"}, token=token)
    print(f"  [✓] POST /alerts/{alert_id}/snooze: State={snooze_resp.get('state')}")
    assert snooze_resp.get("state") == "SNOOZED"

    res_resp = api_post(f"/alerts/{alert_id}/resolve", {"target_state": "RESOLVED", "reason": "Test resolution", "operator": "admin"}, token=token)
    print(f"  [✓] POST /alerts/{alert_id}/resolve: State={res_resp.get('state')}")
    assert res_resp.get("state") == "RESOLVED"

    # 4. Background Alert Scheduler Telemetry & Controls
    sched_status = api_get("/alerts/scheduler/status")
    print(f"  [✓] /alerts/scheduler/status: Running={sched_status.get('is_running')}, Paused={sched_status.get('is_paused')}, Executions={sched_status.get('execution_count')}")

    # Trigger manual scan
    scan_resp = api_post("/alerts/scheduler/trigger", {"force": True}, token=token)
    print(f"  [✓] POST /alerts/scheduler/trigger: Status={scan_resp.get('status')}, Dispatched={scan_resp.get('alerts_dispatched')}")
    assert scan_resp.get("status") in ["COMPLETED", "EXECUTED"]


def test_risk_management(token: str):
    print("=== TEST 3: Independent Risk Management & Guardrails ===")

    # 1. Risk Status & Profile
    risk_stat = api_get("/risk/status")
    print(f"  [✓] /risk/status: Module 16={risk_stat.get('module_16_status')}, Profile={risk_stat.get('active_profile_name')}")
    assert risk_stat.get("module_16_status") == "operational"

    profile = api_get("/risk/profile")
    print(f"  [✓] /risk/profile: Capital=₹{profile.get('simulated_capital')}, RiskPerTrade={profile.get('risk_per_trade_pct')}%, MaxDailyLoss={profile.get('max_daily_loss_pct')}%")
    assert profile.get("is_active") is True

    # 2. Risk Limits & Daily Usage
    limits = api_get("/risk/limits")
    print(f"  [✓] /risk/limits: Realized PnL=₹{limits.get('simulated_realized_pnl')}, Remaining Loss Allowance=₹{limits.get('remaining_daily_loss_allowance')}, Lockout={limits.get('is_lockout_active')}")
    assert "remaining_daily_loss_allowance" in limits

    # 3. Update Risk Profile Parameters & Restore
    original_risk_pct = profile.get("risk_per_trade_pct")
    new_risk_pct = 0.75 if original_risk_pct != 0.75 else 0.50
    updated_prof = api_put("/risk/profile", {"risk_per_trade_pct": new_risk_pct}, token=token)
    print(f"  [✓] PUT /risk/profile: Updated RiskPerTrade to {updated_prof.get('risk_per_trade_pct')}%")
    assert updated_prof.get("risk_per_trade_pct") == new_risk_pct

    # Restore
    api_put("/risk/profile", {"risk_per_trade_pct": original_risk_pct}, token=token)
    print(f"      Restored original RiskPerTrade to {original_risk_pct}%")

    # 4. Pre-Trade Independent Risk Gate Evaluator (12 Gates)
    proposal = {
        "symbol": "NIFTY 50",
        "market_segment": "NSE_EQUITY_INTRADAY",
        "direction": "BUY",
        "proposed_entry_price": 24950.0,
        "stop_loss_price": 24850.0,
        "target_price": 25150.0,
        "context_notes": "Automated verification test proposal"
    }
    assessment = api_post("/risk/assess", proposal)
    print(f"  [✓] POST /risk/assess: Gate Decision={assessment.get('gate_decision')}, Approved={assessment.get('is_approved')}, Qty={assessment.get('calculated_quantity')}, Max Loss=₹{assessment.get('max_monetary_loss')}")
    assert "gate_decision" in assessment
    assert assessment.get("is_simulated") is True


def test_safety_and_kill_switch(token: str):
    print("=== TEST 4: Emergency Safety Controls & Kill Switch ===")

    # 1. Safety Status
    safety = api_get("/safety/status")
    print(f"  [✓] /safety/status: Kill Switch Active={safety.get('is_kill_switch_active')}, Pause All Alerts={safety.get('pause_all_alerts')}")

    # 2. Trip Emergency Kill Switch
    trip_resp = api_post("/safety/kill-switch", {"reason": "Milestone R7 automated safety verification"}, token=token)
    print(f"  [✓] POST /safety/kill-switch: Kill Switch Tripped={trip_resp.get('is_kill_switch_active')}, Tripped By={trip_resp.get('tripped_by')}")
    assert trip_resp.get("is_kill_switch_active") is True

    # Confirm via status GET
    safety_check = api_get("/safety/status")
    assert safety_check.get("is_kill_switch_active") is True

    # 3. Resume Operations
    resume_resp = api_post("/safety/resume", {
        "acknowledgement": "I confirm safety checks passed",
        "reason": "Milestone R7 test completion safety restore"
    }, token=token)
    print(f"  [✓] POST /safety/resume: Operations Resumed={not resume_resp.get('is_kill_switch_active')}")
    assert resume_resp.get("is_kill_switch_active") is False

    # Confirm restored via status GET
    safety_restored = api_get("/safety/status")
    assert safety_restored.get("is_kill_switch_active") is False


def test_security_authorization():
    print("=== TEST 5: Security & Authorization Checks ===")

    # 1. Unauthenticated request to /safety/kill-switch should be rejected
    url = f"{BASE_URL}/safety/kill-switch"
    data = json.dumps({"reason": "Unauthorized trip"}).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"}, method="POST")
    try:
        urllib.request.urlopen(req, timeout=5)
        assert False, "Unauthenticated request should have failed"
    except urllib.error.HTTPError as e:
        print(f"  [✓] Unauthenticated POST /safety/kill-switch rejected: HTTP {e.code}")
        assert e.code in [401, 403]


def test_regression_r1_to_r6():
    print("=== TEST 6: Regression Verification (R1 - R6) ===")

    # R1/R2 Health & Auth
    health = api_get("/health")
    assert health.get("status") in ["healthy", "ok"]
    print("  [✓] R1/R2 Health: OK")

    # R3 Master Dashboard
    dash_market = api_get("/market/latest")
    assert isinstance(dash_market, (list, dict))
    print("  [✓] R3 Dashboard Quotes: OK")

    # R4 Instruments & Technicals
    inst = api_get("/instruments/search", {"q": "NIFTY", "limit": 3})
    assert len(inst.get("instruments", [])) > 0
    print("  [✓] R4 Instrument Search: OK")

    # R5 Options Chain
    chain = api_get("/options/chain", {"underlying_key": "NSE_INDEX|Nifty 50"})
    assert len(chain.get("chain", [])) >= 20
    print("  [✓] R5 Options Chain: OK")

    # R6 Global Cues & FII/DII Flows
    summary = api_get("/global/summary")
    assert len(summary.get("us_indices", [])) >= 3
    flows = api_get("/flows/latest")
    assert "fii_net_value" in flows
    print("  [✓] R6 Global Cues & Institutional Flows: OK")

    # R6 News Intelligence & Sentiment
    sentiment = api_get("/news/sentiment/summary", {"time_window_hours": 24})
    assert -100 <= sentiment.get("market_sentiment_index") <= 100
    print("  [✓] R6 News Sentiment Index: OK")

    # R6 Market Bias Engine
    bias = api_get("/bias/latest", {"symbol": "NIFTY 50"})
    assert len(bias.get("factors", [])) == 7
    print("  [✓] R6 Market Bias Engine: OK")


if __name__ == "__main__":
    print(f"Starting Milestone R7 Test Suite at {datetime.now().isoformat()}...")
    try:
        admin_token = get_admin_token()
        print(f"Obtained authenticated admin token.")
        test_backtesting_engine()
        test_alert_management(admin_token)
        test_risk_management(admin_token)
        test_safety_and_kill_switch(admin_token)
        test_security_authorization()
        test_regression_r1_to_r6()
        print("\n=======================================================")
        print("ALL MILESTONE R7 VERIFICATION TESTS PASSED SUCCESSFULLY!")
        print("=======================================================")
    except Exception as e:
        print(f"\n[!] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
