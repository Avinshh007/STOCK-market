"""
Operations Health and System Telemetry Service (Module 18).
Aggregates end-to-end system health across database, operational scheduler jobs,
market data feeds, data freshness, and safety guardrails.
"""

import time
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from typing import Dict, Any, List
from sqlalchemy.orm import Session
from sqlalchemy import text, desc

from backend.app.core.logging import app_logger
from backend.app.schemas.operations import OperationsHealthSummary
from backend.app.models.operations import SchedulerJobExecutionLog
from backend.app.models.alerts import AlertEvent
from backend.app.models.risk import SafetyControlState
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.simulated_feed_service import simulated_feed

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")


class OperationsHealthService:
    """Consolidates system-wide health and operations telemetry."""

    @classmethod
    def audit_system_health(cls, db: Session) -> OperationsHealthSummary:
        """Audits database, scheduler, feed, and safety guardrails."""
        now_utc = datetime.now(timezone.utc)
        warnings: List[str] = []
        status = "HEALTHY"

        # 1. Database Health Check
        db_start = time.perf_counter()
        db_status = "HEALTHY"
        db_latency_ms = 0.0
        try:
            db.execute(text("SELECT 1")).scalar()
            db_latency_ms = round((time.perf_counter() - db_start) * 1000.0, 2)
        except Exception as e:
            db_status = "DISCONNECTED"
            status = "CRITICAL"
            warnings.append(f"Database error: {e}")

        # 2. Feed Health Check
        feed_running = getattr(simulated_feed, "is_running", True)
        feed_status = "CONNECTED" if feed_running else "DISCONNECTED"
        if not feed_running:
            status = "DEGRADED" if status != "CRITICAL" else status
            warnings.append("Market data feed is currently disconnected.")

        # 3. Data Freshness Check
        freshness_status = "FRESH"
        provenance = "SIMULATED"
        try:
            from backend.app.models.market_data import MarketCandle
            last_candle = db.query(MarketCandle).order_by(MarketCandle.timestamp.desc()).first()
            last_ts = last_candle.timestamp if last_candle else None
            fresh_eval = DataFreshnessService.evaluate_freshness("CANDLES_HTF", last_ts)
            freshness_status = fresh_eval.status
            provenance = "SIMULATED" if (last_candle and last_candle.is_simulated) else "REAL"
            if freshness_status == "STALE":
                if status == "HEALTHY":
                    status = "DEGRADED"
                warnings.append("Market data feeds are reporting stale timestamps.")
        except Exception as fresh_err:
            warnings.append(f"Data freshness check failed: {fresh_err}")

        # 4. Safety Controls & Kill Switch Check
        safety_rec = db.query(SafetyControlState).first()
        is_safe = True
        kill_active = False
        if safety_rec:
            kill_active = safety_rec.is_kill_switch_active
            is_safe = not kill_active and not safety_rec.pause_risk_assessment
            if kill_active or not is_safe:
                if status == "HEALTHY":
                    status = "DEGRADED"
                warnings.append("Emergency safety kill-switch is currently ENGAGED." if kill_active else "Risk assessment is PAUSED.")

        # 5. Recent Job Execution Failures
        recent_failures = (
            db.query(SchedulerJobExecutionLog)
            .filter(SchedulerJobExecutionLog.status == "FAILED")
            .order_by(desc(SchedulerJobExecutionLog.started_at))
            .limit(10)
            .all()
        )
        fail_count = len(recent_failures)
        if fail_count > 0:
            if status == "HEALTHY":
                status = "DEGRADED"
            warnings.append(f"Detected {fail_count} recent scheduled job execution failures.")

        # 6. Alerts Today
        start_of_day_utc = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
        alerts_count = db.query(AlertEvent).filter(AlertEvent.detection_timestamp >= start_of_day_utc).count()

        # 7. Scheduler Service Telemetry
        from backend.app.services.alerts.alert_scheduler_service import alert_scheduler
        sched_status = alert_scheduler.get_status()

        return OperationsHealthSummary(
            status=status,
            timestamp=now_utc,
            database={
                "status": db_status,
                "latency_ms": db_latency_ms,
            },
            scheduler=sched_status,
            market_feed={
                "status": feed_status,
                "is_running": feed_running,
            },
            data_freshness={
                "status": freshness_status,
                "provenance": provenance,
            },
            safety_controls={
                "trading_system_enabled": is_safe,
                "kill_switch_active": kill_active,
            },
            recent_job_failures=fail_count,
            alerts_today=alerts_count,
            warnings=warnings,
        )
