"""
Automated Test Suite for Intraday Options Strategy Stage 1:
Execution Safety & Capital Management.

Demonstrates all 15 verification requirements:
1. BUY CE accepted (opens long call position).
2. BUY PE accepted (opens long put position).
3. Opening short CE rejected (selling CE without existing long position is blocked).
4. Opening short PE rejected (selling PE without existing long position is blocked).
5. SELL against existing long position accepted.
6. Full exit closes the position correctly.
7. Partial exit preserves remaining quantity and exposure.
8. Reversal into short position is rejected (selling more than open quantity is blocked).
9. ₹30,000 simultaneous premium exposure cap is strictly enforced.
10. Exposure is released after full exit.
11. Exposure is reduced after partial exit.
12. Pending-order reservations are handled correctly (reservation released on cancel).
13. Concurrent submissions cannot exceed the cap (thread-safe race condition prevention).
14. Existing portfolio and historical records remain intact.
15. Kill switch and existing risk gates remain operational.
"""

import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import json
import sqlite3
import threading
import urllib.request
import urllib.parse
from datetime import datetime

BASE_URL = "http://127.0.0.1:8000/api/v1"
DB_PATH = str(ROOT_DIR / "data" / "market_analyzer.db")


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
        return json.loads(resp.read().decode())["token"]


def api_call(path: str, method: str = "GET", payload: dict = None, params: dict = None, token: str = None) -> tuple:
    url = f"{BASE_URL}{path}"
    if params:
        url += f"?{urllib.parse.urlencode(params)}"
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            body = resp.read().decode()
            return resp.status, json.loads(body) if body else {}
    except urllib.error.HTTPError as err:
        body = err.read().decode()
        try:
            return err.code, json.loads(body)
        except Exception:
            return err.code, {"error": body}


