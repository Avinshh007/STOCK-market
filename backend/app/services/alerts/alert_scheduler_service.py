"""
Background Alert Scheduler Service (Module 15 & 16).
Provides reliable, non-overlapping background execution of real-time alert evaluation
and risk guardrail monitoring during official NSE trading hours using APScheduler.
Respects Asia/Kolkata timezone, calendar holidays, and data feed health.
"""

import os
import uuid
import threading
from datetime import datetime, timezone, date, timedelta
from zoneinfo import ZoneInfo
from typing import Optional, Dict, Any, Tuple, List
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger

from backend.app.core.database import SessionLocal
from backend.app.core.logging import app_logger
from backend.app.services.calendar_service import NSEExpiryCalendarProvider
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.alerts.lifecycle_manager import AlertLifecycleManager
from backend.app.services.simulated_feed_service import simulated_feed
from backend.app.models.alerts import SchedulerProcessLock


KOLKATA_TZ = ZoneInfo("Asia/Kolkata")


class AlertSchedulerService:
    """
    Singleton service managing the background alert evaluation lifecycle.
    Guarantees single process-wide scheduler, non-overlapping executions,
    and automatic skip/pause when market is closed or feed is stale/disconnected.
    """

    JOB_ID = "nse_market_alert_scan"

    def __init__(self, interval_seconds: int = 60):
        self.interval_seconds = interval_seconds
        self.worker_id = f"worker_{os.getpid()}_{uuid.uuid4().hex[:8]}"
        self._scheduler = BackgroundScheduler(timezone=KOLKATA_TZ)
        self._lock = threading.RLock()
        self._scan_lock = threading.Lock()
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

    def acquire_distributed_lock(self, db: Any, lease_seconds: int = 120) -> bool:
        """
        Database-backed distributed lock coordination.
        Ensures that across multiple FastAPI workers/processes, only one worker
        holds the active scan execution lease at any given time.
        """
        now_utc = datetime.now(timezone.utc)
        expires_at = now_utc + timedelta(seconds=lease_seconds)

        try:
            lock = db.query(SchedulerProcessLock).filter(
                SchedulerProcessLock.lock_name == self.JOB_ID
            ).first()

            if not lock:
                lock = SchedulerProcessLock(
                    lock_name=self.JOB_ID,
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
                "Multi-process scan coordination: Lock '{}' held by process '{}' until {}.",
                self.JOB_ID, lock.holder_id, lock.expires_at.isoformat()
            )
            return False
        except Exception as exc:
            app_logger.error("Failed to acquire distributed lock: {}", exc)
            db.rollback()
            return False

    def release_distributed_lock(self, db: Any) -> None:
        """Releases the database distributed lock if held by this worker process."""
        try:
            lock = db.query(SchedulerProcessLock).filter(
                SchedulerProcessLock.lock_name == self.JOB_ID,
                SchedulerProcessLock.holder_id == self.worker_id,
            ).first()
            if lock:
                db.delete(lock)
                db.commit()
        except Exception as exc:
            app_logger.error("Failed to release distributed lock: {}", exc)
            db.rollback()

    def check_market_session(self, current_dt: Optional[datetime] = None) -> Tuple[bool, str]:
        """
        Validates whether current timestamp falls within active NSE trading hours
        (09:15 to 15:30 IST on non-holiday weekdays).
        """
        now_kol = current_dt.astimezone(KOLKATA_TZ) if current_dt else datetime.now(KOLKATA_TZ)
        today = now_kol.date()

        # Check weekend / holiday
        if self.calendar_provider.is_trading_holiday(today):
            if today.weekday() >= 5:
                return False, f"Market closed: Weekend ({today.strftime('%A')})"
            return False, f"Market closed: NSE Trading Holiday ({today.isoformat()})"

        # Check time window: 09:15 - 15:30 IST
        market_open_min = 9 * 60 + 15   # 09:15 IST
        market_close_min = 15 * 60 + 30 # 15:30 IST
        curr_min = now_kol.hour * 60 + now_kol.minute

        if curr_min < market_open_min:
            return False, f"Market closed: Pre-market ({now_kol.strftime('%H:%M:%S')} < 09:15 IST)"
        if curr_min > market_close_min:
            return False, f"Market closed: Post-market ({now_kol.strftime('%H:%M:%S')} > 15:30 IST)"

        return True, f"Market is OPEN (Session {now_kol.strftime('%H:%M:%S')} IST)"

    def start_scheduler(self) -> None:
        """Starts the APScheduler and registers the recurring alert scan job."""
        with self._lock:
            if self.is_running:
                app_logger.info("AlertSchedulerService is already running.")
                return

            # Register job with duplicate prevention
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
                app_logger.info("Registered scheduler job '{}' (interval: {}s).", self.JOB_ID, self.interval_seconds)

            if not self._scheduler.running:
                self._scheduler.start()

            self.is_running = True
            self.is_paused = False
            app_logger.info("AlertSchedulerService started successfully.")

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

            job = self._scheduler.get_job(self.JOB_ID)
            if job:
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

            job = self._scheduler.get_job(self.JOB_ID)
            if job:
                job.resume()
            self.is_paused = False
            app_logger.info("AlertSchedulerService resumed by {}.", operator)

    def _scheduled_task_wrapper(self) -> None:
        """Internal worker invoked by APScheduler on each interval tick."""
        if self.is_paused:
            return
        self._run_market_scan(force=False)

    def trigger_now(
        self,
        db: Optional[Any] = None,
        force: bool = True,
        operator: str = "OPERATOR",
    ) -> Dict[str, Any]:
        """
        Manually triggers an immediate scan iteration.
        Bypasses market hours restriction if force=True.
        """
        app_logger.info("Manual alert scan triggered by {} (force={}).", operator, force)
        return self._run_market_scan(force=force, external_db=db)

    def _run_market_scan(self, force: bool = False, external_db: Optional[Any] = None) -> Dict[str, Any]:
        """
        Core non-overlapping execution cycle.
        Evaluates active rules, expires stale alerts, and logs status.
        """
        acquired = self._scan_lock.acquire(blocking=False)
        if not acquired:
            app_logger.warning("Alert evaluation scan skipped: Previous evaluation still running.")
            return {
                "status": "SKIPPED_OVERLAPPING",
                "message": "Scan already in progress.",
            }

        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        lock_acquired = False

        result_summary: Dict[str, Any] = {
            "status": "COMPLETED",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "alerts_dispatched": 0,
            "alerts_expired": 0,
            "session_open": False,
            "message": "",
        }

        try:
            # Multi-process coordination: Acquire distributed database lock
            lock_acquired = self.acquire_distributed_lock(db)
            if not lock_acquired:
                result_summary["status"] = "SKIPPED_MULTI_PROCESS_LOCK"
                result_summary["message"] = "Scan skipped: distributed lock held by another worker process."
                return result_summary

            # 1. Check Market Session (Skip if closed and not forced)
            is_open, session_msg = self.check_market_session()
            result_summary["session_open"] = is_open
            result_summary["message"] = session_msg

            if not is_open and not force:
                app_logger.debug("Scheduled scan skipped: {}", session_msg)
                result_summary["status"] = "SKIPPED_MARKET_CLOSED"
                return result_summary

            # 2. Check Feed Connection Health
            feed_active = getattr(simulated_feed, "is_running", True)
            if not feed_active and not force:
                app_logger.warning("Alert scan deferred: Live/Simulated market feed is disconnected.")
                result_summary["status"] = "SKIPPED_FEED_DISCONNECTED"
                result_summary["message"] = "Market data feed is disconnected."
                return result_summary

            # 3. Expire Stale Alerts across database
            expired = AlertLifecycleManager.expire_stale_alerts(db)
            self.total_alerts_expired += expired
            result_summary["alerts_expired"] = expired

            # 4. Run Alert & Opportunity Evaluation across target instruments
            from backend.app.services.alerts.alert_service import AlertService

            dispatched_total = 0
            for sym in self.target_symbols:
                try:
                    events = AlertService.evaluate_and_dispatch_alerts(
                        db=db,
                        symbol=sym,
                        timeframe="15m",
                    )
                    dispatched_total += len(events)
                except Exception as eval_exc:
                    app_logger.error("Error evaluating alerts for {}: {}", sym, eval_exc)

            self.total_alerts_dispatched += dispatched_total
            result_summary["alerts_dispatched"] = dispatched_total

            # Update success telemetry
            self.execution_count += 1
            self.last_successful_run = datetime.now(timezone.utc)
            self.last_error = None
            app_logger.info(
                "Completed alert scan cycle #{} | Dispatched: {} | Expired: {}",
                self.execution_count, dispatched_total, expired
            )

        except Exception as exc:
            self.last_failed_run = datetime.now(timezone.utc)
            self.last_error = str(exc)
            result_summary["status"] = "ERROR"
            result_summary["error"] = str(exc)
            app_logger.error("Alert scheduler scan failed: {}", exc)

        finally:
            if lock_acquired and db is not None:
                self.release_distributed_lock(db)
            if session_created and db is not None:
                db.close()
            self._scan_lock.release()

        return result_summary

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
            }


# Process-wide singleton instance
alert_scheduler = AlertSchedulerService(interval_seconds=60)
