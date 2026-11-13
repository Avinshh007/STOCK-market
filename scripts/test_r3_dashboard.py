"""
Milestone R3 Verification Script
Tests Dashboard REST endpoints, WebSocket feed, RBAC permissions, and Frontend bundle.
"""
import sys
import json
import asyncio
import requests
import websockets

BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://127.0.0.1:5173"
WS_URL = "ws://127.0.0.1:8000/api/v1/market/ws"

def get_token(username: str = "admin", password: str = "MarketAnalyzerAdmin2026!"):
    resp = requests.post(
        f"{BACKEND_URL}/api/v1/auth/operator/login",
        json={"username": username, "password": password},
        headers={"Content-Type": "application/json"}
    )
    assert resp.status_code == 200, f"Login failed for {username}: {resp.text}"
    return resp.json()["token"]

def test_frontend_serving():
    print("[1/6] Testing React Frontend Serving...")
    resp = requests.get(FRONTEND_URL, timeout=5)
    assert resp.status_code == 200, f"Frontend did not return 200: {resp.status_code}"
    assert "Market Analyzer" in resp.text or "<div id=\"root\">" in resp.text, "Root element missing"
    print("  -> Frontend serving OK at http://127.0.0.1:5173")

def test_rest_endpoints(token: str):
    print("[2/6] Testing All Dashboard REST Endpoints...")
    headers = {"Authorization": f"Bearer {token}"}
    
    endpoints = [
        ("Market Latest Quotes", "/api/v1/market/latest", 200, 0),
        ("Market Bias NIFTY 50", "/api/v1/bias/latest?symbol=NIFTY+50", 200, "combined_score"),
        ("Global Summary", "/api/v1/global/summary", 200, "us_indices"),
        ("Institutional Flows", "/api/v1/flows/summary", 200, "fii_trend"),
        ("News Sentiment Summary", "/api/v1/news/sentiment/summary", 200, "market_sentiment_index"),
        ("News Articles", "/api/v1/news/articles?page=1&page_size=4", 200, "articles"),
        ("Opportunity Alerts", "/api/v1/alerts/latest?limit=5", 200, None),
        ("Paper Positions", "/api/v1/paper-trading/positions", 200, None),
        ("Risk Limits", "/api/v1/risk/limits", 200, "current_total_exposure"),
        ("System Monitoring", "/api/v1/operations/monitoring-dashboard", 200, "overall_status"),
        ("Market Status", "/api/v1/market/status", 200, "is_simulating"),
    ]
    
    for name, path, expected_code, check_key in endpoints:
        r = requests.get(f"{BACKEND_URL}{path}", headers=headers, timeout=5)
        assert r.status_code == expected_code, f"{name} failed: {r.status_code} - {r.text}"
        data = r.json()
        if check_key is not None:
            if isinstance(check_key, int):
                assert len(data) > check_key, f"Expected non-empty list for {name}"
            else:
                assert check_key in data, f"{check_key} missing in {name} response: {data}"
        print(f"  -> {name} ({path}): HTTP {r.status_code} OK")

async def test_websocket_feed():
    print("[3/6] Testing Real-Time Streaming WebSocket...")
    async with websockets.connect(WS_URL) as ws:
        msg = await asyncio.wait_for(ws.recv(), timeout=5)
        packet = json.loads(msg)
        assert packet.get("type") == "SNAPSHOT", f"Expected SNAPSHOT, got {packet.get('type')}"
        quotes = packet.get("quotes", [])
        assert len(quotes) >= 2, f"Expected at least 2 quotes in snapshot, got {len(quotes)}"
        symbols = [q.get('tradingsymbol') or q.get('symbol') for q in quotes]
        print(f"  -> Received SNAPSHOT with {len(quotes)} quotes: {symbols}")
        
        # Test tick receipt
        try:
            msg2 = await asyncio.wait_for(ws.recv(), timeout=2)
            packet2 = json.loads(msg2)
            print(f"  -> Received streaming message: {packet2.get('type')}")
        except asyncio.TimeoutError:
            print("  -> Snapshot confirmed. Ticks idle until market open / simulation toggle.")