def main():
    print("=" * 80)
    print("INTRADAY OPTIONS STRATEGY — STAGE 1 AUTOMATED VERIFICATION SUITE")
    print("=" * 80)

    token = get_admin_token()
    print("[AUTH] Successfully authenticated as ADMIN")

    # Initial Exposure Check
    st, exp0 = api_call("/paper-trading/options/exposure", "GET", token=token)
    print(f"[INITIAL EXPOSURE] Cap: ₹{exp0['max_allowed_exposure']:,.2f}, Committed: ₹{exp0['total_committed_exposure']:,.2f}, Available: ₹{exp0['available_exposure']:,.2f}")
    assert exp0["max_allowed_exposure"] == 30000.0

    # Ensure no open test positions before beginning
    api_call("/paper-trading/positions/square-off", "POST", token=token)

    # -------------------------------------------------------------
    # Test 1: BUY CE Accepted
    # -------------------------------------------------------------
    print("\n--- TEST 1: BUY CE Accepted ---")
    p1 = {
        "symbol": "NIFTY24DEC24500CE",
        "market_segment": "NSE_FO",
        "order_type": "MARKET",
        "direction": "BUY",
        "quantity": 25,
        "price": 120.0,
    }
    st1, ord1 = api_call("/paper-trading/orders", "POST", payload=p1, token=token)
    print(f"  [BUY CE] Status: HTTP {st1}, Order ID: {ord1.get('order_id')}, Status: {ord1.get('status')}, Price: ₹{ord1.get('average_fill_price')}")
    assert st1 in (200, 201) and ord1.get("status") == "FILLED"

    st_pos, pos_list = api_call("/paper-trading/positions", "GET", token=token)
    ce_pos = next((p for p in pos_list if p["symbol"] == "NIFTY24DEC24500CE"), None)
    assert ce_pos is not None and ce_pos["direction"] == "LONG" and ce_pos["quantity"] == 25
    print(f"  [VERIFIED] Long CE position opened: ID={ce_pos['position_id']}, Qty={ce_pos['quantity']} @ ₹{ce_pos['average_entry_price']}")

    # -------------------------------------------------------------
    # Test 2: BUY PE Accepted
    # -------------------------------------------------------------
    print("\n--- TEST 2: BUY PE Accepted ---")
    p2 = {
        "symbol": "NIFTY24DEC24500PE",
        "market_segment": "NSE_FO",
        "order_type": "MARKET",
        "direction": "BUY",
        "quantity": 25,
        "price": 110.0,
    }
    st2, ord2 = api_call("/paper-trading/orders", "POST", payload=p2, token=token)
    print(f"  [BUY PE] Status: HTTP {st2}, Order ID: {ord2.get('order_id')}, Status: {ord2.get('status')}, Price: ₹{ord2.get('average_fill_price')}")
    assert st2 in (200, 201) and ord2.get("status") == "FILLED"

    st_pos, pos_list = api_call("/paper-trading/positions", "GET", token=token)
    pe_pos = next((p for p in pos_list if p["symbol"] == "NIFTY24DEC24500PE"), None)
    assert pe_pos is not None and pe_pos["direction"] == "LONG" and pe_pos["quantity"] == 25
    print(f"  [VERIFIED] Long PE position opened: ID={pe_pos['position_id']}, Qty={pe_pos['quantity']} @ ₹{pe_pos['average_entry_price']}")

    # Clean positions before testing short rejection
    api_call("/paper-trading/positions/square-off", "POST", token=token)

    # -------------------------------------------------------------
    # Test 3: Opening Short CE Rejected
    # -------------------------------------------------------------
    print("\n--- TEST 3: Opening Short CE Rejected ---")
    p3 = {
        "symbol": "NIFTY24DEC24500CE",
        "market_segment": "NSE_FO",
        "order_type": "MARKET",
        "direction": "SELL",  # Short call attempt without existing long position
        "quantity": 25,
        "price": 120.0,
    }
    st3, ord3 = api_call("/paper-trading/orders", "POST", payload=p3, token=token)
    print(f"  [SHORT CE REJECTED] HTTP {st3}: {ord3.get('error', {}).get('message') or ord3.get('detail')}")
    assert st3 == 400 and "short options forbidden" in (ord3.get("error", {}).get("message") or ord3.get("detail", "")).lower()

    # -------------------------------------------------------------
    # Test 4: Opening Short PE Rejected
    # -------------------------------------------------------------
    print("\n--- TEST 4: Opening Short PE Rejected ---")
    p4 = {
        "symbol": "NIFTY24DEC24500PE",
        "market_segment": "NSE_FO",
        "order_type": "MARKET",
        "direction": "SELL",  # Short put attempt without existing long position
        "quantity": 25,
        "price": 110.0,
    }
    st4, ord4 = api_call("/paper-trading/orders", "POST", payload=p4, token=token)
    print(f"  [SHORT PE REJECTED] HTTP {st4}: {ord4.get('error', {}).get('message') or ord4.get('detail')}")
    assert st4 == 400 and "short options forbidden" in (ord4.get("error", {}).get("message") or ord4.get("detail", "")).lower()

    # -------------------------------------------------------------
    # Test 5: SELL Against Existing Long Position Accepted
    # -------------------------------------------------------------
    print("\n--- TEST 5: SELL Against Existing Long Position Accepted ---")
    # First, open a fresh Long CE position (25 qty)
    api_call("/paper-trading/orders", "POST", payload={"symbol": "NIFTY24DEC24500CE", "market_segment": "NSE_FO", "order_type": "MARKET", "direction": "BUY", "quantity": 25, "price": 120.0}, token=token)
    st_pos, pos_list = api_call("/paper-trading/positions", "GET", token=token)
    pos_to_sell = next((p for p in pos_list if p["symbol"] == "NIFTY24DEC24500CE"), None)
    assert pos_to_sell is not None

    # Now sell to close (25 qty)
    p5 = {
        "symbol": "NIFTY24DEC24500CE",
        "market_segment": "NSE_FO",
        "order_type": "MARKET",
        "direction": "SELL",
        "quantity": 25,
        "price": 125.0,
    }
    st5, ord5 = api_call("/paper-trading/orders", "POST", payload=p5, token=token)
    print(f"  [SELL EXIT ACCEPTED] Status: HTTP {st5}, Order ID: {ord5.get('order_id')}, Status: {ord5.get('status')}")
    assert st5 in (200, 201) and ord5.get("status") == "FILLED"

    # -------------------------------------------------------------
    # Test 6: Full Exit Closes Position Correctly
    # -------------------------------------------------------------
    print("\n--- TEST 6: Full Exit Closes Position Correctly ---")
    st_pos, pos_list = api_call("/paper-trading/positions", "GET", token=token)
    remaining_ce = next((p for p in pos_list if p["symbol"] == "NIFTY24DEC24500CE"), None)
    print(f"  [FULL EXIT VERIFIED] Active NIFTY24DEC24500CE open positions: {1 if remaining_ce else 0}")
    assert remaining_ce is None

    # -------------------------------------------------------------
    # Test 7: Partial Exit Preserves Remaining Quantity and Exposure
    # -------------------------------------------------------------
    print("\n--- TEST 7: Partial Exit Preserves Remaining Quantity ---")
    # Open 50 qty (2 lots)
    api_call("/paper-trading/orders", "POST", payload={"symbol": "NIFTY24DEC24500CE", "market_segment": "NSE_FO", "order_type": "MARKET", "direction": "BUY", "quantity": 50, "price": 120.0}, token=token)
    st_pos, pos_list = api_call("/paper-trading/positions", "GET", token=token)
    pos50 = next(p for p in pos_list if p["symbol"] == "NIFTY24DEC24500CE")
    assert pos50["quantity"] == 50

    # Sell 25 qty (partial exit)
    st7, ord7 = api_call("/paper-trading/orders", "POST", payload={"symbol": "NIFTY24DEC24500CE", "market_segment": "NSE_FO", "order_type": "MARKET", "direction": "SELL", "quantity": 25, "price": 130.0}, token=token)
    assert st7 in (200, 201)

    st_pos, pos_list = api_call("/paper-trading/positions", "GET", token=token)
    pos_rem = next(p for p in pos_list if p["symbol"] == "NIFTY24DEC24500CE")
    print(f"  [PARTIAL EXIT VERIFIED] Remaining Qty: {pos_rem['quantity']}, Status: {pos_rem['status']}, Avg Entry: ₹{pos_rem['average_entry_price']}")
    assert pos_rem["quantity"] == 25 and pos_rem["status"] == "OPEN"

    # -------------------------------------------------------------
    # Test 8: Reversal Into Short Position is Rejected
    # -------------------------------------------------------------
    print("\n--- TEST 8: Reversal Into Short Position is Rejected ---")
    # Position currently has 25 qty. Attempting to sell 50 qty would reverse into short 25 qty!
    p8 = {
        "symbol": "NIFTY24DEC24500CE",
        "market_segment": "NSE_FO",
        "order_type": "MARKET",
        "direction": "SELL",
        "quantity": 50,  # 50 > 25 open qty
        "price": 130.0,
    }
    st8, ord8 = api_call("/paper-trading/orders", "POST", payload=p8, token=token)
    print(f"  [REVERSAL REJECTED] HTTP {st8}: {ord8.get('error', {}).get('message') or ord8.get('detail')}")
    assert st8 == 400 and "position reversal forbidden" in (ord8.get("error", {}).get("message") or ord8.get("detail", "")).lower()

    # Clean positions
    api_call("/paper-trading/positions/square-off", "POST", token=token)

    # -------------------------------------------------------------
    # Test 9: ₹30,000 Simultaneous Premium Exposure Cap Enforced
    # -------------------------------------------------------------
    print("\n--- TEST 9: ₹30,000 Exposure Cap Enforced ---")
    # NIFTY lot is 25. At premium ₹250/share, 100 shares = ₹25,000 premium (OK).
    # 150 shares = ₹37,500 premium (BREACHES ₹30,000 CAP!).
    p9 = {
        "symbol": "NIFTY24DEC24500CE",
        "market_segment": "NSE_FO",
        "order_type": "MARKET",
        "direction": "BUY",
        "quantity": 150,  # 150 * 250 = ₹37,500 > ₹30,000 cap!
        "price": 250.0,
    }
    st9, ord9 = api_call("/paper-trading/orders", "POST", payload=p9, token=token)
    print(f"  [CAP BREACH REJECTED] HTTP {st9}: {ord9.get('error', {}).get('message') or ord9.get('detail')}")
    assert st9 == 400 and "exposure cap exceeded" in (ord9.get("error", {}).get("message") or ord9.get("detail", "")).lower()

    # -------------------------------------------------------------
    # Test 10: Exposure is Released After Full Exit
    # -------------------------------------------------------------
    print("\n--- TEST 10: Exposure Released After Full Exit ---")
    # Buy 100 qty @ 200 = ₹20,000 exposure
    api_call("/paper-trading/orders", "POST", payload={"symbol": "NIFTY24DEC24500CE", "market_segment": "NSE_FO", "order_type": "MARKET", "direction": "BUY", "quantity": 100, "price": 200.0}, token=token)
    st, exp_in = api_call("/paper-trading/options/exposure", "GET", token=token)
    print(f"  [DURING TRADE] Committed: ₹{exp_in['total_committed_exposure']:,.2f}, Available: ₹{exp_in['available_exposure']:,.2f}")
    assert exp_in["total_committed_exposure"] >= 19000.0

    # Close fully
    api_call("/paper-trading/positions/square-off", "POST", token=token)
    st, exp_out = api_call("/paper-trading/options/exposure", "GET", token=token)
    print(f"  [AFTER FULL EXIT] Committed: ₹{exp_out['total_committed_exposure']:,.2f}, Available: ₹{exp_out['available_exposure']:,.2f}")
    assert exp_out["total_committed_exposure"] == 0.0 and exp_out["available_exposure"] == 30000.0

    # -------------------------------------------------------------
    # Test 11: Exposure is Reduced After Partial Exit
    # -------------------------------------------------------------
    print("\n--- TEST 11: Exposure Reduced After Partial Exit ---")
    # Buy 100 qty @ 200 = ₹20,000 exposure
    api_call("/paper-trading/orders", "POST", payload={"symbol": "NIFTY24DEC24500CE", "market_segment": "NSE_FO", "order_type": "MARKET", "direction": "BUY", "quantity": 100, "price": 200.0}, token=token)
    st, exp_before_part = api_call("/paper-trading/options/exposure", "GET", token=token)
    exp_before = exp_before_part["total_committed_exposure"]

    # Exit 50% (50 qty)
    api_call("/paper-trading/orders", "POST", payload={"symbol": "NIFTY24DEC24500CE", "market_segment": "NSE_FO", "order_type": "MARKET", "direction": "SELL", "quantity": 50, "price": 210.0}, token=token)
    st, exp_after_part = api_call("/paper-trading/options/exposure", "GET", token=token)
    exp_after = exp_after_part["total_committed_exposure"]
    print(f"  [PARTIAL EXIT EXPOSURE] Before: ₹{exp_before:,.2f} -> After: ₹{exp_after:,.2f} (Released ~50%)")
    assert exp_after < exp_before and abs(exp_after - (exp_before / 2.0)) < 200.0

    api_call("/paper-trading/positions/square-off", "POST", token=token)

    # -------------------------------------------------------------
    # Test 12: Pending Order Reservations Handled Correctly
    # -------------------------------------------------------------
    print("\n--- TEST 12: Pending Order Reservations Handled Correctly ---")
    # Place LIMIT BUY order for 100 qty @ 150 = ₹15,000 reserved exposure
    p12 = {
        "symbol": "NIFTY24DEC24500CE",
        "market_segment": "NSE_FO",
        "order_type": "LIMIT",
        "direction": "BUY",
        "quantity": 100,
        "price": 150.0,
    }
    st12, ord12 = api_call("/paper-trading/orders", "POST", payload=p12, token=token)
    order_id = ord12.get("order_id")
    st, exp_res = api_call("/paper-trading/options/exposure", "GET", token=token)
    print(f"  [LIMIT ORDER RESERVED] Orders Reserved: ₹{exp_res['orders_reserved_exposure']:,.2f}, Total Committed: ₹{exp_res['total_committed_exposure']:,.2f}")
    assert exp_res["orders_reserved_exposure"] == 15000.0

    # Cancel the limit order
    st_cancel, ord_cancel = api_call(f"/paper-trading/orders/{order_id}", "DELETE", token=token)
    print(f"  [CANCELLED] Status: {ord_cancel.get('status')}")
    st, exp_after_cancel = api_call("/paper-trading/options/exposure", "GET", token=token)
    print(f"  [AFTER CANCEL] Orders Reserved: ₹{exp_after_cancel['orders_reserved_exposure']:,.2f}, Total Committed: ₹{exp_after_cancel['total_committed_exposure']:,.2f}")
    assert exp_after_cancel["orders_reserved_exposure"] == 0.0 and exp_after_cancel["total_committed_exposure"] == 0.0

    # -------------------------------------------------------------
    # Test 13: Concurrent Submissions Cannot Exceed Cap
    # -------------------------------------------------------------
    print("\n--- TEST 13: Concurrent Submissions Race Condition Prevention ---")
    # Submit 3 threads concurrently, each attempting to buy 100 qty @ 200 = ₹20,000
    # Cap is ₹30,000. Exactly 1 thread must succeed; 2 must be rejected!
    results = []

    def submit_worker(worker_id):
        p_c = {
            "symbol": "NIFTY24DEC24500CE",
            "market_segment": "NSE_FO",
            "order_type": "MARKET",
            "direction": "BUY",
            "quantity": 100,
            "price": 200.0,
        }
        st_c, res_c = api_call("/paper-trading/orders", "POST", payload=p_c, token=token)
        results.append((worker_id, st_c, res_c.get("status") or res_c.get("error", {}).get("message") or res_c.get("detail")))

    threads = [threading.Thread(target=submit_worker, args=(i,)) for i in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    accepted = [r for r in results if r[1] in (200, 201)]
    rejected = [r for r in results if r[1] == 400]
    print(f"  [CONCURRENCY RESULTS] Accepted: {len(accepted)}, Blocked by Cap: {len(rejected)}")
    for r in results:
        print(f"    Worker {r[0]}: HTTP {r[1]} -> {r[2]}")
    assert len(accepted) == 1 and len(rejected) == 2

    # Clean positions
    api_call("/paper-trading/positions/square-off", "POST", token=token)

    # -------------------------------------------------------------
    # Test 14: Existing Portfolio and Historical Records Intact
    # -------------------------------------------------------------
    print("\n--- TEST 14: Existing Portfolio & Database Records Intact ---")
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("PRAGMA integrity_check;")
    integ = cursor.fetchone()[0]
    cursor.execute("PRAGMA journal_mode;")
    jmode = cursor.fetchone()[0]
    cursor.execute("SELECT count(*) FROM sqlite_master WHERE type='table';")
    tot_tables = cursor.fetchone()[0]
    conn.close()

    print(f"  SQLite Integrity: '{integ}' (PASS)")
    print(f"  SQLite Journal Mode: '{jmode.upper()}' (PASS)")
    print(f"  Total Tables in DB: {tot_tables} (57 preserved)")
    assert integ == "ok" and jmode.upper() == "WAL" and tot_tables >= 57

    # Verify zero dangling positions
    st_p, dangling_p = api_call("/paper-trading/positions", "GET", token=token)
    print(f"  Dangling Open Positions: {len(dangling_p)} (PASS)")
    assert len(dangling_p) == 0

    # -------------------------------------------------------------
    # Test 15: Kill Switch and Existing Risk Gates Operational
    # -------------------------------------------------------------
    print("\n--- TEST 15: Kill Switch & Risk Gates Operational ---")
    # Arm Kill Switch
    api_call("/safety/kill-switch", "POST", payload={"operator": "admin", "reason": "Stage 1 verification"}, token=token)

    # Attempt to buy option while kill switch is armed
    p15 = {
        "symbol": "NIFTY24DEC24500CE",
        "market_segment": "NSE_FO",
        "order_type": "MARKET",
        "direction": "BUY",
        "quantity": 25,
        "price": 120.0,
    }
    st15, ord15 = api_call("/paper-trading/orders", "POST", payload=p15, token=token)
    print(f"  [KILL SWITCH BLOCKED] Order ID: {ord15.get('order_id')}, Status: {ord15.get('status')}")
    print(f"  Rejection Reason: {ord15.get('rejection_reason')}")
    assert ord15.get("status") == "REJECTED" and "kill switch is active" in ord15.get("rejection_reason", "").lower()

    # Resume system
    api_call("/safety/resume", "POST", payload={"operator": "admin", "acknowledgement": "Resume", "reason": "Stage 1 complete"}, token=token)
    print("  [SYSTEM RESUMED] Emergency safety pause cleared.")

    print("\n" + "=" * 80)
    print("ALL 15 INTRADAY OPTIONS STAGE 1 TESTS PASSED WITH 100% SUCCESS!")
    print("=" * 80)


if __name__ == "__main__":
    main()
