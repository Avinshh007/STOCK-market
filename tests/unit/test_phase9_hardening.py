"""
Phase 9.1 Verification & Hardening Test Suite:
Validates background scheduler reliability, Asia/Kolkata timezone handling,
NSE holiday calendars, provenance consistency, authoritative Instrument Master
lot/tick sizing, concurrency safety, SHA-256 deduplication & recurrence,
and audit trail immutability.
"""

import threading
import time
from datetime import datetime, timezone, timedelta, date
from zoneinfo import ZoneInfo
import pytest
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from backend.app.core.database import SessionLocal
from backend.app.models.instrument import Instrument
from backend.app.models.alerts import AlertEvent, AlertLifecycleLog, NotificationDeliveryLog
from backend.app.models.risk import RiskProfile, RiskLimitUsage, SafetyControlState
from backend.app.models.system import SystemAuditLog
from backend.app.schemas.risk import HypotheticalTradeProposal
from backend.app.services.calendar_service import NSEExpiryCalendarProvider
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.alerts.alert_scheduler_service import AlertSchedulerService, alert_scheduler, KOLKATA_TZ
from backend.app.services.alerts.lifecycle_manager import AlertLifecycleManager
from backend.app.services.alerts.opportunity_engine import OpportunityEngine
from backend.app.services.alerts.notification_service import NotificationService
from backend.app.services.risk.position_sizer import PositionSizer
from backend.app.services.risk.risk_gate import IndependentRiskGate
from backend.app.services.risk.risk_service import RiskService
from backend.app.services.risk.safety_controller import SafetyController


# =========================================================================
# 1. BACKGROUND SCHEDULER LIFECYCLE & DUPLICATE PREVENTION
# =========================================================================

def test_scheduler_lifecycle():
    """Verify scheduler startup, pause, resume, trigger, and status telemetry."""
    sched = AlertSchedulerService(interval_seconds=30)
    assert sched.is_running is False

    sched.start_scheduler()
    assert sched.is_running is True
    assert sched.is_paused is False

    # Double start should be safe no-op
    sched.start_scheduler()
    assert sched.is_running is True

    # Pause
    sched.pause_scheduler(operator="TestOperator")
    assert sched.is_paused is True

    # Resume
    sched.resume_scheduler(operator="TestOperator")
    assert sched.is_paused is False

    # Status dictionary
    status = sched.get_status()
    assert status["is_running"] is True
    assert status["is_paused"] is False
    assert status["job_id"] == "nse_market_alert_scan"
    assert status["interval_seconds"] == 30

    sched.shutdown_scheduler()
    assert sched.is_running is False


# =========================================================================
# 2. MARKET HOURS & NSE HOLIDAY CALENDAR ENFORCEMENT
# =========================================================================

def test_scheduler_market_hours_and_holidays():
    """Verify Asia/Kolkata market session logic (09:15-15:30 IST) and holiday skips."""
    sched = AlertSchedulerService()

    # 1. Active market hours: Wednesday 10:30 AM IST (non-holiday)
    dt_open = datetime(2026, 11, 11, 10, 30, 0, tzinfo=KOLKATA_TZ)
    is_open, msg = sched.check_market_session(dt_open)
    assert is_open is True
    assert "Market is OPEN" in msg

    # 2. Pre-market: 08:45 AM IST
    dt_pre = datetime(2026, 11, 11, 8, 45, 0, tzinfo=KOLKATA_TZ)
    is_open_pre, msg_pre = sched.check_market_session(dt_pre)
    assert is_open_pre is False
    assert "Pre-market" in msg_pre

    # 3. Post-market: 16:00 IST
    dt_post = datetime(2026, 11, 11, 16, 0, 0, tzinfo=KOLKATA_TZ)
    is_open_post, msg_post = sched.check_market_session(dt_post)
    assert is_open_post is False
    assert "Post-market" in msg_post

    # 4. Weekend: Saturday 11:00 AM IST
    dt_weekend = datetime(2026, 11, 14, 11, 0, 0, tzinfo=KOLKATA_TZ)
    is_open_wk, msg_wk = sched.check_market_session(dt_weekend)
    assert is_open_wk is False
    assert "Weekend" in msg_wk

    # 5. Declared NSE Holiday: Republic Day (2026-01-26, Monday)
    dt_holiday = datetime(2026, 1, 26, 11, 0, 0, tzinfo=KOLKATA_TZ)
    is_open_hol, msg_hol = sched.check_market_session(dt_holiday)
    assert is_open_hol is False
    assert "Holiday" in msg_hol


