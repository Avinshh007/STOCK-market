"""
Comprehensive Unit & Integration Tests for Phase 10:
Market Monitoring, Daily Automation & Intelligence Operations (Modules 17 & 18).
"""

import json
from datetime import datetime, timezone, timedelta
from typing import Generator
import pytest
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from backend.app.models.operations import (
    DailyMarketReport,
    TradingJournalEntry,
    SchedulerJobExecutionLog,
)
from backend.app.models.alerts import SchedulerProcessLock
from backend.app.models.risk import RiskProfile, RiskLimitUsage
from backend.app.schemas.operations import (
    TradingJournalEntryCreate,
    TradingJournalEntryUpdate,
)
from backend.app.services.operations.morning_prep_service import MorningPrepService
from backend.app.services.operations.intraday_monitor_service import IntradayMonitorService
from backend.app.services.operations.eod_summary_service import EODSummaryService
from backend.app.services.operations.prediction_tracker_service import PredictionTrackerService
from backend.app.services.operations.journal_service import TradingJournalService
from backend.app.services.operations.operations_health_service import OperationsHealthService
from backend.app.services.alerts.alert_scheduler_service import alert_scheduler
from backend.app.services.risk.risk_service import RiskService
from backend.app.services.auth.operator_auth_service import OperatorAuthService


# =====================================================================
# 1. MORNING MARKET PREPARATION WORKFLOW
# =====================================================================

def test_morning_prep_workflow_and_disclosures(db_session: Session):
    """Verifies that Morning Market Prep generates structured brief, disclosures, and persistent report."""
    report = MorningPrepService.generate_morning_brief(
        db=db_session,
        symbols=["NIFTY 50", "BANK NIFTY"],
        operator="TEST_OPERATOR",
        force_refresh=True,
    )

    assert report is not None
    assert report.report_type == "MORNING_BRIEF"
    assert "Morning Brief" in report.headline
    assert report.content_markdown is not None
    assert "# 🌅 Morning Market Brief" in report.content_markdown
    assert "GIFT Nifty" in report.content_markdown
    assert "NIFTY 50" in report.content_markdown
    assert report.provenance in ("REAL", "SIMULATED", "MIXED")

    payload = json.loads(report.structured_payload_json)
    assert "global_cues" in payload
    assert "instrument_analysis" in payload
    assert "NIFTY 50" in payload["instrument_analysis"]
    assert "BANK NIFTY" in payload["instrument_analysis"]
    assert "warnings" in payload


def test_morning_prep_idempotency_and_force_refresh(db_session: Session):
    """Verifies that subsequent calls return the existing session report unless force_refresh=True."""
    rep1 = MorningPrepService.generate_morning_brief(db=db_session, force_refresh=True)
    rep2 = MorningPrepService.generate_morning_brief(db=db_session, force_refresh=False)
    assert rep1.report_id == rep2.report_id

    rep3 = MorningPrepService.generate_morning_brief(db=db_session, force_refresh=True)
    assert rep3.report_id != rep1.report_id


# =====================================================================
# 2. INTRADAY MARKET MONITORING & PROVENANCE SAFETY
# =====================================================================

def test_intraday_monitor_cycle_execution(db_session: Session):
    """Tests executing a forced intraday monitoring cycle."""
    res = IntradayMonitorService.run_monitoring_cycle(db=db_session, force=True)

    assert res is not None
    assert res.symbols_monitored == ["NIFTY 50", "BANK NIFTY"]
    assert res.last_cycle_duration_ms >= 0.0
    assert res.data_freshness_status is not None


def test_intraday_monitor_outside_market_hours_without_force(db_session: Session):
    """Verifies that without force, outside market hours the cycle is gracefully skipped."""
    # When tested on a weekend or post-market timestamp, check_market_session returns False
    is_open, msg = IntradayMonitorService.check_market_session()
    if not is_open:
        res = IntradayMonitorService.run_monitoring_cycle(db=db_session, force=False)
        assert res.session_open is False
        assert res.alerts_dispatched_count == 0
        assert "Market closed" in res.session_message


# =====================================================================
# 3. OPERATIONAL MULTI-JOB SCHEDULER & DISTRIBUTED LOCKS
# =====================================================================