def test_rbac_permissions():
    print("[4/6] Testing RBAC Permissions (Admin vs Operator vs Viewer)...")
    admin_token = get_token("admin", "MarketAnalyzerAdmin2026!")
    operator_token = get_token("operator", "MarketAnalyzerOperator2026!")
    viewer_token = get_token("viewer", "MarketAnalyzerViewer2026!")
    
    # 1. Viewer cannot execute orders (HTTP 403)
    r_order = requests.post(
        f"{BACKEND_URL}/api/v1/paper-trading/orders",
        json={"strategy_id": "MOMENTUM_CPR_BREAKOUT", "symbol": "NIFTY", "order_type": "MARKET", "direction": "BUY", "quantity": 50},
        headers={"Authorization": f"Bearer {viewer_token}"}
    )
    assert r_order.status_code == 403, f"Expected 403 for viewer order, got {r_order.status_code}: {r_order.text}"
    print("  -> VIEWER strictly blocked (HTTP 403) from placing paper orders")
    
    # 2. Viewer cannot trigger safety kill-switch (HTTP 403)
    r_kill = requests.post(
        f"{BACKEND_URL}/api/v1/safety/kill-switch",
        json={"reason": "test viewer attempt"},
        headers={"Authorization": f"Bearer {viewer_token}"}
    )
    assert r_kill.status_code == 403, f"Expected 403 for viewer kill-switch, got {r_kill.status_code}: {r_kill.text}"
    print("  -> VIEWER strictly blocked (HTTP 403) from triggering safety kill-switch")
    
    # 3. Viewer cannot control scheduler (HTTP 403)
    r_sched = requests.post(
        f"{BACKEND_URL}/api/v1/alerts/scheduler/pause",
        json={"reason": "test viewer attempt"},
        headers={"Authorization": f"Bearer {viewer_token}"}
    )
    assert r_sched.status_code == 403, f"Expected 403 for viewer scheduler pause, got {r_sched.status_code}: {r_sched.text}"
    print("  -> VIEWER strictly blocked (HTTP 403) from scheduler controls")

    # 4. Operator cannot restore database (HTTP 403)
    r_op_restore = requests.post(
        f"{BACKEND_URL}/api/v1/operations/backup/restore",
        json={"backup_filename": "fake_backup.db"},
        headers={"Authorization": f"Bearer {operator_token}"}
    )
    assert r_op_restore.status_code == 403, f"Expected 403 for operator restore, got {r_op_restore.status_code}: {r_op_restore.text}"
    print("  -> OPERATOR strictly blocked (HTTP 403) from database restore")

    # 5. Admin passes role authorization on restore (reaches file validation, 404 for nonexistent)
    r_adm_restore = requests.post(
        f"{BACKEND_URL}/api/v1/operations/backup/restore",
        json={"backup_filename": "nonexistent_backup.db"},
        headers={"Authorization": f"Bearer {admin_token}"}
    )
    assert r_adm_restore.status_code == 404, f"Expected 404 (role passed) for admin restore, got {r_adm_restore.status_code}: {r_adm_restore.text}"
    print("  -> ADMIN role successfully authorized for administrative operations")

def test_data_provenance_markers(token: str):
    print("[5/6] Testing Data Provenance Markers...")
    headers = {"Authorization": f"Bearer {token}"}
    
    # 1. Quotes provenance
    q_resp = requests.get(f"{BACKEND_URL}/api/v1/market/latest", headers=headers).json()
    assert any(q.get("is_simulated") is True for q in q_resp), "Expected is_simulated=True in quotes"
    print(f"  -> Quotes Provenance: is_simulated=True ({q_resp[0].get('source')})")
    
    # 2. Bias provenance
    b_resp = requests.get(f"{BACKEND_URL}/api/v1/bias/latest?symbol=NIFTY+50", headers=headers).json()
    bias_desc = b_resp.get("heuristic_disclaimer") or b_resp.get("bias_classification")
    assert bias_desc is not None, "Bias classification missing"
    print(f"  -> Market Bias Classification: {b_resp.get('bias_classification')} (Score: {b_resp.get('combined_score')})")
    
    # 3. Global Cues GIFT Nifty status
    g_resp = requests.get(f"{BACKEND_URL}/api/v1/global/summary", headers=headers).json()
    gift_status = g_resp.get("gift_nifty", {}).get("status_label")
    assert gift_status == "LICENSE_REQUIRED", f"GIFT Nifty status unexpected: {gift_status}"
    print(f"  -> GIFT Nifty Feed Status: {gift_status}")
    
    # 4. Monitoring Overall Health
    m_resp = requests.get(f"{BACKEND_URL}/api/v1/operations/monitoring-dashboard", headers=headers).json()
    m_jobs = m_resp.get('scheduler', {}).get('registered_jobs_count')
    print(f"  -> System Overall Status: {m_resp.get('overall_status')} (Registered scheduler jobs: {m_jobs})")

def main():
    admin_token = get_token("admin", "MarketAnalyzerAdmin2026!")
    test_frontend_serving()
    test_rest_endpoints(admin_token)
    asyncio.run(test_websocket_feed())
    test_rbac_permissions()
    test_data_provenance_markers(admin_token)
    print("\n[6/6] All Milestone R3 verification checks passed successfully!")

if __name__ == "__main__":
    main()