# =========================================================================
# 3. SCHEDULER NON-OVERLAPPING LOCK
# =========================================================================

def test_scheduler_non_overlapping_execution():
    """Verify that concurrent scans do not overlap via _scan_lock."""
    sched = AlertSchedulerService()
    # Acquire lock manually to simulate an active scan
    sched._scan_lock.acquire()
    try:
        res = sched._run_market_scan(force=True)
        assert res["status"] == "SKIPPED_OVERLAPPING"
        assert "already in progress" in res["message"]
    finally:
        sched._scan_lock.release()


# =========================================================================
# 4. DATA FRESHNESS GRANULAR THRESHOLDS
# =========================================================================

def test_data_freshness_thresholds():
    """Verify category-specific freshness tolerances and reset."""
    DataFreshnessService.reset_thresholds()

    assert DataFreshnessService.get_threshold("MARKET_QUOTES") == 15
    assert DataFreshnessService.get_threshold("CANDLES_1M") == 90
    assert DataFreshnessService.get_threshold("CANDLES_HTF") == 960
    assert DataFreshnessService.get_threshold("OPTIONS_CHAIN") == 60
    assert DataFreshnessService.get_threshold("GLOBAL_CUES") == 300
    assert DataFreshnessService.get_threshold("NEWS") == 3600
    assert DataFreshnessService.get_threshold("FII_DII_FLOWS") == 86400

    now = datetime.now(timezone.utc)

    # Fresh quote (5 seconds old <= 15s)
    fresh_res = DataFreshnessService.evaluate_freshness("MARKET_QUOTES", now - timedelta(seconds=5), now)
    assert fresh_res.is_fresh is True
    assert fresh_res.status == "FRESH"

    # Stale quote (20 seconds old > 15s)
    stale_res = DataFreshnessService.evaluate_freshness("MARKET_QUOTES", now - timedelta(seconds=20), now)
    assert stale_res.is_fresh is False
    assert stale_res.status == "STALE"

    # Never updated
    never_res = DataFreshnessService.evaluate_freshness("OPTIONS_CHAIN", None, now)
    assert never_res.is_fresh is False
    assert never_res.status == "NEVER_UPDATED"


# =========================================================================
# 5. PROVENANCE PROPAGATION (REAL, SIMULATED, MIXED, UNKNOWN)
# =========================================================================

def test_provenance_propagation_in_opportunity_engine():
    """Verify that UNKNOWN provenance degrades alerts and MIXED adds explicit disclosure."""
    base_indicators = {"rsi_14": 50.0, "relative_volume": 0.5}
    base_structure = {"pdh": 24600.0, "pdl": 24400.0}

    # Case A: UNKNOWN provenance forces PENDING_CONFIRMATION
    opps_unknown = OpportunityEngine.evaluate_opportunity(
        symbol="NIFTY 50",
        current_price=24500.0,
        bias_data={"combined_score": 5.0, "heuristic_conviction": 0.5},
        indicators=base_indicators,
        structure=base_structure,
        options_data=None,
        news_events=[],
        feed_connected=True,
        is_stale_data=False,
        provenance="UNKNOWN",
    )
    for opp in opps_unknown:
        assert opp["state"] == "PENDING_CONFIRMATION"
        assert any("UNKNOWN" in e for e in opp["evidence"])

    # Case B: MIXED provenance generates alerts with transparency notice
    opps_mixed = OpportunityEngine.evaluate_opportunity(
        symbol="NIFTY 50",
        current_price=24500.0,
        bias_data={"combined_score": 5.0, "heuristic_conviction": 0.5},
        indicators=base_indicators,
        structure=base_structure,
        options_data=None,
        news_events=[],
        feed_connected=True,
        is_stale_data=False,
        provenance="MIXED",
    )
    for opp in opps_mixed:
        assert any("MIXED" in e for e in opp["evidence"])


