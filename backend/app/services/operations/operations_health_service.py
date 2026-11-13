"""
Operations Health and System Telemetry Service (Module 18).
Aggregates end-to-end system health across database, operational scheduler jobs,
market data feeds, data freshness, and safety guardrails.
"""

import time
import shutil
from pathlib import Path
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import text, desc

from backend.app.core.config import settings
from backend.app.core.database import get_database_telemetry
from backend.app.core.logging import app_logger
from backend.app.schemas.operations import OperationsHealthSummary, MonitoringDashboardResponse
from backend.app.models.operations import SchedulerJobExecutionLog
from backend.app.models.alerts import AlertEvent
from backend.app.models.risk import SafetyControlState, RiskLimitUsage, RiskProfile
from backend.app.models.system import SystemAuditLog
from backend.app.models.instrument import Instrument
from backend.app.models.news import NewsArticle
from backend.app.models.paper_trading import SimulatedPosition
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.simulated_feed_service import simulated_feed
from backend.app.services.backup_service import DatabaseBackupService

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

    @classmethod
    def get_operational_monitoring_dashboard(cls, db: Session) -> MonitoringDashboardResponse:
        """
        Aggregates the 14 operational dimensions for production observability:
        1. Backend service status & configuration
        2. Frontend status & network bindings
        3. Database health, engine type, WAL mode & size
        4. Operational background scheduler health & registered jobs
        5. WebSocket connection manager telemetry
        6. Market data freshness & provenance
        7. Authoritative instrument master health
        8. News ingestion & sentiment feed status
        9. Background job failures in last 24h
        10. API and system error audit events in last 24h
        11. Host filesystem disk usage & capacity
        12. Automated database backup inventory & integrity
        13. Active simulated trading positions & open exposure
        14. Risk & Safety kill-switch status & limit usage
        """
        now_utc = datetime.now(timezone.utc)
        since_24h_utc = now_utc - timedelta(hours=24)
        start_of_day_utc = now_utc.replace(hour=0, minute=0, second=0, microsecond=0)
        warnings: List[str] = []

        # 1. Backend Status
        backend_info = {
            "version": settings.VERSION,
            "environment": settings.ENVIRONMENT,
            "host": settings.BACKEND_HOST,
            "port": settings.BACKEND_PORT,
            "debug": settings.DEBUG,
            "status": "OPERATIONAL",
        }

        # 2. Frontend Status
        frontend_info = {
            "port": settings.FRONTEND_PORT,
            "api_base_url": settings.FRONTEND_API_BASE_URL,
            "ws_base_url": settings.FRONTEND_WS_BASE_URL,
            "allowed_origins": settings.ALLOWED_ORIGINS,
            "cors_regex": settings.ALLOWED_ORIGINS_REGEX,
            "status": "CONFIGURED",
        }

        # 3. Database Telemetry
        db_telemetry = get_database_telemetry(db)
        db_start = time.perf_counter()
        try:
            db.execute(text("SELECT 1")).scalar()
            db_telemetry["latency_ms"] = round((time.perf_counter() - db_start) * 1000.0, 2)
            db_telemetry["status"] = "HEALTHY"
        except Exception as exc:
            db_telemetry["status"] = "DISCONNECTED"
            db_telemetry["error"] = str(exc)
            warnings.append(f"Database error: {exc}")

        # 4. Background Operational Scheduler
        from backend.app.services.alerts.alert_scheduler_service import alert_scheduler
        sched_status = alert_scheduler.get_status()
        sched_jobs = alert_scheduler.list_jobs()
        scheduler_info = {
            "is_running": sched_status["is_running"],
            "is_paused": sched_status["is_paused"],
            "execution_count": sched_status["execution_count"],
            "market_session_open": sched_status["market_session_open"],
            "market_session_message": sched_status["market_session_message"],
            "registered_jobs_count": len(sched_jobs),
            "jobs": sched_jobs,
        }

        # 5. WebSocket Telemetry
        active_ws_clients = len(getattr(simulated_feed, "_clients", set()))
        ws_info = {
            "active_connections": active_ws_clients,
            "feed_status": getattr(simulated_feed, "connection_status", "disconnected"),
            "feed_running": getattr(simulated_feed, "is_running", False),
            "last_tick_at": (
                simulated_feed.last_tick_at.isoformat()
                if getattr(simulated_feed, "last_tick_at", None)
                else None
            ),
        }

        # 6. Market Data Freshness
        freshness_status = "FRESH"
        provenance = "SIMULATED"
        last_candle_iso = None
        try:
            from backend.app.models.market_data import MarketCandle
            last_candle = db.query(MarketCandle).order_by(MarketCandle.timestamp.desc()).first()
            if last_candle:
                last_candle_iso = last_candle.timestamp.isoformat() if last_candle.timestamp else None
                fresh_eval = DataFreshnessService.evaluate_freshness("CANDLES_HTF", last_candle.timestamp)
                freshness_status = fresh_eval.status
                provenance = "SIMULATED" if last_candle.is_simulated else "REAL"
                if freshness_status == "STALE":
                    warnings.append("Market candle feeds are STALE.")
        except Exception as fresh_err:
            freshness_status = "UNKNOWN"
            warnings.append(f"Data freshness check error: {fresh_err}")

        data_freshness_info = {
            "status": freshness_status,
            "provenance": provenance,
            "last_candle_timestamp": last_candle_iso,
        }

        # 7. Instrument Master Telemetry
        inst_total = db.query(Instrument).count()
        inst_eq = db.query(Instrument).filter(Instrument.asset_type.in_(["STOCK", "INDEX"])).count()
        inst_deriv = db.query(Instrument).filter(Instrument.asset_type.in_(["OPTION", "FUTURE"])).count()
        instrument_info = {
            "total_instruments": inst_total,
            "active_instruments": inst_total,
            "equity_count": inst_eq,
            "derivative_count": inst_deriv,
            "status": "HEALTHY" if inst_total > 0 else "EMPTY_CATALOG",
        }

        # 8. News Intelligence Feeds
        news_total = db.query(NewsArticle).count()
        news_today = db.query(NewsArticle).filter(NewsArticle.published_at >= start_of_day_utc).count()
        news_info = {
            "total_articles": news_total,
            "articles_today": news_today,
            "claude_model": settings.CLAUDE_MODEL,
            "sentiment_engine": "ACTIVE",
        }

        # 9. Background Job Failures in Last 24 Hours (excluding test/diagnostic suite injections)
        failed_jobs_query = (
            db.query(SchedulerJobExecutionLog)
            .filter(
                SchedulerJobExecutionLog.status == "FAILED",
                SchedulerJobExecutionLog.triggered_by.notin_(["TEST", "DIAGNOSTIC"]),
                SchedulerJobExecutionLog.started_at >= since_24h_utc,
            )
            .order_by(desc(SchedulerJobExecutionLog.started_at))
        )
        failed_jobs_count = failed_jobs_query.count()
        recent_failed = [
            {
                "job_id": j.job_id,
                "job_name": j.job_name,
                "started_at": j.started_at.isoformat() if j.started_at else None,
                "error_message": j.error_message,
                "triggered_by": j.triggered_by,
            }
            for j in failed_jobs_query.limit(5).all()
        ]
        if failed_jobs_count > 0:
            warnings.append(f"{failed_jobs_count} scheduled job failures in the last 24 hours.")

        # 10. API & System Error Audits in Last 24 Hours
        api_errors_count = (
            db.query(SystemAuditLog)
            .filter(
                SystemAuditLog.level.in_(["ERROR", "CRITICAL"]),
                SystemAuditLog.created_at >= since_24h_utc,
            )
            .count()
        )
        if api_errors_count > 0:
            warnings.append(f"{api_errors_count} error events logged in the last 24 hours.")

        # 11. Host Filesystem Disk Space Usage
        try:
            total_b, used_b, free_b = shutil.disk_usage(Path(settings.PROJECT_ROOT))
            disk_total_gb = round(total_b / (1024 ** 3), 2)
            disk_used_gb = round(used_b / (1024 ** 3), 2)
            disk_free_gb = round(free_b / (1024 ** 3), 2)
            disk_pct_used = round((used_b / total_b) * 100.0, 1)
            disk_status = "HEALTHY" if disk_pct_used < 90.0 else "WARNING"
            if disk_pct_used >= 95.0:
                disk_status = "CRITICAL"
                warnings.append(f"Host disk space critically low: {disk_free_gb} GB free ({disk_pct_used}% used).")
        except Exception as disk_err:
            disk_total_gb = disk_used_gb = disk_free_gb = disk_pct_used = 0.0
            disk_status = "ERROR"
            warnings.append(f"Disk telemetry failed: {disk_err}")

        disk_info = {
            "status": disk_status,
            "total_gb": disk_total_gb,
            "used_gb": disk_used_gb,
            "free_gb": disk_free_gb,
            "percent_used": disk_pct_used,
        }

        # 12. Database Backups Telemetry
        backups_list = DatabaseBackupService.list_backups()
        latest_backup = backups_list[0] if backups_list else None
        backups_info = {
            "total_backups": len(backups_list),
            "latest_backup_filename": latest_backup["filename"] if latest_backup else None,
            "latest_backup_created_at": latest_backup["created_at"] if latest_backup else None,
            "latest_backup_size_mb": latest_backup["size_mb"] if latest_backup else None,
            "retention_days": settings.BACKUP_RETENTION_DAYS,
            "max_count": settings.BACKUP_MAX_COUNT,
            "status": "CONFIGURED" if len(backups_list) > 0 else "NO_BACKUPS_FOUND",
        }

        # 13. Simulated Trading Positions & Exposure
        open_positions = (
            db.query(SimulatedPosition)
            .filter(SimulatedPosition.status == "OPEN")
            .all()
        )
        active_pos_count = len(open_positions)
        total_open_exposure = sum(abs(p.quantity * (p.current_market_price or p.entry_price)) for p in open_positions)

        # 14. Risk & Safety Guardrails
        safety_rec = db.query(SafetyControlState).first()
        is_safe = True
        kill_active = False
        pause_risk = False
        if safety_rec:
            kill_active = safety_rec.is_kill_switch_active
            pause_risk = safety_rec.pause_risk_assessment
            is_safe = not kill_active and not pause_risk
            if kill_active:
                warnings.append("Emergency safety kill-switch is currently ENGAGED.")
            if pause_risk:
                warnings.append("Risk assessment is currently PAUSED.")

        risk_profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()
        capital = risk_profile.simulated_capital if risk_profile else 100_000.0
        max_exposure_pct = risk_profile.max_total_exposure_pct if risk_profile else 75.0
        max_exposure = (capital * max_exposure_pct) / 100.0
        max_daily_loss = (capital * (risk_profile.max_daily_loss_pct if risk_profile else 2.0)) / 100.0

        risk_usage = db.query(RiskLimitUsage).first()
        curr_exposure = risk_usage.current_total_exposure if risk_usage else 0.0
        util_pct = round((curr_exposure / max_exposure) * 100.0, 2) if max_exposure > 0 else 0.0
        daily_loss = risk_usage.simulated_realized_pnl if risk_usage else 0.0

        risk_safety_info = {
            "trading_system_enabled": is_safe,
            "kill_switch_active": kill_active,
            "risk_assessment_paused": pause_risk,
            "max_total_exposure": max_exposure,
            "current_total_exposure": curr_exposure,
            "exposure_utilization_pct": util_pct,
            "daily_realized_loss": daily_loss,
            "max_daily_loss": max_daily_loss,
        }

        # Overall System Status Synthesis
        if kill_active or db_telemetry.get("status") != "HEALTHY" or disk_status == "CRITICAL":
            overall_status = "CRITICAL"
        elif pause_risk or failed_jobs_count > 0 or freshness_status == "STALE" or disk_status == "WARNING":
            overall_status = "DEGRADED"
        else:
            overall_status = "OPERATIONAL"

        return MonitoringDashboardResponse(
            timestamp=now_utc,
            overall_status=overall_status,
            backend=backend_info,
            frontend=frontend_info,
            database=db_telemetry,
            scheduler=scheduler_info,
            websocket=ws_info,
            data_freshness=data_freshness_info,
            instrument_master=instrument_info,
            news_intelligence=news_info,
            failed_jobs_24h=failed_jobs_count,
            recent_failed_jobs=recent_failed,
            api_errors_24h=api_errors_count,
            host_disk_usage=disk_info,
            database_backups=backups_info,
            active_simulated_positions=active_pos_count,
            simulated_open_exposure=round(total_open_exposure, 2),
            risk_and_safety=risk_safety_info,
            warnings=warnings,
        )
