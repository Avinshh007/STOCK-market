"""
Automated Verification Suite for Milestone R8:
- Daily Intelligence, Morning Briefings, Intraday Telemetry & EOD Summaries (Module 17 & 12A)
- Operational Scheduler Recurring Jobs & Execution Logs (Module 12A)
- Paper Trading Execution Engine & Simulated Order Book (Module 11)
- Position Management, Real-time MTM & Statutory Cost Model (ESTIMATED_NSE_v2) (Module 11)
- Strategy Signals Engine & Performance Analytics (Module 11)
- Hypothetical Trading Journal & Performance Tracker (Module 18)
"""

import sys
from pathlib import Path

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
    with urllib.request.urlopen(req, timeout=20) as resp:
        assert resp.status == 200, f"Expected 200 from {url}, got {resp.status}"
        return json.loads(resp.read().decode())


def api_post(path: str, payload: dict = None, token: str = None) -> dict:
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload or {}).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=20) as resp:
        assert resp.status in (200, 201), f"Expected 200/201 from {url}, got {resp.status}"
        return json.loads(resp.read().decode())


def api_put(path: str, payload: dict = None, token: str = None) -> dict:
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload or {}).encode()
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, data=data, headers=headers, method="PUT")
    with urllib.request.urlopen(req, timeout=20) as resp:
        assert resp.status == 200, f"Expected 200 from {url}, got {resp.status}"
        return json.loads(resp.read().decode())