def test_provenance_risk_gate_safety():
    """Verify that UNKNOWN provenance is blocked by IndependentRiskGate."""
    profile = RiskProfile(simulated_capital=1000000.0, max_daily_loss_pct=2.0)
    usage = RiskLimitUsage(session_date="2026-11-12")
    safety = SafetyControlState()

    proposal = HypotheticalTradeProposal(
        symbol="NIFTY 50",
        direction="BUY",
        proposed_entry_price=24500.0,
        stop_loss_price=24450.0,
        target_price=24650.0,
    )

    decision, reasons, _ = IndependentRiskGate.evaluate_proposal(
        proposal=proposal,
        profile=profile,
        usage=usage,
        safety_state=safety,
        provenance="UNKNOWN",
    )
    assert decision == "BLOCKED_UNKNOWN_PROVENANCE"
    assert any("UNKNOWN" in r for r in reasons)


# =========================================================================
# 6. INSTRUMENT MASTER LOT SIZE, TICK SIZE, & EXPIRY VALIDATION
# =========================================================================

def test_instrument_master_resolution(db_session: Session):
    """Verify metadata resolution against Instrument table."""
    # Seed a custom derivative contract
    future_contract = Instrument(
        instrument_key="NSE_FO|NIFTY26NOVFUT",
        exchange_token="99991",
        tradingsymbol="NIFTY26NOVFUT",
        name="NIFTY NOV FUTURE",
        exchange="NSE",
        segment="NSE_FO",
        instrument_type="FUTIDX",
        asset_type="DERIVATIVE",
        lot_size=25,
        tick_size=0.05,
        freeze_quantity=1800,
        expiry=datetime(2026, 11, 26, 10, 0, tzinfo=timezone.utc),
        underlying_symbol="NIFTY",
    )
    db_session.add(future_contract)
    db_session.commit()

    meta = PositionSizer.resolve_instrument_metadata("NIFTY26NOVFUT", db=db_session)
    assert meta["found"] is True
    assert meta["lot_size"] == 25
    assert meta["tick_size"] == 0.05
    assert meta["freeze_quantity"] == 1800
    assert meta["source"] == "INSTRUMENT_MASTER"


def test_risk_gate_expired_contract_rejection(db_session: Session):
    """Verify that proposals on expired contracts are rejected."""
    expired_contract = Instrument(
        instrument_key="NSE_FO|EXPIRED_OPT",
        exchange_token="99992",
        tradingsymbol="EXPIRED_OPT",
        name="EXPIRED OPTION",
        exchange="NSE",
        segment="NSE_FO",
        instrument_type="OPTIDX",
        asset_type="DERIVATIVE",
        lot_size=25,
        tick_size=0.05,
        expiry=datetime(2026, 1, 1, 10, 0, tzinfo=timezone.utc),  # Past date
    )
    db_session.add(expired_contract)
    db_session.commit()

    profile = RiskProfile(simulated_capital=1000000.0, max_daily_loss_pct=2.0)
    usage = RiskLimitUsage(session_date="2026-11-12")
    safety = SafetyControlState()

    proposal = HypotheticalTradeProposal(
        symbol="EXPIRED_OPT",
        direction="BUY",
        proposed_entry_price=100.0,
        stop_loss_price=80.0,
        target_price=160.0,
        require_instrument_master=True,
    )

    decision, reasons, _ = IndependentRiskGate.evaluate_proposal(
        proposal=proposal,
        profile=profile,
        usage=usage,
        safety_state=safety,
        db=db_session,
    )
    assert decision == "BLOCKED_EXPIRED_CONTRACT"
    assert any("expired" in r.lower() for r in reasons)


