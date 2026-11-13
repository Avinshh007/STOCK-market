"""
Background Operational Scheduler Service (Modules 15, 16, 17 & 18).
Provides reliable, non-overlapping background execution of real-time alert evaluation,
morning market preparation, intraday monitoring, EOD market summaries,
and multi-horizon prediction accuracy evaluation during official NSE trading hours.
Respects Asia/Kolkata timezone, calendar holidays, data feed health, and multi-process distributed locking.
"""

import os
import uuid
import time
import json
import threading
from datetime import datetime, timezone, date, timedelta
from zoneinfo import ZoneInfo
from typing import Optional, Dict, Any, Tuple, List
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from backend.app.core.database import SessionLocal
from backend.app.core.logging import app_logger
from backend.app.services.calendar_service import NSEExpiryCalendarProvider
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.alerts.lifecycle_manager import AlertLifecycleManager
from backend.app.services.simulated_feed_service import simulated_feed
from backend.app.models.alerts import SchedulerProcessLock
from backend.app.models.operations import SchedulerJobExecutionLog

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")


class AlertSchedulerService:
    """
    Singleton service managing the background operational scheduler lifecycle.
    Guarantees single process-wide scheduler, non-overlapping executions,
    distributed database locking, and execution audit telemetry.
    """

    JOB_ID = "nse_market_alert_scan"
    MORNING_PREP_JOB_ID = "morning_prep_job"
    MARKET_OPEN_JOB_ID = "market_open_init_job"
    INTRADAY_SCAN_JOB_ID = "intraday_scan_job"
    NEWS_GLOBAL_REFRESH_JOB_ID = "news_global_refresh_job"
    EOD_SUMMARY_JOB_ID = "eod_summary_job"
    EVENING_PREDICTION_EVAL_JOB_ID = "evening_prediction_eval_job"
    DAILY_HEALTH_REPORT_JOB_ID = "daily_health_report_job"
    PAPER_STRATEGY_SCAN_JOB_ID = "paper_strategy_scan_job"
    PAPER_EOD_SQUAREOFF_JOB_ID = "paper_eod_squareoff_job"
    DATABASE_BACKUP_JOB_ID = "database_backup_job"

    def __init__(self, interval_seconds: int = 60):
        self.interval_seconds = interval_seconds
        self.worker_id = f"worker_{os.getpid()}_{uuid.uuid4().hex[:8]}"
        self._scheduler = BackgroundScheduler(
            timezone=KOLKATA_TZ,
            job_defaults={
                "coalesce": True,
                "max_instances": 1,
                "misfire_grace_time": 300,
            },
        )
        self._lock = threading.RLock()
        self._scan_lock = threading.Lock()
        self._job_locks: Dict[str, threading.Lock] = {
            self.JOB_ID: self._scan_lock,
            self.MORNING_PREP_JOB_ID: threading.Lock(),
            self.MARKET_OPEN_JOB_ID: threading.Lock(),
            self.NEWS_GLOBAL_REFRESH_JOB_ID: threading.Lock(),
            self.EOD_SUMMARY_JOB_ID: threading.Lock(),
            self.EVENING_PREDICTION_EVAL_JOB_ID: threading.Lock(),
            self.DAILY_HEALTH_REPORT_JOB_ID: threading.Lock(),
            self.PAPER_STRATEGY_SCAN_JOB_ID: threading.Lock(),
            self.PAPER_EOD_SQUAREOFF_JOB_ID: threading.Lock(),
            self.DATABASE_BACKUP_JOB_ID: threading.Lock(),
        }
        self.calendar_provider = NSEExpiryCalendarProvider()

        self.is_running = False
        self.is_paused = False
        self.execution_count = 0
        self.last_successful_run: Optional[datetime] = None
        self.last_failed_run: Optional[datetime] = None
        self.last_error: Optional[str] = None
        self.total_alerts_dispatched = 0
        self.total_alerts_expired = 0
        self.target_symbols = ["NIFTY 50", "BANK NIFTY"]
        self.job_stats: Dict[str, Dict[str, Any]] = {}

    def acquire_distributed_lock(
        self, db: Any, lease_seconds: int = 120, lock_name: Optional[str] = None
    ) -> bool:
        """
        Database-backed distributed lock coordination.
        Ensures that across multiple FastAPI workers/processes, only one worker
        holds the active execution lease for a specific job at any given time.
        """
        lock_key = lock_name or self.JOB_ID
        now_utc = datetime.now(timezone.utc)
        expires_at = now_utc + timedelta(seconds=lease_seconds)

        try:
            lock = db.query(SchedulerProcessLock).filter(
                SchedulerProcessLock.lock_name == lock_key
            ).first()

            if not lock:
                lock = SchedulerProcessLock(
                    lock_name=lock_key,
                    holder_id=self.worker_id,
                    acquired_at=now_utc,
                    expires_at=expires_at,
                    heartbeat_at=now_utc,
                )
                db.add(lock)
                db.commit()
                return True

            lock_exp = lock.expires_at if lock.expires_at.tzinfo else lock.expires_at.replace(tzinfo=timezone.utc)
            if lock_exp <= now_utc or lock.holder_id == self.worker_id:
                lock.holder_id = self.worker_id
                lock.acquired_at = now_utc
                lock.expires_at = expires_at
                lock.heartbeat_at = now_utc
                db.commit()
                return True

            app_logger.warning(
                "Multi-process coordination: Lock '{}' held by process '{}' until {}.",
                lock_key, lock.holder_id, lock.expires_at.isoformat()
            )
            return False
        except Exception as exc:
            app_logger.error("Failed to acquire distributed lock '{}': {}", lock_key, exc)
            db.rollback()
            return False

    def release_distributed_lock(self, db: Any, lock_name: Optional[str] = None) -> None:
        """Releases the database distributed lock if held by this worker process."""
        lock_key = lock_name or self.JOB_ID
        try:
            lock = db.query(SchedulerProcessLock).filter(
                SchedulerProcessLock.lock_name == lock_key,
                SchedulerProcessLock.holder_id == self.worker_id,
            ).first()
            if lock:
                db.delete(lock)
                db.commit()
        except Exception as exc:
            app_logger.error("Failed to release distributed lock '{}': {}", lock_key, exc)
            db.rollback()

    def check_market_session(self, current_dt: Optional[datetime] = None) -> Tuple[bool, str]:
        """
        Validates whether current timestamp falls within active NSE trading hours
        (09:15 to 15:30 IST on non-holiday weekdays).
        """
        now_kol = current_dt.astimezone(KOLKATA_TZ) if current_dt else datetime.now(KOLKATA_TZ)
        today = now_kol.date()

        if self.calendar_provider.is_trading_holiday(today):
            if today.weekday() >= 5:
                return False, f"Market closed: Weekend ({today.strftime('%A')})"
            return False, f"Market closed: NSE Trading Holiday ({today.isoformat()})"

        market_open_min = 9 * 60 + 15   # 09:15 IST
        market_close_min = 15 * 60 + 30 # 15:30 IST
        curr_min = now_kol.hour * 60 + now_kol.minute

        if curr_min < market_open_min:
            return False, f"Market closed: Pre-market ({now_kol.strftime('%H:%M:%S')} < 09:15 IST)"
        if curr_min > market_close_min:
            return False, f"Market closed: Post-market ({now_kol.strftime('%H:%M:%S')} > 15:30 IST)"

        return True, f"Market is OPEN (Session {now_kol.strftime('%H:%M:%S')} IST)"

    def is_trading_day(self, current_dt: Optional[datetime] = None) -> Tuple[bool, str]:
        """Validates whether current date is a valid trading weekday."""
        now_kol = current_dt.astimezone(KOLKATA_TZ) if current_dt else datetime.now(KOLKATA_TZ)
        today = now_kol.date()
        if self.calendar_provider.is_trading_holiday(today):
            if today.weekday() >= 5:
                return False, f"Holiday: Weekend ({today.strftime('%A')})"
            return False, f"Holiday: NSE Trading Holiday ({today.isoformat()})"
        return True, "Trading Day"

    def _log_job_execution(
        self,
        db: Any,
        job_id: str,
        job_name: str,
        status: str,
        triggered_by: str,
        started_at: datetime,
        completed_at: Optional[datetime] = None,
        duration_ms: Optional[float] = None,
        items_processed: int = 0,
        result_summary: Optional[Dict[str, Any]] = None,
        error_message: Optional[str] = None,
    ) -> None:
        """Persists job execution telemetry log."""
        try:
            exec_uid = f"exec_{uuid.uuid4().hex[:12]}"
            log = SchedulerJobExecutionLog(
                execution_id=exec_uid,
                job_id=job_id,
                job_name=job_name,
                status=status,
                triggered_by=triggered_by,
                started_at=started_at,
                completed_at=completed_at or datetime.now(timezone.utc),
                duration_ms=duration_ms,
                items_processed=items_processed,
                result_summary=json.dumps(result_summary, default=str) if result_summary else None,
                error_message=error_message,
                worker_id=self.worker_id,
            )
            db.add(log)
            db.commit()

            # Update in-memory telemetry
            self.job_stats[job_id] = {
                "last_run": completed_at or datetime.now(timezone.utc),
                "last_status": status,
                "execution_count": self.job_stats.get(job_id, {}).get("execution_count", 0) + 1,
            }
        except Exception as log_err:
            app_logger.error("Failed to log job execution for {}: {}", job_id, log_err)
            try:
                db.rollback()
            except Exception:
                pass

    def start_scheduler(self) -> None:
        """Starts the APScheduler and registers all 7 operational jobs."""
        with self._lock:
            if self.is_running:
                app_logger.info("AlertSchedulerService is already running.")
                return

            # 1. Primary Market Alert Scan Job (every 60s)
            if not self._scheduler.get_job(self.JOB_ID):
                self._scheduler.add_job(
                    func=self._scheduled_task_wrapper,
                    trigger=IntervalTrigger(seconds=self.interval_seconds, timezone=KOLKATA_TZ),
                    id=self.JOB_ID,
                    name="NSE Market Alert & Opportunity Evaluation Scan",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )

            # 2. Morning Market Prep Job (08:45 IST on trading days)
            if not self._scheduler.get_job(self.MORNING_PREP_JOB_ID):
                self._scheduler.add_job(
                    func=lambda: self._run_morning_prep(force=False, triggered_by="SCHEDULED"),
                    trigger=CronTrigger(day_of_week="mon-fri", hour=8, minute=45, timezone=KOLKATA_TZ),
                    id=self.MORNING_PREP_JOB_ID,
                    name="Morning Market Preparation & Brief Generation",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )

            # 3. Market Open Initialization Job (09:15 IST on trading days)
            if not self._scheduler.get_job(self.MARKET_OPEN_JOB_ID):
                self._scheduler.add_job(
                    func=lambda: self._run_market_open_init(force=False, triggered_by="SCHEDULED"),
                    trigger=CronTrigger(day_of_week="mon-fri", hour=9, minute=15, timezone=KOLKATA_TZ),
                    id=self.MARKET_OPEN_JOB_ID,
                    name="Market-Open State Initialization",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )

            # 4. News & Global Cues Refresh Job (every 15m)
            if not self._scheduler.get_job(self.NEWS_GLOBAL_REFRESH_JOB_ID):
                self._scheduler.add_job(
                    func=lambda: self._run_news_global_refresh(force=False, triggered_by="SCHEDULED"),
                    trigger=IntervalTrigger(minutes=15, timezone=KOLKATA_TZ),
                    id=self.NEWS_GLOBAL_REFRESH_JOB_ID,
                    name="News & Global Cues Intelligence Refresh",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )

            # 5. EOD Market Summary Job (15:35 IST on trading days)
            if not self._scheduler.get_job(self.EOD_SUMMARY_JOB_ID):
                self._scheduler.add_job(
                    func=lambda: self._run_eod_summary(force=False, triggered_by="SCHEDULED"),
                    trigger=CronTrigger(day_of_week="mon-fri", hour=15, minute=35, timezone=KOLKATA_TZ),
                    id=self.EOD_SUMMARY_JOB_ID,
                    name="Evening EOD Market Summary Report",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )

            # 6. Evening Prediction Accuracy Evaluation Job (16:00 IST on trading days)
            if not self._scheduler.get_job(self.EVENING_PREDICTION_EVAL_JOB_ID):
                self._scheduler.add_job(
                    func=lambda: self._run_prediction_eval(force=False, triggered_by="SCHEDULED"),
                    trigger=CronTrigger(day_of_week="mon-fri", hour=16, minute=0, timezone=KOLKATA_TZ),
                    id=self.EVENING_PREDICTION_EVAL_JOB_ID,
                    name="Evening Multi-Horizon Prediction Accuracy Evaluation",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )

            # 7. Daily System Health Report Job (16:30 IST on trading days)
            if not self._scheduler.get_job(self.DAILY_HEALTH_REPORT_JOB_ID):
                self._scheduler.add_job(
                    func=lambda: self._run_daily_health_report(force=False, triggered_by="SCHEDULED"),
                    trigger=CronTrigger(day_of_week="mon-fri", hour=16, minute=30, timezone=KOLKATA_TZ),
                    id=self.DAILY_HEALTH_REPORT_JOB_ID,
                    name="Daily Operations & System Health Audit Report",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )

            # 8. Paper Trading Strategy & Position Evaluation Scan (every 60s)
            if not self._scheduler.get_job(self.PAPER_STRATEGY_SCAN_JOB_ID):
                self._scheduler.add_job(
                    func=lambda: self._run_paper_strategy_scan(force=False, triggered_by="SCHEDULED"),
                    trigger=IntervalTrigger(seconds=self.interval_seconds, timezone=KOLKATA_TZ),
                    id=self.PAPER_STRATEGY_SCAN_JOB_ID,
                    name="Paper Trading Strategy Signals & MTM Evaluation Scan",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )

            # 9. Paper Trading EOD Square-Off Job (15:20 IST on trading days)
            if not self._scheduler.get_job(self.PAPER_EOD_SQUAREOFF_JOB_ID):
                self._scheduler.add_job(
                    func=lambda: self._run_paper_eod_squareoff(force=False, triggered_by="SCHEDULED"),
                    trigger=CronTrigger(day_of_week="mon-fri", hour=15, minute=20, timezone=KOLKATA_TZ),
                    id=self.PAPER_EOD_SQUAREOFF_JOB_ID,
                    name="Paper Trading Intraday EOD Square-Off",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )

            # 10. Automated Database Backup Job (17:00 IST on trading days)
            if not self._scheduler.get_job(self.DATABASE_BACKUP_JOB_ID):
                self._scheduler.add_job(
                    func=lambda: self._run_database_backup(force=False, triggered_by="SCHEDULED"),
                    trigger=CronTrigger(day_of_week="mon-fri", hour=17, minute=0, timezone=KOLKATA_TZ),
                    id=self.DATABASE_BACKUP_JOB_ID,
                    name="Automated Database Backup & Integrity Check",
                    replace_existing=True,
                    max_instances=1,
                    coalesce=True,
                )

            if not self._scheduler.running:
                self._scheduler.start()

            self.is_running = True
            self.is_paused = False
            app_logger.info("AlertSchedulerService started successfully with 10 operational jobs.")

    def shutdown_scheduler(self) -> None:
        """Gracefully shuts down the background scheduler."""
        with self._lock:
            if not self.is_running:
                return

            if self._scheduler.running:
                self._scheduler.shutdown(wait=False)

            self.is_running = False
            app_logger.info("AlertSchedulerService shut down successfully.")

    def pause_scheduler(self, operator: str = "SYSTEM") -> None:
        """Pauses alert evaluation job executions."""
        with self._lock:
            if not self.is_running:
                raise RuntimeError("Scheduler is not running.")
            if self.is_paused:
                return

            for job in self._scheduler.get_jobs():
                job.pause()
            self.is_paused = True
            app_logger.info("AlertSchedulerService paused by {}.", operator)

    def resume_scheduler(self, operator: str = "SYSTEM") -> None:
        """Resumes alert evaluation job executions."""
        with self._lock:
            if not self.is_running:
                raise RuntimeError("Scheduler is not running.")
            if not self.is_paused:
                return

            for job in self._scheduler.get_jobs():
                job.resume()
            self.is_paused = False
            app_logger.info("AlertSchedulerService resumed by {}.", operator)

    def _scheduled_task_wrapper(self) -> None:
        """Internal worker invoked by APScheduler on each interval tick."""
        if self.is_paused:
            return
        self._run_market_scan(force=False, triggered_by="SCHEDULED")

    def trigger_now(
        self,
        db: Optional[Any] = None,
        force: bool = True,
        operator: str = "OPERATOR",
    ) -> Dict[str, Any]:
        """Manually triggers an immediate alert scan iteration (backward compatibility)."""
        app_logger.info("Manual alert scan triggered by {} (force={}).", operator, force)
        return self._run_market_scan(force=force, external_db=db, triggered_by=f"OPERATOR:{operator}")

    def trigger_job(
        self,
        job_id: str,
        db: Optional[Any] = None,
        force: bool = True,
        operator: str = "OPERATOR",
    ) -> Dict[str, Any]:
        """Manually triggers any registered operational job by job_id."""
        app_logger.info("Manual trigger for job '{}' by {} (force={}).", job_id, operator, force)
        triggered_by = f"OPERATOR:{operator}"

        if job_id in (self.JOB_ID, self.INTRADAY_SCAN_JOB_ID):
            return self._run_market_scan(force=force, external_db=db, triggered_by=triggered_by)
        elif job_id == self.MORNING_PREP_JOB_ID:
            return self._run_morning_prep(force=force, external_db=db, triggered_by=triggered_by)
        elif job_id == self.MARKET_OPEN_JOB_ID:
            return self._run_market_open_init(force=force, external_db=db, triggered_by=triggered_by)
        elif job_id == self.NEWS_GLOBAL_REFRESH_JOB_ID:
            return self._run_news_global_refresh(force=force, external_db=db, triggered_by=triggered_by)
        elif job_id == self.EOD_SUMMARY_JOB_ID:
            return self._run_eod_summary(force=force, external_db=db, triggered_by=triggered_by)
        elif job_id == self.EVENING_PREDICTION_EVAL_JOB_ID:
            return self._run_prediction_eval(force=force, external_db=db, triggered_by=triggered_by)
        elif job_id == self.DAILY_HEALTH_REPORT_JOB_ID:
            return self._run_daily_health_report(force=force, external_db=db, triggered_by=triggered_by)
        elif job_id == self.PAPER_STRATEGY_SCAN_JOB_ID:
            return self._run_paper_strategy_scan(force=force, external_db=db, triggered_by=triggered_by)
        elif job_id == self.PAPER_EOD_SQUAREOFF_JOB_ID:
            return self._run_paper_eod_squareoff(force=force, external_db=db, triggered_by=triggered_by)
        else:
            return {"status": "ERROR", "message": f"Unknown job_id: '{job_id}'"}

    # --- Job Runners ---

    def _run_market_scan(
        self, force: bool = False, external_db: Optional[Any] = None, triggered_by: str = "SCHEDULED"
    ) -> Dict[str, Any]:
        """Core non-overlapping intraday evaluation cycle."""
        acquired = self._scan_lock.acquire(blocking=False)
        if not acquired:
            app_logger.warning("Alert evaluation scan skipped: Previous evaluation still running.")
            return {"status": "SKIPPED_OVERLAPPING", "message": "Scan already in progress."}

        start_time = time.perf_counter()
        started_at = datetime.now(timezone.utc)
        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        lock_acquired = False
        result_summary: Dict[str, Any] = {
            "status": "COMPLETED",
            "timestamp": started_at.isoformat(),
            "alerts_dispatched": 0,
            "alerts_expired": 0,
            "session_open": False,
            "message": "",
        }

        try:
            lock_acquired = self.acquire_distributed_lock(db, lock_name=self.JOB_ID)
            if not lock_acquired:
                result_summary["status"] = "SKIPPED_MULTI_PROCESS_LOCK"
                result_summary["message"] = "Scan skipped: distributed lock held by another worker process."
                self._log_job_execution(
                    db, self.JOB_ID, "Intraday Market Scan", "SKIPPED_LOCK", triggered_by,
                    started_at, duration_ms=0.0, result_summary=result_summary
                )
                return result_summary

            is_open, session_msg = self.check_market_session()
            result_summary["session_open"] = is_open
            result_summary["message"] = session_msg

            if not is_open and not force:
                result_summary["status"] = "SKIPPED_MARKET_CLOSED"
                self._log_job_execution(
                    db, self.JOB_ID, "Intraday Market Scan", "SKIPPED_MARKET_CLOSED", triggered_by,
                    started_at, duration_ms=0.0, result_summary=result_summary
                )
                return result_summary

            feed_active = getattr(simulated_feed, "is_running", True)
            if not feed_active and not force:
                result_summary["status"] = "SKIPPED_FEED_DISCONNECTED"
                result_summary["message"] = "Market data feed is disconnected."
                self._log_job_execution(
                    db, self.JOB_ID, "Intraday Market Scan", "SKIPPED_FEED_DISCONNECTED", triggered_by,
                    started_at, duration_ms=0.0, result_summary=result_summary
                )
                return result_summary

            # Use IntradayMonitorService
            from backend.app.services.operations.intraday_monitor_service import IntradayMonitorService
            mon_res = IntradayMonitorService.run_monitoring_cycle(db=db, symbols=self.target_symbols, force=force)

            result_summary["alerts_dispatched"] = mon_res.alerts_dispatched_count
            result_summary["alerts_expired"] = mon_res.alerts_expired_count
            result_summary["proposals_assessed"] = mon_res.proposals_assessed_count
            result_summary["proposals_approved"] = mon_res.proposals_approved_count
            result_summary["journal_entries_logged"] = mon_res.journal_entries_logged
            result_summary["health_warnings"] = mon_res.health_warnings

            self.total_alerts_dispatched += mon_res.alerts_dispatched_count
            self.total_alerts_expired += mon_res.alerts_expired_count
            self.execution_count += 1
            self.last_successful_run = datetime.now(timezone.utc)
            self.last_error = None

            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.JOB_ID, "Intraday Market Scan", "SUCCESS", triggered_by,
                started_at, duration_ms=duration_ms, items_processed=mon_res.alerts_dispatched_count,
                result_summary=result_summary
            )

        except Exception as exc:
            self.last_failed_run = datetime.now(timezone.utc)
            self.last_error = str(exc)
            result_summary["status"] = "ERROR"
            result_summary["error"] = str(exc)
            app_logger.error("Alert scheduler scan failed: {}", exc)
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.JOB_ID, "Intraday Market Scan", "FAILED", triggered_by,
                started_at, duration_ms=duration_ms, error_message=str(exc)
            )

        finally:
            if lock_acquired and db is not None:
                self.release_distributed_lock(db, lock_name=self.JOB_ID)
            if session_created and db is not None:
                db.close()
            self._scan_lock.release()

        return result_summary

    def _run_morning_prep(
        self, force: bool = False, external_db: Optional[Any] = None, triggered_by: str = "SCHEDULED"
    ) -> Dict[str, Any]:
        """Job: Pre-Market Preparation Brief Generation (08:45 IST)."""
        lock = self._job_locks[self.MORNING_PREP_JOB_ID]
        if not lock.acquire(blocking=False):
            return {"status": "SKIPPED_OVERLAPPING", "message": "Morning prep already running."}

        start_time = time.perf_counter()
        started_at = datetime.now(timezone.utc)
        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        lock_acquired = False
        try:
            lock_acquired = self.acquire_distributed_lock(db, lock_name=self.MORNING_PREP_JOB_ID)
            if not lock_acquired:
                return {"status": "SKIPPED_MULTI_PROCESS_LOCK", "message": "Lock held by another process."}

            is_td, td_msg = self.is_trading_day()
            if not is_td and not force:
                self._log_job_execution(
                    db, self.MORNING_PREP_JOB_ID, "Morning Market Prep", "SKIPPED_HOLIDAY",
                    triggered_by, started_at, duration_ms=0.0, error_message=td_msg
                )
                return {"status": "SKIPPED_HOLIDAY", "message": td_msg}

            from backend.app.services.operations.morning_prep_service import MorningPrepService
            report = MorningPrepService.generate_morning_brief(
                db=db, symbols=self.target_symbols, operator="SCHEDULER", force_refresh=force
            )
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            res = {"status": "SUCCESS", "report_id": report.report_id, "headline": report.headline}
            self._log_job_execution(
                db, self.MORNING_PREP_JOB_ID, "Morning Market Prep", "SUCCESS",
                triggered_by, started_at, duration_ms=duration_ms, items_processed=1, result_summary=res
            )
            return res
        except Exception as exc:
            app_logger.error("Morning prep job failed: {}", exc)
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.MORNING_PREP_JOB_ID, "Morning Market Prep", "FAILED",
                triggered_by, started_at, duration_ms=duration_ms, error_message=str(exc)
            )
            return {"status": "FAILED", "error": str(exc)}
        finally:
            if lock_acquired and db is not None:
                self.release_distributed_lock(db, lock_name=self.MORNING_PREP_JOB_ID)
            if session_created and db is not None:
                db.close()
            lock.release()

    def _run_market_open_init(
        self, force: bool = False, external_db: Optional[Any] = None, triggered_by: str = "SCHEDULED"
    ) -> Dict[str, Any]:
        """Job: Market-Open Initialization (09:15 IST)."""
        lock = self._job_locks[self.MARKET_OPEN_JOB_ID]
        if not lock.acquire(blocking=False):
            return {"status": "SKIPPED_OVERLAPPING", "message": "Market-open init already running."}

        start_time = time.perf_counter()
        started_at = datetime.now(timezone.utc)
        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        lock_acquired = False
        try:
            lock_acquired = self.acquire_distributed_lock(db, lock_name=self.MARKET_OPEN_JOB_ID)
            if not lock_acquired:
                return {"status": "SKIPPED_MULTI_PROCESS_LOCK", "message": "Lock held by another process."}

            is_td, td_msg = self.is_trading_day()
            if not is_td and not force:
                self._log_job_execution(
                    db, self.MARKET_OPEN_JOB_ID, "Market-Open Initialization", "SKIPPED_HOLIDAY",
                    triggered_by, started_at, duration_ms=0.0, error_message=td_msg
                )
                return {"status": "SKIPPED_HOLIDAY", "message": td_msg}

            # Seed/refresh daily risk limit usage for today
            from backend.app.services.risk.risk_service import RiskService
            usage = RiskService.get_or_create_daily_usage(db)
            res = {
                "status": "SUCCESS",
                "session_date": usage.session_date,
                "daily_risk_usage_id": usage.id,
                "open_positions": usage.current_open_positions_count,
            }
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.MARKET_OPEN_JOB_ID, "Market-Open Initialization", "SUCCESS",
                triggered_by, started_at, duration_ms=duration_ms, items_processed=1, result_summary=res
            )
            return res
        except Exception as exc:
            app_logger.error("Market-open init failed: {}", exc)
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.MARKET_OPEN_JOB_ID, "Market-Open Initialization", "FAILED",
                triggered_by, started_at, duration_ms=duration_ms, error_message=str(exc)
            )
            return {"status": "FAILED", "error": str(exc)}
        finally:
            if lock_acquired and db is not None:
                self.release_distributed_lock(db, lock_name=self.MARKET_OPEN_JOB_ID)
            if session_created and db is not None:
                db.close()
            lock.release()

    def _run_news_global_refresh(
        self, force: bool = False, external_db: Optional[Any] = None, triggered_by: str = "SCHEDULED"
    ) -> Dict[str, Any]:
        """Job: Periodic News & Global Cues Refresh (every 15m)."""
        lock = self._job_locks[self.NEWS_GLOBAL_REFRESH_JOB_ID]
        if not lock.acquire(blocking=False):
            return {"status": "SKIPPED_OVERLAPPING", "message": "News refresh already running."}

        start_time = time.perf_counter()
        started_at = datetime.now(timezone.utc)
        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        lock_acquired = False
        try:
            lock_acquired = self.acquire_distributed_lock(db, lock_name=self.NEWS_GLOBAL_REFRESH_JOB_ID)
            if not lock_acquired:
                return {"status": "SKIPPED_MULTI_PROCESS_LOCK", "message": "Lock held by another process."}

            from backend.app.services.global_market.cue_engine import GlobalCueEngine
            from backend.app.services.news.news_service import NewsService
            cue_res = GlobalCueEngine.evaluate_cues(db)
            news_res = NewsService.get_articles(db, page_size=10)
            items_cnt = len(news_res.articles) if hasattr(news_res, "articles") else 0

            res = {
                "status": "SUCCESS",
                "risk_environment": cue_res.risk_environment,
                "external_bias": cue_res.external_bias,
                "confidence_score": cue_res.confidence_score,
                "articles_checked": items_cnt,
            }
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.NEWS_GLOBAL_REFRESH_JOB_ID, "News & Global Cues Refresh", "SUCCESS",
                triggered_by, started_at, duration_ms=duration_ms, items_processed=items_cnt, result_summary=res
            )
            return res
        except Exception as exc:
            app_logger.error("News & Global refresh failed: {}", exc)
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.NEWS_GLOBAL_REFRESH_JOB_ID, "News & Global Cues Refresh", "FAILED",
                triggered_by, started_at, duration_ms=duration_ms, error_message=str(exc)
            )
            return {"status": "FAILED", "error": str(exc)}
        finally:
            if lock_acquired and db is not None:
                self.release_distributed_lock(db, lock_name=self.NEWS_GLOBAL_REFRESH_JOB_ID)
            if session_created and db is not None:
                db.close()
            lock.release()

    def _run_eod_summary(
        self, force: bool = False, external_db: Optional[Any] = None, triggered_by: str = "SCHEDULED"
    ) -> Dict[str, Any]:
        """Job: Evening Market Summary Report (15:35 IST)."""
        lock = self._job_locks[self.EOD_SUMMARY_JOB_ID]
        if not lock.acquire(blocking=False):
            return {"status": "SKIPPED_OVERLAPPING", "message": "EOD summary already running."}

        start_time = time.perf_counter()
        started_at = datetime.now(timezone.utc)
        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        lock_acquired = False
        try:
            lock_acquired = self.acquire_distributed_lock(db, lock_name=self.EOD_SUMMARY_JOB_ID)
            if not lock_acquired:
                return {"status": "SKIPPED_MULTI_PROCESS_LOCK", "message": "Lock held by another process."}

            is_td, td_msg = self.is_trading_day()
            if not is_td and not force:
                self._log_job_execution(
                    db, self.EOD_SUMMARY_JOB_ID, "Evening Market Summary", "SKIPPED_HOLIDAY",
                    triggered_by, started_at, duration_ms=0.0, error_message=td_msg
                )
                return {"status": "SKIPPED_HOLIDAY", "message": td_msg}

            from backend.app.services.operations.eod_summary_service import EODSummaryService
            report = EODSummaryService.generate_eod_summary(
                db=db, symbols=self.target_symbols, operator="SCHEDULER", force_refresh=force
            )
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            res = {"status": "SUCCESS", "report_id": report.report_id, "headline": report.headline}
            self._log_job_execution(
                db, self.EOD_SUMMARY_JOB_ID, "Evening Market Summary", "SUCCESS",
                triggered_by, started_at, duration_ms=duration_ms, items_processed=1, result_summary=res
            )
            return res
        except Exception as exc:
            app_logger.error("EOD summary job failed: {}", exc)
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.EOD_SUMMARY_JOB_ID, "Evening Market Summary", "FAILED",
                triggered_by, started_at, duration_ms=duration_ms, error_message=str(exc)
            )
            return {"status": "FAILED", "error": str(exc)}
        finally:
            if lock_acquired and db is not None:
                self.release_distributed_lock(db, lock_name=self.EOD_SUMMARY_JOB_ID)
            if session_created and db is not None:
                db.close()
            lock.release()

    def _run_prediction_eval(
        self, force: bool = False, external_db: Optional[Any] = None, triggered_by: str = "SCHEDULED"
    ) -> Dict[str, Any]:
        """Job: Evening Multi-Horizon Prediction Accuracy Evaluation (16:00 IST)."""
        lock = self._job_locks[self.EVENING_PREDICTION_EVAL_JOB_ID]
        if not lock.acquire(blocking=False):
            return {"status": "SKIPPED_OVERLAPPING", "message": "Prediction eval already running."}

        start_time = time.perf_counter()
        started_at = datetime.now(timezone.utc)
        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        lock_acquired = False
        try:
            lock_acquired = self.acquire_distributed_lock(db, lock_name=self.EVENING_PREDICTION_EVAL_JOB_ID)
            if not lock_acquired:
                return {"status": "SKIPPED_MULTI_PROCESS_LOCK", "message": "Lock held by another process."}

            is_td, td_msg = self.is_trading_day()
            if not is_td and not force:
                self._log_job_execution(
                    db, self.EVENING_PREDICTION_EVAL_JOB_ID, "Prediction Accuracy Evaluation", "SKIPPED_HOLIDAY",
                    triggered_by, started_at, duration_ms=0.0, error_message=td_msg
                )
                return {"status": "SKIPPED_HOLIDAY", "message": td_msg}

            from backend.app.services.operations.prediction_tracker_service import PredictionTrackerService
            eval_res = PredictionTrackerService.run_daily_prediction_evaluation(
                db=db, symbols=self.target_symbols, persist=True
            )
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.EVENING_PREDICTION_EVAL_JOB_ID, "Prediction Accuracy Evaluation", "SUCCESS",
                triggered_by, started_at, duration_ms=duration_ms,
                items_processed=eval_res.get("evaluable_observations", 0), result_summary=eval_res
            )
            return {"status": "SUCCESS", "results": eval_res}
        except Exception as exc:
            app_logger.error("Prediction evaluation failed: {}", exc)
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.EVENING_PREDICTION_EVAL_JOB_ID, "Prediction Accuracy Evaluation", "FAILED",
                triggered_by, started_at, duration_ms=duration_ms, error_message=str(exc)
            )
            return {"status": "FAILED", "error": str(exc)}
        finally:
            if lock_acquired and db is not None:
                self.release_distributed_lock(db, lock_name=self.EVENING_PREDICTION_EVAL_JOB_ID)
            if session_created and db is not None:
                db.close()
            lock.release()

    def _run_daily_health_report(
        self, force: bool = False, external_db: Optional[Any] = None, triggered_by: str = "SCHEDULED"
    ) -> Dict[str, Any]:
        """Job: Daily Operations & System Health Audit Report (16:30 IST)."""
        lock = self._job_locks[self.DAILY_HEALTH_REPORT_JOB_ID]
        if not lock.acquire(blocking=False):
            return {"status": "SKIPPED_OVERLAPPING", "message": "Daily health report already running."}

        start_time = time.perf_counter()
        started_at = datetime.now(timezone.utc)
        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        lock_acquired = False
        try:
            lock_acquired = self.acquire_distributed_lock(db, lock_name=self.DAILY_HEALTH_REPORT_JOB_ID)
            if not lock_acquired:
                return {"status": "SKIPPED_MULTI_PROCESS_LOCK", "message": "Lock held by another process."}

            from backend.app.services.operations.operations_health_service import OperationsHealthService
            health = OperationsHealthService.audit_system_health(db=db)
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            res = {"status": "SUCCESS", "system_status": health.status, "warnings_count": len(health.warnings)}
            self._log_job_execution(
                db, self.DAILY_HEALTH_REPORT_JOB_ID, "Daily System Health Audit", "SUCCESS",
                triggered_by, started_at, duration_ms=duration_ms, items_processed=1, result_summary=res
            )
            return res
        except Exception as exc:
            app_logger.error("Daily health report job failed: {}", exc)
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.DAILY_HEALTH_REPORT_JOB_ID, "Daily System Health Audit", "FAILED",
                triggered_by, started_at, duration_ms=duration_ms, error_message=str(exc)
            )
            return {"status": "FAILED", "error": str(exc)}
        finally:
            if lock_acquired and db is not None:
                self.release_distributed_lock(db, lock_name=self.DAILY_HEALTH_REPORT_JOB_ID)
            if session_created and db is not None:
                db.close()
            lock.release()

    def _run_paper_strategy_scan(
        self, force: bool = False, external_db: Optional[Any] = None, triggered_by: str = "SCHEDULED"
    ) -> Dict[str, Any]:
        """Job: Paper Trading Strategy Signals & MTM Evaluation Scan (Interval)."""
        lock = self._job_locks[self.PAPER_STRATEGY_SCAN_JOB_ID]
        if not lock.acquire(blocking=False):
            return {"status": "SKIPPED_OVERLAPPING", "message": "Paper strategy scan already running."}

        start_time = time.perf_counter()
        started_at = datetime.now(timezone.utc)
        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        lock_acquired = False
        try:
            lock_acquired = self.acquire_distributed_lock(db, lock_name=self.PAPER_STRATEGY_SCAN_JOB_ID)
            if not lock_acquired:
                return {"status": "SKIPPED_MULTI_PROCESS_LOCK", "message": "Lock held by another process."}

            # 1. Process Open Orders (Simulated execution)
            from backend.app.services.paper_trading.execution_engine import SimulatedExecutionEngine
            filled_orders = SimulatedExecutionEngine.process_open_orders(db)

            # 2. Evaluate Strategy Signals
            from backend.app.services.paper_trading.signal_engine import StrategySignalEngine
            signals = StrategySignalEngine.evaluate_strategy_signals(db, force_evaluate=force)

            # 3. Update Position MTM and evaluate SL/TP/Trailing Stops
            from backend.app.services.paper_trading.position_service import SimulatedPositionService
            mtm_res = SimulatedPositionService.update_open_positions_mtm(db)

            # 4. Clean up stale signals
            expired_signals = StrategySignalEngine.expire_stale_signals(db, max_age_hours=6)

            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            res = {
                "status": "SUCCESS",
                "filled_orders": filled_orders,
                "signals_evaluated": len(signals),
                "positions_evaluated": mtm_res.get("positions_evaluated", 0),
                "positions_closed": mtm_res.get("positions_closed", 0),
                "expired_signals": expired_signals,
            }
            self._log_job_execution(
                db, self.PAPER_STRATEGY_SCAN_JOB_ID, "Paper Strategy Scan", "SUCCESS",
                triggered_by, started_at, duration_ms=duration_ms, items_processed=len(signals), result_summary=res
            )
            return res
        except Exception as exc:
            app_logger.error("Paper strategy scan job failed: {}", exc)
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.PAPER_STRATEGY_SCAN_JOB_ID, "Paper Strategy Scan", "FAILED",
                triggered_by, started_at, duration_ms=duration_ms, error_message=str(exc)
            )
            return {"status": "FAILED", "error": str(exc)}
        finally:
            if lock_acquired and db is not None:
                self.release_distributed_lock(db, lock_name=self.PAPER_STRATEGY_SCAN_JOB_ID)
            if session_created and db is not None:
                db.close()
            lock.release()

    def _run_paper_eod_squareoff(
        self, force: bool = False, external_db: Optional[Any] = None, triggered_by: str = "SCHEDULED"
    ) -> Dict[str, Any]:
        """Job: Paper Trading Intraday EOD Square-Off (15:20 IST)."""
        lock = self._job_locks[self.PAPER_EOD_SQUAREOFF_JOB_ID]
        if not lock.acquire(blocking=False):
            return {"status": "SKIPPED_OVERLAPPING", "message": "Paper EOD square-off already running."}

        start_time = time.perf_counter()
        started_at = datetime.now(timezone.utc)

        # Check NSE trading calendar
        from backend.app.services.calendar_service import CalendarService
        if not CalendarService.is_trading_day() and not force:
            lock.release()
            return {"status": "SKIPPED_HOLIDAY", "message": "Market is closed today (Weekend or NSE Holiday)."}

        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        lock_acquired = False
        try:
            lock_acquired = self.acquire_distributed_lock(db, lock_name=self.PAPER_EOD_SQUAREOFF_JOB_ID)
            if not lock_acquired:
                return {"status": "SKIPPED_MULTI_PROCESS_LOCK", "message": "Lock held by another process."}

            from backend.app.services.paper_trading.position_service import SimulatedPositionService
            from backend.app.services.paper_trading.execution_engine import SimulatedExecutionEngine
            from backend.app.services.paper_trading.analytics_service import PaperTradingAnalyticsService
            from backend.app.services.risk.risk_service import RiskService

            # Deterministic EOD Processing Sequence:
            # 1. Square off all active open positions
            closed_count = SimulatedPositionService.execute_eod_square_off(db)
            # 2. Expire all resting / unfilled open orders and release risk reservations
            expired_orders = SimulatedExecutionEngine.expire_open_orders(db)
            # 3. Reset daily risk usage counters for new session preparation
            RiskService.reset_daily_usage(db)
            # 4. Generate and persist EOD portfolio snapshot
            snap = PaperTradingAnalyticsService.get_portfolio_snapshot(db)

            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            res = {
                "status": "SUCCESS",
                "positions_squared_off": closed_count,
                "orders_expired": expired_orders,
                "realized_pnl_today": snap.realized_pnl,
                "total_trades_today": snap.total_trades_today,
            }
            self._log_job_execution(
                db, self.PAPER_EOD_SQUAREOFF_JOB_ID, "Paper EOD Square-Off", "SUCCESS",
                triggered_by, started_at, duration_ms=duration_ms, items_processed=closed_count, result_summary=res
            )
            return res
        except Exception as exc:
            app_logger.error("Paper EOD square-off job failed: {}", exc)
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.PAPER_EOD_SQUAREOFF_JOB_ID, "Paper EOD Square-Off", "FAILED",
                triggered_by, started_at, duration_ms=duration_ms, error_message=str(exc)
            )
            return {"status": "FAILED", "error": str(exc)}
        finally:
            if lock_acquired and db is not None:
                self.release_distributed_lock(db, lock_name=self.PAPER_EOD_SQUAREOFF_JOB_ID)
            if session_created and db is not None:
                db.close()
            lock.release()

    def _run_database_backup(
        self, force: bool = False, external_db: Optional[Any] = None, triggered_by: str = "SCHEDULED"
    ) -> Dict[str, Any]:
        """Job: Automated Database Backup & Integrity Check (17:00 IST)."""
        lock = self._job_locks[self.DATABASE_BACKUP_JOB_ID]
        if not lock.acquire(blocking=False):
            return {"status": "SKIPPED_OVERLAPPING", "message": "Database backup already running."}

        start_time = time.perf_counter()
        started_at = datetime.now(timezone.utc)

        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        lock_acquired = False
        try:
            lock_acquired = self.acquire_distributed_lock(db, lock_name=self.DATABASE_BACKUP_JOB_ID)
            if not lock_acquired:
                return {"status": "SKIPPED_MULTI_PROCESS_LOCK", "message": "Lock held by another process."}

            from backend.app.services.backup_service import DatabaseBackupService
            res = DatabaseBackupService.create_backup(
                db=db,
                label="scheduled",
                operator_username=f"SCHEDULER:{triggered_by}",
            )

            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.DATABASE_BACKUP_JOB_ID, "Database Backup", "SUCCESS",
                triggered_by, started_at, duration_ms=duration_ms, items_processed=1, result_summary=res
            )
            return res
        except Exception as exc:
            app_logger.error("Automated database backup job failed: {}", exc)
            duration_ms = round((time.perf_counter() - start_time) * 1000.0, 2)
            self._log_job_execution(
                db, self.DATABASE_BACKUP_JOB_ID, "Database Backup", "FAILED",
                triggered_by, started_at, duration_ms=duration_ms, error_message=str(exc)
            )
            return {"status": "FAILED", "error": str(exc)}
        finally:
            if lock_acquired and db is not None:
                self.release_distributed_lock(db, lock_name=self.DATABASE_BACKUP_JOB_ID)
            if session_created and db is not None:
                db.close()
            lock.release()

    # --- Query & Management ---

    def list_jobs(self) -> List[Dict[str, Any]]:
        """Lists all registered operational jobs with their schedules and status."""
        job_defs = [
            {"id": self.JOB_ID, "name": "Intraday Market Scan", "type": "Interval", "desc": f"Every {self.interval_seconds}s during market hours"},
            {"id": self.MORNING_PREP_JOB_ID, "name": "Morning Market Preparation", "type": "Cron", "desc": "08:45 IST (Mon-Fri)"},
            {"id": self.MARKET_OPEN_JOB_ID, "name": "Market-Open Initialization", "type": "Cron", "desc": "09:15 IST (Mon-Fri)"},
            {"id": self.NEWS_GLOBAL_REFRESH_JOB_ID, "name": "News & Global Cues Refresh", "type": "Interval", "desc": "Every 15 minutes"},
            {"id": self.EOD_SUMMARY_JOB_ID, "name": "Evening EOD Summary", "type": "Cron", "desc": "15:35 IST (Mon-Fri)"},
            {"id": self.EVENING_PREDICTION_EVAL_JOB_ID, "name": "Prediction Accuracy Evaluation", "type": "Cron", "desc": "16:00 IST (Mon-Fri)"},
            {"id": self.DAILY_HEALTH_REPORT_JOB_ID, "name": "Daily Operations Health Audit", "type": "Cron", "desc": "16:30 IST (Mon-Fri)"},
            {"id": self.PAPER_STRATEGY_SCAN_JOB_ID, "name": "Paper Strategy Signals & MTM Scan", "type": "Interval", "desc": f"Every {self.interval_seconds}s"},
            {"id": self.PAPER_EOD_SQUAREOFF_JOB_ID, "name": "Paper Intraday EOD Square-Off", "type": "Cron", "desc": "15:20 IST (Mon-Fri)"},
            {"id": self.DATABASE_BACKUP_JOB_ID, "name": "Automated Database Backup & Integrity Check", "type": "Cron", "desc": "17:00 IST (Mon-Fri)"},
        ]

        result = []
        for jd in job_defs:
            j_obj = self._scheduler.get_job(jd["id"]) if self._scheduler.running else None
            next_run = j_obj.next_run_time.isoformat() if j_obj and j_obj.next_run_time else None
            st = self.job_stats.get(jd["id"], {})
            result.append({
                "job_id": jd["id"],
                "job_name": jd["name"],
                "trigger_type": jd["type"],
                "schedule_description": jd["desc"],
                "is_enabled": j_obj is not None,
                "next_run_time": next_run,
                "last_status": st.get("last_status", "PENDING"),
                "last_run_time": st.get("last_run").isoformat() if st.get("last_run") else None,
                "execution_count": st.get("execution_count", 0),
            })
        return result

    def get_status(self) -> Dict[str, Any]:
        """Returns comprehensive real-time scheduler telemetry."""
        with self._lock:
            next_run = None
            job = self._scheduler.get_job(self.JOB_ID) if self._scheduler.running else None
            if job and job.next_run_time:
                next_run = job.next_run_time.isoformat()

            is_open, session_msg = self.check_market_session()

            return {
                "is_running": self.is_running,
                "is_paused": self.is_paused,
                "job_id": self.JOB_ID,
                "interval_seconds": self.interval_seconds,
                "target_symbols": self.target_symbols,
                "execution_count": self.execution_count,
                "next_run_time": next_run,
                "last_successful_run": self.last_successful_run.isoformat() if self.last_successful_run else None,
                "last_failed_run": self.last_failed_run.isoformat() if self.last_failed_run else None,
                "last_error": self.last_error,
                "total_alerts_dispatched": self.total_alerts_dispatched,
                "total_alerts_expired": self.total_alerts_expired,
                "market_session_open": is_open,
                "market_session_message": session_msg,
                "registered_jobs_count": len(self._scheduler.get_jobs()) if self._scheduler.running else 0,
            }


# Process-wide singleton instance
alert_scheduler = AlertSchedulerService(interval_seconds=60)