def main():
    print("=" * 70)
    print("STARTING MILESTONE R8 AUTOMATED VERIFICATION SUITE")
    print("=" * 70)

    token = get_admin_token()
    print("[AUTH] Successfully authenticated as ADMIN")

    # 1. DAILY INTELLIGENCE ENDPOINTS
    print("\n--- Phase 1: Daily Intelligence, Morning Briefs, EOD Summaries ---")

    # 1.1 Latest Morning Brief
    try:
        mb = api_get("/operations/morning-brief/latest", token=token)
        print(f"[OK] GET /operations/morning-brief/latest: Report ID '{mb.get('report_id')}', Headline: '{mb.get('headline')[:50]}...'")
        assert mb.get("report_type") == "MORNING_BRIEF"
    except Exception as e:
        print(f"[WARN] No latest morning brief yet ({e}), triggering on-demand generation...")

    # 1.2 On-Demand Morning Brief Generation
    mb_gen = api_post("/operations/morning-brief/generate", payload={"force_refresh": True}, token=token)
    print(f"[OK] POST /operations/morning-brief/generate: Generated '{mb_gen.get('report_id')}' with {len(mb_gen.get('symbols', []))} symbols")
    assert mb_gen.get("structured_payload") is not None
    assert "risk_environment" in mb_gen["structured_payload"]["global_cues"]
    assert "gift_nifty" in mb_gen["structured_payload"]["global_cues"]

    # 1.3 Intraday Monitor Telemetry
    intra = api_get("/operations/intraday-monitor/status", token=token)
    print(f"[OK] GET /operations/intraday-monitor/status: Session Open: {intra.get('session_open')}, Message: '{intra.get('session_message')}'")
    assert "provenance" in intra
    assert "symbols_monitored" in intra

    # 1.4 Force Intraday Monitor Cycle
    intra_cycle = api_post("/operations/intraday-monitor/cycle", token=token)
    print(f"[OK] POST /operations/intraday-monitor/cycle: Duration {intra_cycle.get('last_cycle_duration_ms')}ms, Monitored: {len(intra_cycle.get('symbols_monitored', []))} symbols")

    # 1.5 Latest EOD Summary
    try:
        eod = api_get("/operations/eod-summary/latest", token=token)
        print(f"[OK] GET /operations/eod-summary/latest: Report ID '{eod.get('report_id')}'")
    except Exception:
        print("[INFO] No latest EOD summary found, generating now...")

    # 1.6 Generate EOD Summary
    eod_gen = api_post("/operations/eod-summary/generate", payload={"force_refresh": True}, token=token)
    print(f"[OK] POST /operations/eod-summary/generate: Generated '{eod_gen.get('report_id')}', Headline: '{eod_gen.get('headline')[:40]}...'")
    assert eod_gen.get("report_type") == "EOD_SUMMARY"

    # 2. OPERATIONAL SCHEDULER JOBS & LOGS
    print("\n--- Phase 2: Operational Scheduler Jobs & Execution History ---")

    # 2.1 List Jobs
    jobs = api_get("/operations/jobs", token=token)
    print(f"[OK] GET /operations/jobs: Found {len(jobs)} configured recurring jobs")
    assert len(jobs) >= 8, f"Expected at least 8 scheduler jobs, found {len(jobs)}"
    job_ids = [j["job_id"] for j in jobs]
    print(f"     Configured Job IDs: {', '.join(job_ids)}")

    # 2.2 Trigger Job (news_global_refresh_job)
    trigger_res = api_post("/operations/jobs/news_global_refresh_job/trigger", token=token)
    print(f"[OK] POST /operations/jobs/news_global_refresh_job/trigger: Status '{trigger_res.get('status')}'")
    assert trigger_res.get("status") in ("SUCCESS", "COMPLETED", "TRIGGERED", "OK")

    # 2.3 Job Execution History
    history = api_get("/operations/jobs/history", params={"limit": 20}, token=token)
    print(f"[OK] GET /operations/jobs/history: Retrieved {len(history)} execution logs")
    assert len(history) > 0, "Expected non-empty scheduler history"
    print(f"     Latest Job Executed: '{history[0].get('job_name')}' ({history[0].get('status')}) in {history[0].get('duration_ms')}ms")

    # 3. PAPER TRADING EXECUTION ENGINE
    print("\n--- Phase 3: Paper Trading Execution Engine & Simulated Orders ---")

    # 3.0 Clean Slate Reset
    api_post("/paper-trading/positions/square-off", token=token)

    # 3.1 Portfolio Snapshot
    port = api_get("/paper-trading/portfolio", token=token)
    print(f"[OK] GET /paper-trading/portfolio: Total Capital ₹{port.get('total_capital'):,.2f}, Available Margin ₹{port.get('available_margin'):,.2f}")
    assert port.get("is_simulated") is True
    assert port.get("total_capital") > 0

    # 3.2 List Strategies
    strategies = api_get("/paper-trading/strategies", token=token)
    print(f"[OK] GET /paper-trading/strategies: Found {len(strategies)} active algorithmic strategies")
    assert len(strategies) >= 1
    strat_id = strategies[0]["strategy_id"]
    print(f"     Sample Strategy: '{strat_id}' ({strategies[0]['name']})")

    # 3.3 Strategy Signals
    signals = api_get("/paper-trading/signals", params={"limit": 20}, token=token)
    print(f"[OK] GET /paper-trading/signals: Retrieved {len(signals)} signals")

    # 3.4 Evaluate Signals Now
    eval_sigs = api_post("/paper-trading/signals/evaluate", payload={"force_evaluate": True}, token=token)
    print(f"[OK] POST /paper-trading/signals/evaluate: Generated/updated {len(eval_sigs)} signals")

    # 3.5 Submit Simulated Order (MARKET BUY NIFTY 50)
    order_payload = {
        "symbol": "NIFTY 50",
        "market_segment": "NSE_EQUITY_INTRADAY",
        "order_type": "MARKET",
        "direction": "BUY",
        "quantity": 25,
        "strategy_id": strat_id
    }
    order = api_post("/paper-trading/orders", payload=order_payload, token=token)
    print(f"[OK] POST /paper-trading/orders: Order ID '{order.get('order_id')}', Status: '{order.get('status')}', Fill Price: ₹{order.get('average_fill_price')}")
    assert order.get("is_simulated") is True
    assert order.get("status") in ("FILLED", "PENDING", "SUBMITTED")
    assert order.get("costs_incurred", 0) >= 0

    # 3.6 Verify Orders List
    orders_list = api_get("/paper-trading/orders", params={"limit": 10}, token=token)
    print(f"[OK] GET /paper-trading/orders: {len(orders_list)} orders in book")
    assert any(o["order_id"] == order["order_id"] for o in orders_list)

    # 3.7 Verify Open Positions & Real-time MTM
    positions = api_get("/paper-trading/positions", token=token)
    print(f"[OK] GET /paper-trading/positions: {len(positions)} active open positions")
    pos = next((p for p in positions if p["symbol"] == "NIFTY 50"), None)
    if pos:
        print(f"     NIFTY 50 Position ID: '{pos['position_id']}', Qty: {pos['quantity']}, Avg Entry: ₹{pos['average_entry_price']}, CMP: ₹{pos['current_market_price']}, Unrealized MTM: ₹{pos['unrealized_pnl']:.2f}")

        # 3.8 Close Position Manually
        close_payload = {
            "exit_reason": "MANUAL",
            "exit_quantity": pos["quantity"]
        }
        trade = api_post(f"/paper-trading/positions/{pos['position_id']}/close", payload=close_payload, token=token)
        print(f"[OK] POST /paper-trading/positions/{pos['position_id']}/close: Closed Trade ID '{trade.get('trade_id')}', Net P&L: ₹{trade.get('net_pnl'):.2f}, Total Costs: ₹{trade.get('total_costs'):.2f}")
        assert trade.get("trade_id") is not None
        assert trade.get("total_costs") > 0, "Statutory costs (ESTIMATED_NSE_v2) must be deducted"

    # 3.9 Closed Trades History
    trades = api_get("/paper-trading/trades", params={"limit": 10}, token=token)
    print(f"[OK] GET /paper-trading/trades: {len(trades)} historical closed trades")
    assert len(trades) > 0

    # 3.10 Strategy Performance
    perf = api_get(f"/paper-trading/performance/{strat_id}", token=token)
    print(f"[OK] GET /paper-trading/performance/{strat_id}: Total Trades: {perf.get('total_trades')}, Win Rate: {perf.get('win_rate')*100:.1f}%, Profit Factor: {perf.get('profit_factor'):.2f}")

    # 4. HYPOTHETICAL TRADING JOURNAL
    print("\n--- Phase 4: Trading Journal & Performance Logging ---")

    # 4.1 Create Journal Entry
    journal_payload = {
        "symbol": "BANK NIFTY",
        "direction": "LONG",
        "proposed_entry_price": 52400.0,
        "stop_loss_price": 52200.0,
        "target_price": 52800.0,
        "quantity": 15,
        "technical_setup_notes": "Breakout of 15-min consolidation with multi-factor bias confirmation (+0.65)",
        "tags": "BREAKOUT, VOLATILITY, MORNING_SETUP"
    }
    j_entry = api_post("/operations/journal", payload=journal_payload, token=token)
    print(f"[OK] POST /operations/journal: Created Entry ID '{j_entry.get('entry_id')}' for '{j_entry.get('symbol')}'")
    assert j_entry.get("entry_id") is not None
    assert j_entry.get("is_hypothetical") is True

    # 4.2 Update Journal Entry
    j_update_payload = {
        "lessons_learned": "Disciplined stop loss adherence; waited for candle close confirmation before taking trade.",
        "tags": "BREAKOUT, VOLATILITY, DISCIPLINE"
    }
    j_updated = api_put(f"/operations/journal/{j_entry.get('entry_id')}", payload=j_update_payload, token=token)
    print(f"[OK] PUT /operations/journal/{j_entry.get('entry_id')}: Lessons Learned updated successfully")
    assert j_updated.get("lessons_learned") == j_update_payload["lessons_learned"]

    # 4.3 List Journal Entries
    j_list = api_get("/operations/journal", params={"limit": 20}, token=token)
    print(f"[OK] GET /operations/journal: {len(j_list)} journal records in repository")
    assert any(j["entry_id"] == j_entry["entry_id"] for j in j_list)

    # 4.4 Journal Summary Metrics
    j_summary = api_get("/operations/journal/summary", token=token)
    print(f"[OK] GET /operations/journal/summary: Total Logged: {j_summary.get('total_trades')}, Win Rate: {j_summary.get('win_rate_pct')}%, Realized P&L: ₹{j_summary.get('total_realized_pnl'):,.2f}")
    assert "disclaimer" in j_summary

    # 5. REGRESSION VERIFICATION ACROSS MILESTONES R1 - R7
    print("\n--- Phase 5: Regression Verification Across R1 - R7 ---")

    sys_stat = api_get("/system/overview")
    assert sys_stat.get("system_status") is not None, "System status must not be None"
    assert sys_stat.get("total_modules") == 22, "Expected 22 total modules"
    print(f"[OK] R3 System Architecture Overview: Total Modules {sys_stat.get('total_modules')}, Health: '{sys_stat.get('system_status')}'")

    opt = api_get("/options/chain", params={"symbol": "NIFTY 50"}, token=token)
    assert opt.get("pcr_oi") is not None, "Options PCR(OI) must not be None"
    assert opt.get("max_pain") is not None, "Options Max Pain must not be None"
    assert opt.get("atm_strike") is not None, "Options ATM strike must not be None"
    print(f"[OK] R5 Option Chain: PCR(OI) {opt.get('pcr_oi')}, Max Pain ₹{opt.get('max_pain')}, ATM ₹{opt.get('atm_strike')}")

    glob = api_get("/global/summary", token=token)
    assert len(glob.get("us_indices", [])) >= 3, "Expected at least 3 US indices"
    print(f"[OK] R6 Global Cues: US Indices {len(glob.get('us_indices', []))}")

    bias = api_get("/bias/latest", params={"symbol": "NIFTY 50"}, token=token)
    assert bias.get("combined_score") is not None, "Market bias combined_score must not be None"
    assert bias.get("bias_classification") is not None, "Market bias bias_classification must not be None"
    assert len(bias.get("factors", [])) == 7, "Expected 7 evaluation factors"
    print(f"[OK] R6 Market Bias: Score {bias.get('combined_score')}, Classification: '{bias.get('bias_classification')}'")

    risk = api_get("/risk/limits", token=token)
    assert risk.get("remaining_daily_loss_allowance") is not None, "Risk daily allowance must not be None"
    print(f"[OK] R7 Risk Controls: Remaining Daily Loss Allowance ₹{risk.get('remaining_daily_loss_allowance', 0):,.0f}, Lockout Active: {risk.get('is_lockout_active')}")

    print("\n" + "=" * 70)
    print("ALL MILESTONE R8 VERIFICATION CHECKS PASSED WITH ZERO ERRORS!")
    print("=" * 70)


if __name__ == "__main__":
    main()