def test_risk_gate_invalid_tick_size(db_session: Session):
    """Verify rejection of price proposals not conforming to tick size."""
    profile = RiskProfile(simulated_capital=1000000.0, max_daily_loss_pct=2.0)
    usage = RiskLimitUsage(session_date="2026-11-12")
    safety = SafetyControlState()

    # Entry 24500.03 is invalid for 0.05 tick size
    proposal = HypotheticalTradeProposal(
        symbol="NIFTY 50",
        direction="BUY",
        proposed_entry_price=24500.03,
        stop_loss_price=24450.0,
        target_price=24650.0,
    )

    decision, reasons, _ = IndependentRiskGate.evaluate_proposal(
        proposal=proposal,
        profile=profile,
        usage=usage,
        safety_state=safety,
        db=db_session,
    )
    assert decision == "BLOCKED_INVALID_TICK_SIZE"


# =========================================================================
# 7. RISK CONCURRENCY & ATOMIC LIMIT ENFORCEMENT
# =========================================================================

def test_risk_concurrency_protection(db_session: Session):
    """Verify thread-safe proposal assessment under concurrent execution."""
    from unittest.mock import patch, MagicMock
    from backend.app.services.simulated_feed_service import simulated_feed

    prof_orm = db_session.query(RiskProfile).filter(RiskProfile.is_active == True).first()
    if prof_orm:
        prof_orm.permitted_hours_start_utc = "00:00"
        prof_orm.permitted_hours_end_utc = "23:59"
        db_session.commit()

    proposal = HypotheticalTradeProposal(
        symbol="NIFTY 50",
        direction="BUY",
        proposed_entry_price=24500.0,
        stop_loss_price=24450.0,
        target_price=24650.0,
        capital_override=1000000.0,
    )

    results = []
    old_feed_state = simulated_feed.is_running
    simulated_feed.is_running = True

    try:
        mock_q = MagicMock(freshness_status="FRESH", is_healthy=True)
        with patch("backend.app.services.risk.risk_service.DataQualityService.get_summary", return_value=mock_q):
            def run_assessment():
                res = RiskService.assess_hypothetical_proposal(db_session, proposal)
                results.append(res)

            threads = [threading.Thread(target=run_assessment) for _ in range(5)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()

        assert len(results) == 5
        # All threads successfully evaluated under atomic lock without deadlocks or corrupted counts
        valid_decisions = ["APPROVED_FOR_PAPER_REVIEW", "BLOCKED_EXPOSURE_LIMIT", "BLOCKED_CONCURRENT_LIMIT_BREACH", "BLOCKED_STALE_DATA"]
        decisions = [r.gate_decision for r in results]
        assert all(d in valid_decisions for d in decisions)
    finally:
        simulated_feed.is_running = old_feed_state


# =========================================================================
# 8. SHA-256 FINGERPRINT & RECURRENCE AFTER RESOLUTION
# =========================================================================

def test_sha256_fingerprint_and_terminal_recurrence(db_session: Session):
    """Verify SHA-256 (64-char) fingerprint and recurrence allowed after RESOLVED."""
    symbol = "NIFTY 50"
    category = "MARKET_BIAS"
    trigger = "PULLBACK_CANDIDATE"
    direction = "BULLISH"
    s_date = "2026-11-12"

    fp = AlertLifecycleManager.generate_fingerprint(symbol, category, trigger, direction, s_date)
    assert len(fp) == 64

    # Create active alert
    alt = AlertEvent(
        alert_id="ALT_TEST_RECURRENCE_1",
        fingerprint=fp,
        symbol=symbol,
        category=category,
        trigger_type=trigger,
        direction=direction,
        severity="MEDIUM",
        state="CONFIRMED_ALERT",
        trigger_description="Pullback test",
        reference_price=24500.0,
        market_timestamp=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(alt)
    db_session.commit()

    # During cooldown -> suppressed
    suppressed, reason = AlertLifecycleManager.should_suppress_alert(db_session, fp, new_severity="MEDIUM", cooldown_minutes=15)
    assert suppressed is True
    assert "Active cooldown" in reason

    # Mark as RESOLVED -> recurrence is now permitted!
    AlertLifecycleManager.transition_state(db_session, alt.alert_id, new_state="RESOLVED", reason="Target reached")

    suppressed_after, reason_after = AlertLifecycleManager.should_suppress_alert(db_session, fp, new_severity="MEDIUM", cooldown_minutes=15)
    assert suppressed_after is False


# =========================================================================
# 9. NOTIFICATION RELIABILITY & RETRIES
# =========================================================================

def test_notification_delivery_and_retry(db_session: Session):
    """Verify notification dispatch, external channels, and failure retries without duplicate alerts."""
    alt = AlertEvent(
        alert_id="ALT_TEST_NOTIF_1",
        fingerprint="dummy_fp_123",
        symbol="NIFTY 50",
        category="OPPORTUNITY",
        trigger_type="BREAKOUT_CANDIDATE",
        severity="HIGH",
        state="CONFIRMED_ALERT",
        trigger_description="Test Breakout",
        reference_price=24500.0,
        market_timestamp=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(alt)
    db_session.commit()

    # In-app dispatch
    log1 = NotificationService.dispatch_alert_notification(db_session, alt, channel="IN_APP")
    assert log1.status == "DELIVERED"

    # External stub dispatch
    log2 = NotificationService.dispatch_alert_notification(db_session, alt, channel="TELEGRAM_STUB")
    assert log2.status == "STUB_RECORDED"
    assert log2.delivered_at is None

    # Seed a failed notification
    failed_log = NotificationDeliveryLog(
        alert_id=alt.alert_id,
        channel="WEBHOOK_STUB",
        recipient="WEBHOOK_URL",
        status="FAILED",
        attempts=1,
        payload_preview="{}",
        error_message="Network timeout",
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(failed_log)
    db_session.commit()

    retry_res = NotificationService.retry_failed_notifications(db_session, max_retries=3)
    assert retry_res["retried"] == 1
    assert retry_res["succeeded"] == 1

    # Verify original AlertEvent count did not change
    alert_count = db_session.query(AlertEvent).filter(AlertEvent.alert_id == alt.alert_id).count()
    assert alert_count == 1


# =========================================================================
# 10. REST API SCHEDULER ENDPOINTS & OPERATOR AUDITING
# =========================================================================

def test_scheduler_api_endpoints_and_auditing(client: TestClient, db_session: Session):
    """Verify /alerts/scheduler/status, pause, resume, and trigger endpoints."""
    # 0. Authenticate operator
    from backend.app.services.auth.operator_auth_service import OperatorAuthService
    OperatorAuthService.seed_default_operator(db_session)
    login_res = client.post(
        "/api/v1/auth/operator/login",
        json={"username": "admin", "password": "MarketAnalyzerAdmin2026!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["token"]
    auth_headers = {"Authorization": f"Bearer {token}"}

    # 1. GET /alerts/scheduler/status
    res_status = client.get("/api/v1/alerts/scheduler/status")
    assert res_status.status_code == 200
    st_data = res_status.json()
    assert "is_running" in st_data
    assert "market_session_open" in st_data

    # 2. POST /alerts/scheduler/pause
    res_pause = client.post(
        "/api/v1/alerts/scheduler/pause",
        json={"operator": "admin", "reason": "System Maintenance"},
        headers=auth_headers,
    )
    assert res_pause.status_code == 200
    assert res_pause.json()["is_paused"] is True

    # Verify audit log was created
    audit = db_session.query(SystemAuditLog).filter(SystemAuditLog.event_type == "SCHEDULER_CONTROL").first()
    assert audit is not None
    assert "admin" in audit.source

    # 3. POST /alerts/scheduler/resume
    res_resume = client.post(
        "/api/v1/alerts/scheduler/resume",
        json={"operator": "admin", "reason": "Maintenance complete"},
        headers=auth_headers,
    )
    assert res_resume.status_code == 200
    assert res_resume.json()["is_paused"] is False

    # 4. POST /alerts/scheduler/trigger
    res_trigger = client.post(
        "/api/v1/alerts/scheduler/trigger",
        json={"force": True, "operator": "admin"},
        headers=auth_headers,
    )
    assert res_trigger.status_code == 200
    trig_data = res_trigger.json()
    assert trig_data["status"] in ["COMPLETED", "SKIPPED_OVERLAPPING", "SKIPPED_MULTI_PROCESS_LOCK"]
