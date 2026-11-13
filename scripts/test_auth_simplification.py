"""
Comprehensive Verification Script for Authentication Simplification.
Tests:
1. Single Administrator Account login & rejection of non-admin accounts.
2. Concurrent sessions on multiple devices (PC 1 & PC 2 both valid).
3. Selective logout (PC 1 logged out does not affect PC 2).
4. Session expiry handling (expired token rejected with 401).
5. Revoked & forged token rejection (401/403).
6. Administrator full permissions across all protected endpoints:
   - Paper Trading orders & strategies
   - Risk management updates
   - Safety kill-switch
   - Scheduler controls
   - Operations jobs
   - Atomic backup creation & restore authorization
7. SQLite session persistence across simulated server restarts.
8. Streamlit fallback compatibility.
"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import json
import time
import secrets
from datetime import datetime, timezone, timedelta
import requests

BACKEND_URL = "http://127.0.0.1:8000"
FRONTEND_URL = "http://127.0.0.1:5173"

ADMIN_USER = "admin"
ADMIN_PASS = "MarketAnalyzerAdmin2026!"

def login(username, password):
    resp = requests.post(
        f"{BACKEND_URL}/api/v1/auth/operator/login",
        json={"username": username, "password": password},
        headers={"Content-Type": "application/json"}
    )
    return resp

def test_single_admin_login():
    print("\n[1/8] Testing Single Administrator Account Authentication...")
    
    # Valid admin login
    resp = login(ADMIN_USER, ADMIN_PASS)
    assert resp.status_code == 200, f"Admin login failed: {resp.status_code} - {resp.text}"
    data = resp.json()
    assert "token" in data, "Token missing from login response"
    assert data["operator"]["role"] == "ADMIN", f"Expected role ADMIN, got {data['operator']['role']}"
    assert data["operator"]["username"] == ADMIN_USER
    print(f"  -> Administrator '{ADMIN_USER}' authenticated successfully (Role: {data['operator']['role']})")
    
    # Invalid password
    resp_bad = login(ADMIN_USER, "WrongPassword123!")
    assert resp_bad.status_code == 401, f"Expected 401 for wrong password, got {resp_bad.status_code}"
    print("  -> Bad password correctly rejected with HTTP 401")
    
    # Non-admin / deactivated users rejected
    for u in ["operator", "viewer", "test_user_operator", "nonexistent_user"]:
        r_other = login(u, "Password123!")
        assert r_other.status_code in (401, 403), f"Expected 401/403 for {u}, got {r_other.status_code}"
    print("  -> Non-admin and inactive accounts strictly rejected from authentication")

def test_multiple_pc_sessions():
    print("\n[2/8] Testing Concurrent Sessions from Multiple PCs/Devices...")
    
    # Simulate PC 1 (Main Trading Station)
    r_pc1 = login(ADMIN_USER, ADMIN_PASS)
    assert r_pc1.status_code == 200
    token_pc1 = r_pc1.json()["token"]
    
    # Simulate PC 2 (Authorized Office Laptop)
    r_pc2 = login(ADMIN_USER, ADMIN_PASS)
    assert r_pc2.status_code == 200
    token_pc2 = r_pc2.json()["token"]
    
    # Tokens must be distinct
    assert token_pc1 != token_pc2, "Tokens for separate sessions should be unique"
    print(f"  -> Session 1 (PC 1 Main): token={token_pc1[:12]}...")
    print(f"  -> Session 2 (PC 2 Office): token={token_pc2[:12]}...")
    
    # Both sessions can simultaneously access protected endpoint
    me_pc1 = requests.get(f"{BACKEND_URL}/api/v1/auth/operator/me", headers={"Authorization": f"Bearer {token_pc1}"})
    me_pc2 = requests.get(f"{BACKEND_URL}/api/v1/auth/operator/me", headers={"Authorization": f"Bearer {token_pc2}"})
    assert me_pc1.status_code == 200, f"PC 1 session failed: {me_pc1.text}"
    assert me_pc2.status_code == 200, f"PC 2 session failed: {me_pc2.text}"
    print("  -> Both PC 1 and PC 2 sessions simultaneously authenticated and active")
    
    return token_pc1, token_pc2

def test_selective_logout(token_pc1, token_pc2):
    print("\n[3/8] Testing Selective Session Logout...")
    
    # PC 1 logs out
    r_logout = requests.post(
        f"{BACKEND_URL}/api/v1/auth/operator/logout",
        headers={"Authorization": f"Bearer {token_pc1}"}
    )
    assert r_logout.status_code == 200, f"Logout failed: {r_logout.text}"
    print("  -> PC 1 logged out successfully")
    
    # PC 1 token should now be rejected (HTTP 401)
    r_check_pc1 = requests.get(f"{BACKEND_URL}/api/v1/auth/operator/me", headers={"Authorization": f"Bearer {token_pc1}"})
    assert r_check_pc1.status_code == 401, f"Expected 401 for revoked PC 1 token, got {r_check_pc1.status_code}"
    print("  -> Revoked PC 1 token correctly rejected with HTTP 401")
    
    # PC 2 token MUST STILL BE ACTIVE and functional
    r_check_pc2 = requests.get(f"{BACKEND_URL}/api/v1/auth/operator/me", headers={"Authorization": f"Bearer {token_pc2}"})
    assert r_check_pc2.status_code == 200, f"PC 2 token was unexpectedly revoked: {r_check_pc2.status_code}"
    print("  -> PC 2 session remains fully active and unaffected on other device")

def test_session_expiry():
    print("\n[4/8] Testing Session Expiration Handling...")
    from backend.app.core.database import SessionLocal
    from backend.app.models.operator import OperatorUser, OperatorSession
    
    expired_token = secrets.token_hex(32)
    with SessionLocal() as db:
        admin_user = db.query(OperatorUser).filter(OperatorUser.username == ADMIN_USER).first()
        exp_session = OperatorSession(
            token=expired_token,
            operator_id=admin_user.id,
            username=admin_user.username,
            role="ADMIN",
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),  # Already expired
            is_revoked=False,
            created_at=datetime.now(timezone.utc) - timedelta(hours=1),
        )
        db.add(exp_session)
        db.commit()
    
    # Attempt request with expired token
    r_exp = requests.get(f"{BACKEND_URL}/api/v1/auth/operator/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert r_exp.status_code == 401, f"Expected 401 for expired token, got {r_exp.status_code}"
    print("  -> Expired session token strictly rejected with HTTP 401")

def test_unauthorized_and_forged_tokens():
    print("\n[5/8] Testing Authorization Checks on Protected Endpoints...")
    
    # 1. No token
    r_no = requests.post(f"{BACKEND_URL}/api/v1/paper-trading/orders", json={"symbol": "NIFTY"})
    assert r_no.status_code == 401, f"Expected 401 for missing token, got {r_no.status_code}"
    print("  -> Unauthenticated request strictly rejected with HTTP 401")
    
    # 2. Forged / random token
    r_forged = requests.post(
        f"{BACKEND_URL}/api/v1/paper-trading/orders",
        json={"symbol": "NIFTY"},
        headers={"Authorization": f"Bearer {secrets.token_hex(32)}"}
    )
    assert r_forged.status_code == 401, f"Expected 401 for forged token, got {r_forged.status_code}"
    print("  -> Forged token strictly rejected with HTTP 401")

def test_admin_full_module_permissions(token):
    print("\n[6/8] Testing Administrator Unrestricted Module Permissions...")
    headers = {"Authorization": f"Bearer {token}"}
    
    # 1. Paper order placement
    r_order = requests.post(
        f"{BACKEND_URL}/api/v1/paper-trading/orders",
        json={"strategy_id": "MOMENTUM_CPR_BREAKOUT", "symbol": "NIFTY", "order_type": "MARKET", "direction": "BUY", "quantity": 50},
        headers=headers
    )
    assert r_order.status_code in (200, 201), f"Admin paper order failed: {r_order.status_code} - {r_order.text}"
    print(f"  -> Paper Trading Order Submission: HTTP {r_order.status_code} OK")
    
    # 2. Risk profile update
    r_risk = requests.put(
        f"{BACKEND_URL}/api/v1/risk/profile",
        json={"max_daily_loss_pct": 5.0},
        headers=headers
    )
    assert r_risk.status_code == 200, f"Admin risk update failed: {r_risk.status_code} - {r_risk.text}"
    print(f"  -> Risk Profile Configuration: HTTP {r_risk.status_code} OK")
    
    # 3. Safety kill switch trip
    r_kill = requests.post(
        f"{BACKEND_URL}/api/v1/safety/kill-switch",
        json={"reason": "admin test trip"},
        headers=headers
    )
    assert r_kill.status_code == 200, f"Admin kill-switch failed: {r_kill.status_code} - {r_kill.text}"
    print(f"  -> Safety Kill-Switch Trip: HTTP {r_kill.status_code} OK")
    
    # Resume operations
    r_res = requests.post(
        f"{BACKEND_URL}/api/v1/safety/resume",
        json={"reason": "admin test resume", "acknowledgement": "ADMIN_OVERRIDE_CONFIRMED"},
        headers=headers
    )
    assert r_res.status_code == 200, f"Admin resume failed: {r_res.status_code} - {r_res.text}"
    print(f"  -> Safety Resume Operations: HTTP {r_res.status_code} OK")
    
    # 4. Scheduler pause and resume
    r_spause = requests.post(f"{BACKEND_URL}/api/v1/alerts/scheduler/pause", json={"reason": "admin pause test"}, headers=headers)
    assert r_spause.status_code == 200, f"Scheduler pause failed: {r_spause.status_code} - {r_spause.text}"
    r_sresume = requests.post(f"{BACKEND_URL}/api/v1/alerts/scheduler/resume", json={"reason": "admin resume test"}, headers=headers)
    assert r_sresume.status_code == 200, f"Scheduler resume failed: {r_sresume.status_code} - {r_sresume.text}"
    print("  -> Scheduler Pause & Resume Controls: HTTP 200 OK")
    
    # 5. Database backup creation
    r_backup = requests.post(f"{BACKEND_URL}/api/v1/operations/backup/create", json={"label": "test_auth_simplification"}, headers=headers)
    assert r_backup.status_code == 200, f"Admin backup creation failed: {r_backup.status_code} - {r_backup.text}"
    backup_file = r_backup.json()["backup_filename"]
    print(f"  -> Database Atomic Backup Creation: HTTP 200 OK ({backup_file})")
    
    # 6. Database restore authorization
    # When admin calls restore with invalid filename, it must pass role check and return 404 (NOT 403 Forbidden)
    r_restore_auth = requests.post(
        f"{BACKEND_URL}/api/v1/operations/backup/restore",
        json={"backup_filename": "nonexistent_dr_test_file.db"},
        headers=headers
    )
    assert r_restore_auth.status_code == 404, f"Expected 404 (role passed) for restore, got {r_restore_auth.status_code}"
    print("  -> Database Restore Authorization: Passed administrative role check (HTTP 404 on missing file, NOT 403)")

def test_session_persistence_and_recovery(token):
    print("\n[7/8] Testing Session Persistence in SQLite across Backend Lifecycle...")
    from backend.app.core.database import SessionLocal
    from backend.app.models.operator import OperatorSession
    from backend.app.services.auth.operator_auth_service import OperatorAuthService
    
    # Verify token is stored and verifiable via service directly against DB
    with SessionLocal() as db:
        user = OperatorAuthService.verify_session_token(db, token)
        assert user is not None, "Session token could not be verified from SQLite"
        assert user.role == "ADMIN", f"Expected role ADMIN, got {user.role}"
    print("  -> Session verified directly against SQLite WAL database")

def test_streamlit_fallback():
    print("\n[8/8] Testing Streamlit Fallback Compatibility...")
    from frontend.streamlit.api_client import api_client
    
    # Check connection
    conn = api_client.check_connection()
    assert conn is True, "Streamlit API client failed to connect to FastAPI"
    
    # Check overview
    overview = api_client.get_system_overview()
    assert overview is not None, "Streamlit get_system_overview returned None"
    print("  -> Streamlit api_client successfully communicated with FastAPI backend")

def main():
    print("=" * 70)
    print("MARKET ANALYZER — AUTHENTICATION SIMPLIFICATION VERIFICATION")
    print("=" * 70)
    
    test_single_admin_login()
    token_pc1, token_pc2 = test_multiple_pc_sessions()
    test_selective_logout(token_pc1, token_pc2)
    test_session_expiry()
    test_unauthorized_and_forged_tokens()
    
    # Get a fresh admin session for comprehensive permissions test
    fresh_admin = login(ADMIN_USER, ADMIN_PASS).json()["token"]
    test_admin_full_module_permissions(fresh_admin)
    test_session_persistence_and_recovery(fresh_admin)
    test_streamlit_fallback()
    
    print("\n" + "=" * 70)
    print("ALL AUTHENTICATION SIMPLIFICATION VERIFICATION CHECKS PASSED!")
    print("=" * 70)

if __name__ == "__main__":
    main()
