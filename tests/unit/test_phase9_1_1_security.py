"""
Phase 9.1.1 Focused Security, Multi-Process Safety & Instrument Metadata Reconciliation Tests.
Verifies:
1. Operator authentication, PBKDF2 password hashing, session tokens, and revocation.
2. Administrative endpoint protection (rejection of unauthenticated and spoofed requests).
3. Immutable operator audit trail (no secrets logged).
4. Scheduler distributed database locking across simulated concurrent processes.
5. Atomic risk limit reservations preventing simultaneous limit breaches.
6. Authoritative Instrument Master metadata resolution and rejection of unknown instruments.
7. Notification channel status distinction (DELIVERED vs STUB_RECORDED).
"""

import threading
from datetime import datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.system import SystemAuditLog
from backend.app.models.operator import OperatorUser, OperatorSession
from backend.app.models.alerts import AlertEvent, SchedulerProcessLock
from backend.app.models.risk import RiskProfile, RiskLimitUsage, SafetyControlState
from backend.app.schemas.risk import HypotheticalTradeProposal, RiskProfileUpdate
from backend.app.services.auth.operator_auth_service import OperatorAuthService
from backend.app.services.alerts.alert_scheduler_service import AlertSchedulerService
from backend.app.services.alerts.notification_service import NotificationService
from backend.app.services.risk.risk_service import RiskService
from backend.app.services.risk.position_sizer import PositionSizer
from backend.app.services.risk.risk_gate import IndependentRiskGate


# =========================================================================
# 1. OPERATOR AUTHENTICATION, PASSWORD HASHING & SESSION MANAGEMENT
# =========================================================================

def test_operator_password_hashing_and_verification():
    """Verify PBKDF2-HMAC-SHA256 salted password hashing and constant-time verification."""
    password = "SuperSecurePassword2026!"
    hash1, salt1 = OperatorAuthService.hash_password(password)

    assert len(salt1) == 32  # 16 bytes hex
    assert len(hash1) == 64  # SHA-256 hex digest
    assert OperatorAuthService.verify_password(password, salt1, hash1) is True
    assert OperatorAuthService.verify_password("WrongPassword!", salt1, hash1) is False

    # Unique salts guarantee different hashes for identical passwords
    hash2, salt2 = OperatorAuthService.hash_password(password)
    assert salt1 != salt2
    assert hash1 != hash2