def test_scheduler_operational_jobs_registration():
    """Verifies all 7 operational jobs are registered in the scheduler."""
    jobs = alert_scheduler.list_jobs()
    job_ids = [j["job_id"] for j in jobs]

    assert "nse_market_alert_scan" in job_ids
    assert "morning_prep_job" in job_ids
    assert "market_open_init_job" in job_ids
    assert "news_global_refresh_job" in job_ids
    assert "eod_summary_job" in job_ids
    assert "evening_prediction_eval_job" in job_ids
    assert "daily_health_report_job" in job_ids
    assert len(jobs) >= 7


def test_scheduler_distributed_locking_multi_process(db_session: Session):
    """Tests distributed database lock coordination between concurrent workers."""
    lock_key = "test_custom_lock"

    # Worker 1 acquires lock
    acquired = alert_scheduler.acquire_distributed_lock(db=db_session, lease_seconds=60, lock_name=lock_key)
    assert acquired is True

    # Same worker can re-acquire / refresh
    reacquired = alert_scheduler.acquire_distributed_lock(db=db_session, lease_seconds=60, lock_name=lock_key)
    assert reacquired is True

    # Another worker attempting to acquire fails
    other_worker = alert_scheduler.worker_id
    alert_scheduler.worker_id = "competing_worker_process"
    denied = alert_scheduler.acquire_distributed_lock(db=db_session, lease_seconds=60, lock_name=lock_key)
    assert denied is False

    # Restore worker id and release
    alert_scheduler.worker_id = other_worker
    alert_scheduler.release_distributed_lock(db=db_session, lock_name=lock_key)

    # After release, other worker can acquire
    alert_scheduler.worker_id = "competing_worker_process"
    now_acq = alert_scheduler.acquire_distributed_lock(db=db_session, lease_seconds=60, lock_name=lock_key)
    assert now_acq is True

    alert_scheduler.release_distributed_lock(db=db_session, lock_name=lock_key)
    alert_scheduler.worker_id = other_worker


def test_scheduler_manual_job_trigger_and_logging(db_session: Session):
    """Tests manually triggering operational jobs and recording execution logs."""
    res_prep = alert_scheduler.trigger_job("morning_prep_job", db=db_session, force=True)
    assert res_prep["status"] == "SUCCESS"

    res_init = alert_scheduler.trigger_job("market_open_init_job", db=db_session, force=True)
    assert res_init["status"] == "SUCCESS"

    res_news = alert_scheduler.trigger_job("news_global_refresh_job", db=db_session, force=True)
    assert res_news["status"] == "SUCCESS"

    # Verify logs created in database
    logs = (
        db_session.query(SchedulerJobExecutionLog)
        .filter(SchedulerJobExecutionLog.job_id.in_(["morning_prep_job", "market_open_init_job", "news_global_refresh_job"]))
        .all()
    )
    assert len(logs) >= 3
    for log in logs:
        assert log.status == "SUCCESS"
        assert log.duration_ms is not None
        assert log.started_at is not None


# =====================================================================
# 4. EVENING MARKET SUMMARY (EOD)
# =====================================================================

def test_eod_summary_generation_and_bias_alignment(db_session: Session):
    """Verifies that EOD summary compiles OHLC, options changes, and bias vs actual verdict."""
    eod = EODSummaryService.generate_eod_summary(
        db=db_session,
        symbols=["NIFTY 50", "BANK NIFTY"],
        operator="TEST_OPERATOR",
        force_refresh=True,
    )

    assert eod is not None
    assert eod.report_type == "EOD_SUMMARY"
    assert "EOD Summary" in eod.headline
    assert "# 🌆 Evening Market Summary" in eod.content_markdown
    assert "Benchmark Indices Session Overview" in eod.content_markdown

    payload = json.loads(eod.structured_payload_json)
    assert "instruments" in payload
    assert "NIFTY 50" in payload["instruments"]
    nifty_info = payload["instruments"]["NIFTY 50"]
    assert "ohlc" in nifty_info
    assert "directional_alignment_verdict" in nifty_info
    assert nifty_info["directional_alignment_verdict"] in (
        "ALIGNED_BULLISH", "ALIGNED_BEARISH", "MISALIGNED", "NEUTRAL_RANGEBOUND", "NEUTRAL_CONTAINED"
    )


# =====================================================================
# 5. PREDICTION VS ACTUAL MULTI-HORIZON EVALUATION
# =====================================================================

def test_prediction_tracker_insufficient_data_handling(db_session: Session):
    """Verifies that prediction evaluator marks missing candles as INSUFFICIENT_DATA and excludes them from incorrect counts."""
    eval_res = PredictionTrackerService.run_daily_prediction_evaluation(
        db=db_session,
        symbols=["NIFTY 50"],
        horizons=["5m", "15m", "1d"],
        persist=False,
    )

    assert eval_res is not None
    assert "per_symbol_results" in eval_res
    nifty_res = eval_res["per_symbol_results"]["NIFTY 50"]
    assert "total_observations" in nifty_res
    assert "evaluable_observations" in nifty_res
    assert "insufficient_data_observations" in nifty_res

    # Check guardrail invariants
    assert eval_res["guardrail_verification"]["insufficient_data_classified_as_incorrect"] is False
    assert eval_res["guardrail_verification"]["insufficient_data_status"] == "EXCLUDED_FROM_DENOMINATOR"


# =====================================================================
# 6. DAILY TRADING JOURNAL (HYPOTHETICAL REVIEW)
# =====================================================================

def test_trading_journal_crud_and_exposure_release(db_session: Session):
    """Verifies creating, updating, and closing hypothetical trade entries with exposure release."""
    # Ensure active risk profile
    RiskService.seed_risk_if_empty(db_session)
    usage_before = RiskService.get_or_create_daily_usage(db_session)
    usage_before.current_open_positions_count = 1
    usage_before.current_total_exposure = 24500.0 * 25
    db_session.commit()

    # 1. Create entry
    create_payload = TradingJournalEntryCreate(
        symbol="NIFTY 50",
        direction="LONG",
        proposed_entry_price=24500.0,
        executed_entry_price=24500.0,
        stop_loss_price=24400.0,
        target_price=24700.0,
        quantity=25,
        lot_size=25,
        technical_setup_notes="Test bullish CPR bounce",
    )
    entry = TradingJournalService.create_entry(db=db_session, payload=create_payload)

    assert entry.entry_id.startswith("jrn_")
    assert entry.is_hypothetical is True
    assert entry.provenance == "SIMULATED"
    assert entry.status == "PROPOSED"
    assert entry.realized_pnl is None

    # 2. Update entry to CLOSED_PAPER with target exit
    update_payload = TradingJournalEntryUpdate(
        status="CLOSED_PAPER",
        exit_price=24700.0,
        exit_reason="TARGET",
        lessons_learned="Exited cleanly at target.",
    )
    updated = TradingJournalService.update_entry(
        db=db_session,
        entry_id=entry.entry_id,
        payload=update_payload,
    )

    assert updated is not None
    assert updated.status == "CLOSED_PAPER"
    assert updated.exit_price == 24700.0
    # Long trade P&L: (24700 - 24500) * 25 = 200 * 25 = 5000.0
    assert updated.realized_pnl == 5000.0
    assert updated.return_pct == pytest.approx(0.82, 0.05)

    # 3. Verify that Risk Limit Usage position count and exposure were released
    usage_after = RiskService.get_or_create_daily_usage(db_session)
    assert usage_after.current_open_positions_count == 0
    assert usage_after.current_total_exposure == 0.0
    assert usage_after.simulated_realized_pnl == 5000.0


def test_trading_journal_summary_metrics(db_session: Session):
    """Tests aggregate journal performance metrics."""
    # Create two closed paper trades
    t1 = TradingJournalService.create_entry(
        db=db_session,
        payload=TradingJournalEntryCreate(
            symbol="NIFTY 50",
            direction="LONG",
            proposed_entry_price=24500.0,
            executed_entry_price=24500.0,
            stop_loss_price=24400.0,
            target_price=24600.0,
            quantity=25,
        ),
    )
    TradingJournalService.update_entry(
        db=db_session,
        entry_id=t1.entry_id,
        payload=TradingJournalEntryUpdate(status="CLOSED_PAPER", exit_price=24600.0, exit_reason="TARGET"),
    )

    t2 = TradingJournalService.create_entry(
        db=db_session,
        payload=TradingJournalEntryCreate(
            symbol="BANK NIFTY",
            direction="LONG",
            proposed_entry_price=52000.0,
            executed_entry_price=52000.0,
            stop_loss_price=51900.0,
            target_price=52200.0,
            quantity=15,
        ),
    )
    TradingJournalService.update_entry(
        db=db_session,
        entry_id=t2.entry_id,
        payload=TradingJournalEntryUpdate(status="CLOSED_PAPER", exit_price=51900.0, exit_reason="STOP_LOSS"),
    )

    summary = TradingJournalService.get_summary(db=db_session)

    assert summary is not None
    assert summary.total_trades == 2
    assert summary.closed_trades == 2
    assert summary.winning_trades == 1
    assert summary.losing_trades == 1
    assert summary.win_rate_pct == 50.0
    assert summary.total_realized_pnl == (24600.0 - 24500.0) * 25 + (51900.0 - 52000.0) * 15
    assert "HYPOTHETICAL SIMULATED PAPER ASSESSMENTS" in summary.disclaimer