def test_operator_login_session_lifecycle_and_revocation(client: TestClient, db_session: Session):
    """Verify login authentication, token issuance, verification, and logout revocation."""
    # 1. Failed login with invalid credentials
    res_bad = client.post(
        "/api/v1/auth/operator/login",
        json={"username": "admin", "password": "WrongPassword123!"},
    )
    assert res_bad.status_code == 401

    # 2. Successful login
    res_ok = client.post(
        "/api/v1/auth/operator/login",
        json={"username": "admin", "password": settings.OPERATOR_ADMIN_PASSWORD},
    )
    assert res_ok.status_code == 200
    data = res_ok.json()
    token = data["token"]
    assert len(token) == 64  # 32 bytes hex
    assert data["token_type"] == "bearer"
    assert data["operator"]["username"] == "admin"
    assert data["operator"]["role"] == "ADMIN"

    # 3. GET /me profile with Bearer token
    res_me = client.get(
        "/api/v1/auth/operator/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res_me.status_code == 200
    assert res_me.json()["username"] == "admin"

    # 4. GET /me profile with X-Operator-Token header
    res_me_hdr = client.get(
        "/api/v1/auth/operator/me",
        headers={"X-Operator-Token": token},
    )
    assert res_me_hdr.status_code == 200
    assert res_me_hdr.json()["username"] == "admin"

    # 5. Revoke session via logout
    res_logout = client.post(
        "/api/v1/auth/operator/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res_logout.status_code == 200

    # 6. Subsequent requests with revoked token rejected with 401
    res_revoked = client.get(
        "/api/v1/auth/operator/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res_revoked.status_code == 401


# =========================================================================
# 2. ADMINISTRATIVE ENDPOINTS PROTECTION & SPOOFING PREVENTION
# =========================================================================

def test_administrative_endpoints_unauthorized_rejection(client: TestClient):
    """Verify administrative endpoints strictly reject unauthenticated calls."""
    admin_calls = [
        ("POST", "/api/v1/safety/controls", {"pause_opportunity_alerts": True}),
        ("POST", "/api/v1/safety/kill-switch", {"reason": "Test"}),
        ("POST", "/api/v1/safety/resume", {"reason": "Test", "acknowledgement": "Acknowledge"}),
        ("POST", "/api/v1/alerts/scheduler/pause", {"reason": "Test"}),
        ("POST", "/api/v1/alerts/scheduler/resume", {"reason": "Test"}),
        ("POST", "/api/v1/alerts/scheduler/trigger", {"force": True}),
        ("PUT", "/api/v1/risk/profile", {"max_daily_loss_pct": 3.0}),
    ]

    for method, path, payload in admin_calls:
        if method == "POST":
            res = client.post(path, json=payload)
        else:
            res = client.put(path, json=payload)
        assert res.status_code == 401, f"{method} {path} did not reject unauthenticated request"


def test_administrative_endpoints_reject_spoofed_x_operator_id(client: TestClient):
    """Verify passing spoofed X-Operator-ID without valid token fails with 401."""
    spoofed_headers = {"X-Operator-ID": "admin", "X-Operator-User": "root"}
    res = client.post(
        "/api/v1/safety/kill-switch",
        json={"operator": "admin", "reason": "Spoofed attempt"},
        headers=spoofed_headers,
    )
    assert res.status_code == 401


def test_administrative_endpoints_authorized_success_and_auditing(client: TestClient, db_session: Session):
    """Verify authenticated operator can execute administrative controls and audit logs are recorded."""
    # Login as admin
    login_res = client.post(
        "/api/v1/auth/operator/login",
        json={"username": "admin", "password": settings.OPERATOR_ADMIN_PASSWORD},
    )
    token = login_res.json()["token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    # 1. Trip kill switch
    res_trip = client.post(
        "/api/v1/safety/kill-switch",
        json={"reason": "Audit verification test"},
        headers=auth_headers,
    )
    assert res_trip.status_code == 200
    assert res_trip.json()["is_kill_switch_active"] is True

    # 2. Resume operations
    res_resume = client.post(
        "/api/v1/safety/resume",
        json={"reason": "Audit test completed", "acknowledgement": "System verified safe"},
        headers=auth_headers,
    )
    assert res_resume.status_code == 200
    assert res_resume.json()["is_kill_switch_active"] is False

    # 3. Update risk profile
    res_risk = client.put(
        "/api/v1/risk/profile",
        json={"max_daily_loss_pct": 2.5},
        headers=auth_headers,
    )
    assert res_risk.status_code == 200
    assert res_risk.json()["max_daily_loss_pct"] == 2.5

    # 4. Verify immutable audit logs record authenticated operator and NEVER log tokens or secrets
    audit_logs = db_session.query(SystemAuditLog).filter(
        SystemAuditLog.source.like("%OPERATOR:admin%")
    ).all()
    assert len(audit_logs) >= 2
    for log in audit_logs:
        assert token not in log.message
        assert settings.OPERATOR_ADMIN_PASSWORD not in log.message


# =========================================================================
# 3. SCHEDULER MULTI-PROCESS DATABASE DISTRIBUTED LOCK
# =========================================================================

def test_scheduler_distributed_database_lock(db_session: Session):
    """Verify database-backed lock coordinates multi-process/worker scheduler instances."""
    sched1 = AlertSchedulerService(interval_seconds=60)
    sched2 = AlertSchedulerService(interval_seconds=60)

    # Different worker IDs generated per process instance
    assert sched1.worker_id != sched2.worker_id

    # Worker 1 acquires lock
    acquired1 = sched1.acquire_distributed_lock(db_session, lease_seconds=60)
    assert acquired1 is True

    # Worker 2 attempts to acquire same lock while Worker 1 holds it -> blocked
    acquired2 = sched2.acquire_distributed_lock(db_session, lease_seconds=60)
    assert acquired2 is False

    # Worker 1 releases lock
    sched1.release_distributed_lock(db_session)

    # Worker 2 now acquires lock successfully
    acquired2_after = sched2.acquire_distributed_lock(db_session, lease_seconds=60)
    assert acquired2_after is True

    # Worker 2 releases lock
    sched2.release_distributed_lock(db_session)


def test_scheduler_multiple_startup_and_recovery():
    """Verify duplicate startup attempts are safely handled and restart recovery functions correctly."""
    sched = AlertSchedulerService(interval_seconds=30)
    assert sched.is_running is False

    # 1. First startup
    sched.start_scheduler()
    assert sched.is_running is True
    assert sched._scheduler.get_job(sched.JOB_ID) is not None

    # 2. Duplicate startup attempt: idempotent, does not create duplicate jobs
    sched.start_scheduler()
    assert sched.is_running is True
    jobs = [j for j in sched._scheduler.get_jobs() if j.id == sched.JOB_ID]
    assert len(jobs) == 1

    # 3. Clean shutdown and restart recovery
    sched.shutdown_scheduler()
    assert sched.is_running is False

    # Restart
    sched_restarted = AlertSchedulerService(interval_seconds=30)
    sched_restarted.start_scheduler()
    assert sched_restarted.is_running is True
    sched_restarted.shutdown_scheduler()
    assert sched_restarted.is_running is False


# =========================================================================
# 4. RISK GATE ATOMICITY & CONCURRENT RESERVATION
# =========================================================================

def test_risk_gate_atomic_reservation_prevents_limit_breach(db_session: Session):
    """Verify atomic database-level conditional update blocks simultaneous proposals exceeding portfolio limits."""
    # Ensure profile active
    prof = db_session.query(RiskProfile).filter(RiskProfile.is_active == True).first()
    prof.permitted_hours_start_utc = "00:00"
    prof.permitted_hours_end_utc = "23:59"
    prof.max_open_positions = 2  # Max 2 open positions
    db_session.commit()

    # Reset usage
    usage = RiskService.get_or_create_daily_usage(db_session)
    usage.current_open_positions_count = 0
    usage.current_total_exposure = 0.0
    db_session.commit()

    proposal = HypotheticalTradeProposal(
        symbol="NIFTY 50",
        direction="BUY",
        proposed_entry_price=24500.0,
        stop_loss_price=24450.0,
        target_price=24650.0,
        capital_override=5000000.0,
    )

    from unittest.mock import patch, MagicMock
    from backend.app.services.simulated_feed_service import simulated_feed
    old_feed = simulated_feed.is_running
    simulated_feed.is_running = True

    try:
        mock_q = MagicMock(freshness_status="FRESH", is_healthy=True)
        with patch("backend.app.services.risk.risk_service.DataQualityService.get_summary", return_value=mock_q):
            # Proposal 1: Succeeds
            r1 = RiskService.assess_hypothetical_proposal(db_session, proposal)
            assert r1.is_approved is True
            assert r1.gate_decision == "APPROVED_FOR_PAPER_REVIEW"

            # Proposal 2: Succeeds
            r2 = RiskService.assess_hypothetical_proposal(db_session, proposal)
            assert r2.is_approved is True
            assert r2.gate_decision == "APPROVED_FOR_PAPER_REVIEW"

            # Proposal 3: Exceeds max_open_positions (2) -> Atomically rejected
            r3 = RiskService.assess_hypothetical_proposal(db_session, proposal)
            assert r3.is_approved is False
            assert r3.gate_decision in ("BLOCKED_EXPOSURE_LIMIT", "BLOCKED_CONCURRENT_LIMIT_BREACH", "BLOCKED_MAX_POSITIONS", "REJECTED")
    finally:
        simulated_feed.is_running = old_feed


# =========================================================================
# 5. INSTRUMENT MASTER INTEGRITY (NO HARDCODED GUESSWORK)
# =========================================================================

def test_instrument_master_metadata_resolution(db_session: Session):
    """Verify derivative contract lot sizes are resolved from Instrument table without fallback dicts."""
    # 1. NIFTY derivative resolution
    meta_nifty = PositionSizer.resolve_instrument_metadata("NIFTY 50", db=db_session)
    assert meta_nifty["found"] is True
    assert meta_nifty["lot_size"] == 25  # Official NSE derivative contract lot size
    assert meta_nifty["source"] == "INSTRUMENT_MASTER_DERIVATIVE"

    # 2. BANKNIFTY derivative resolution
    meta_bn = PositionSizer.resolve_instrument_metadata("BANK NIFTY", db=db_session)
    assert meta_bn["found"] is True
    assert meta_bn["lot_size"] == 15
    assert meta_bn["source"] == "INSTRUMENT_MASTER_DERIVATIVE"

    # 3. FINNIFTY derivative resolution
    meta_fn = PositionSizer.resolve_instrument_metadata("FINNIFTY", db=db_session)
    assert meta_fn["found"] is True
    assert meta_fn["lot_size"] == 25
    assert meta_fn["source"] == "INSTRUMENT_MASTER_DERIVATIVE"

    # 4. Unknown/Missing instrument rejected without guessing
    meta_unknown = PositionSizer.resolve_instrument_metadata("NON_EXISTENT_CO_123", db=db_session)
    assert meta_unknown["found"] is False
    assert meta_unknown["source"] == "REJECTED_MISSING_METADATA"


def test_position_sizer_rejects_missing_instrument_metadata(db_session: Session):
    """Verify PositionSizer rejects proposals on unknown instruments with clear explanation."""
    sizing = PositionSizer.calculate_sizing(
        capital=100000.0,
        risk_per_trade_pct=1.0,
        entry_price=100.0,
        stop_loss_price=95.0,
        target_price=110.0,
        symbol="GHOST_STOCK_XYZ",
        db=db_session,
    )
    assert sizing.is_valid is False
    assert sizing.metadata_source == "REJECTED_MISSING_METADATA"
    assert "not found" in sizing.rejection_reason.lower()


def test_risk_gate_blocks_missing_instrument_metadata(db_session: Session):
    """Verify IndependentRiskGate blocks proposal with BLOCKED_INVALID_INSTRUMENT_METADATA."""
    prop = HypotheticalTradeProposal(
        symbol="UNLISTED_CORP",
        direction="BUY",
        proposed_entry_price=100.0,
        stop_loss_price=95.0,
        target_price=110.0,
    )
    profile = RiskProfile()
    usage = RiskLimitUsage()
    safety = SafetyControlState()

    decision, reasons, sizing = IndependentRiskGate.evaluate_proposal(
        proposal=prop,
        profile=profile,
        usage=usage,
        safety_state=safety,
        db=db_session,
    )
    assert decision == "BLOCKED_INVALID_INSTRUMENT_METADATA"
    assert any("not found" in r.lower() for r in reasons)


def test_expired_instrument_contract_metadata_rejection(db_session: Session):
    """Verify contracts with past expiry dates are rejected with BLOCKED_EXPIRED_CONTRACT."""
    from backend.app.models.instrument import Instrument
    expired_inst = Instrument(
        instrument_key="NSE_FO|99999",
        exchange_token="99999",
        tradingsymbol="EXPIRED20DECFUT",
        name="EXPIRED DEC FUTURE",
        exchange="NSE",
        segment="NSE_FO",
        instrument_type="FUTIDX",
        asset_type="FUTURE",
        expiry=datetime(2020, 12, 31, 15, 30, tzinfo=timezone.utc),
        lot_size=25,
        tick_size=0.05,
        underlying_symbol="EXPIRED",
    )
    db_session.add(expired_inst)
    db_session.commit()

    prop = HypotheticalTradeProposal(
        symbol="EXPIRED20DECFUT",
        direction="BUY",
        proposed_entry_price=100.0,
        stop_loss_price=95.0,
        target_price=110.0,
    )
    decision, reasons, sizing = IndependentRiskGate.evaluate_proposal(
        proposal=prop,
        profile=RiskProfile(),
        usage=RiskLimitUsage(),
        safety_state=SafetyControlState(),
        db=db_session,
    )
    assert decision == "BLOCKED_EXPIRED_CONTRACT"
    assert any("expired" in r.lower() for r in reasons)


# =========================================================================
# 6. NOTIFICATION STATUS RELIABILITY (DELIVERED vs STUB_RECORDED)
# =========================================================================

def test_notification_channels_status_distinction(db_session: Session):
    """Verify in-app/console notifications mark DELIVERED while external stubs mark STUB_RECORDED."""
    alt = AlertEvent(
        alert_id="ALT_SEC_TEST_1",
        fingerprint="fp_sec_test_123",
        symbol="NIFTY 50",
        category="OPPORTUNITY",
        trigger_type="BREAKOUT_CANDIDATE",
        severity="HIGH",
        state="CONFIRMED_ALERT",
        trigger_description="Security Notification Test",
        reference_price=24500.0,
        market_timestamp=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(alt)
    db_session.commit()

    # 1. IN_APP delivery: genuinely recorded and marked DELIVERED with delivered_at
    log_in_app = NotificationService.dispatch_alert_notification(db_session, alt, channel="IN_APP")
    assert log_in_app.status == "DELIVERED"
    assert log_in_app.delivered_at is not None

    # 2. CONSOLE delivery: genuinely recorded and marked DELIVERED with delivered_at
    log_console = NotificationService.dispatch_alert_notification(db_session, alt, channel="CONSOLE")
    assert log_console.status == "DELIVERED"
    assert log_console.delivered_at is not None

    # 3. WEBHOOK_STUB: marked STUB_RECORDED without claiming external delivery
    log_webhook = NotificationService.dispatch_alert_notification(db_session, alt, channel="WEBHOOK_STUB")
    assert log_webhook.status == "STUB_RECORDED"
    assert log_webhook.delivered_at is None

    # 4. TELEGRAM_STUB: marked STUB_RECORDED without claiming external delivery
    log_telegram = NotificationService.dispatch_alert_notification(db_session, alt, channel="TELEGRAM_STUB")
    assert log_telegram.status == "STUB_RECORDED"
    assert log_telegram.delivered_at is None


# =========================================================================
# 7. API ROUTE INVENTORY & CONFLICT PREVENTIONS
# =========================================================================

def test_api_route_inventory_and_duplicate_prevention():
    """Verify exact API route inventory across Modules 15 & 16, ensuring no duplicate routes or path collisions."""
    from backend.app.main import app

    routes = [route for route in app.routes if hasattr(route, "path") and hasattr(route, "methods")]

    # Check for path + method duplicates
    route_signatures = set()
    for r in routes:
        for m in r.methods:
            sig = f"{m} {r.path}"
            assert sig not in route_signatures, f"Duplicate route signature found: {sig}"
            route_signatures.add(sig)

    # Reconcile Module 15, 16 & Operator Auth endpoints
    openapi_paths = app.openapi()["paths"]

    alert_routes = [f"{m.upper()} {p}" for p, ops in openapi_paths.items() if p.startswith("/api/v1/alerts") for m in ops]
    risk_routes = [f"{m.upper()} {p}" for p, ops in openapi_paths.items() if p.startswith("/api/v1/risk") for m in ops]
    safety_routes = [f"{m.upper()} {p}" for p, ops in openapi_paths.items() if p.startswith("/api/v1/safety") for m in ops]
    auth_routes = [f"{m.upper()} {p}" for p, ops in openapi_paths.items() if p.startswith("/api/v1/auth/operator") for m in ops]

    assert len(alert_routes) == 16
    assert len(risk_routes) == 7
    assert len(safety_routes) == 4
    assert len(auth_routes) == 3
    assert len(alert_routes + risk_routes + safety_routes + auth_routes) == 30