# =====================================================================
# 7. OPERATIONS SYSTEM HEALTH AUDIT
# =====================================================================

def test_operations_system_health_audit(db_session: Session):
    """Verifies end-to-end system operations health audit."""
    health = OperationsHealthService.audit_system_health(db=db_session)

    assert health is not None
    assert health.status in ("HEALTHY", "DEGRADED", "CRITICAL")
    assert health.database["status"] == "HEALTHY"
    assert health.scheduler["is_running"] is not None
    assert health.market_feed["status"] in ("CONNECTED", "DISCONNECTED")
    assert health.safety_controls["trading_system_enabled"] is not None


# =====================================================================
# 8. REST API ENDPOINTS & OPERATOR AUTHENTICATION
# =====================================================================

def test_operations_api_unauthenticated_mutation_rejected(client: TestClient):
    """Verifies that mutating operations endpoints reject unauthenticated requests with 401."""
    # 1. Generate morning brief without auth
    res_mb = client.post("/api/v1/operations/morning-brief/generate", json={"force_refresh": True})
    assert res_mb.status_code == 401

    # 2. Trigger job without auth
    res_trig = client.post("/api/v1/operations/jobs/morning_prep_job/trigger")
    assert res_trig.status_code == 401

    # 3. Create journal entry without auth
    res_jrn = client.post("/api/v1/operations/journal", json={
        "symbol": "NIFTY 50", "direction": "LONG", "proposed_entry_price": 24500.0,
        "stop_loss_price": 24400.0, "target_price": 24700.0, "quantity": 25
    })
    assert res_jrn.status_code == 401


def test_operations_api_authenticated_workflow(client: TestClient, db_session: Session):
    """Verifies end-to-end authenticated API workflow for operations."""
    # 1. Log in as operator
    login_res = client.post("/api/v1/auth/operator/login", json={
        "username": "admin",
        "password": "MarketAnalyzerAdmin2026!",
    })
    assert login_res.status_code == 200
    token = login_res.json()["token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. GET public read endpoints
    res_mb_latest = client.get("/api/v1/operations/morning-brief/latest")
    assert res_mb_latest.status_code == 200

    res_eod_latest = client.get("/api/v1/operations/eod-summary/latest")
    assert res_eod_latest.status_code == 200

    res_jobs = client.get("/api/v1/operations/jobs")
    assert res_jobs.status_code == 200
    assert len(res_jobs.json()) >= 7

    res_health = client.get("/api/v1/operations/system-health")
    assert res_health.status_code == 200

    # 3. Trigger operational job with operator token
    res_trig = client.post("/api/v1/operations/jobs/daily_health_report_job/trigger?force=true", headers=headers)
    assert res_trig.status_code == 200
    assert res_trig.json()["status"] == "SUCCESS"

    # 4. Create and Update Journal Entry with operator token
    create_res = client.post(
        "/api/v1/operations/journal",
        json={
            "symbol": "BANK NIFTY",
            "direction": "SHORT",
            "proposed_entry_price": 52000.0,
            "stop_loss_price": 52200.0,
            "target_price": 51600.0,
            "quantity": 15,
            "technical_setup_notes": "API test short setup",
        },
        headers=headers,
    )
    assert create_res.status_code == 201
    entry_id = create_res.json()["entry_id"]

    update_res = client.put(
        f"/api/v1/operations/journal/{entry_id}",
        json={
            "status": "CLOSED_PAPER",
            "exit_price": 51600.0,
            "exit_reason": "TARGET",
            "lessons_learned": "Perfect 1:2 R:R execution",
        },
        headers=headers,
    )
    assert update_res.status_code == 200
    # Short trade: (52000 - 51600) * 15 = 400 * 15 = 6000.0
    assert update_res.json()["realized_pnl"] == 6000.0
