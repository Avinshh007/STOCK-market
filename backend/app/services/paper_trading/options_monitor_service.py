"""
Automated Intraday Options Paper-Trade Monitoring & Protection Service (Stage 2.5).
Provides:
- Fully autonomous background evaluation loop (default 2.0s cadence) without requiring UI clicks.
- Multi-process coordination via SQLite 'scheduler_process_locks' table (leader election).
- Cross-process file locking (CrossProcessExecutionLock) and atomic SQL updates for exit idempotency.
- Real-time data freshness monitoring with automatic DEGRADED state transition and stale-feed protection.
- State preservation across FastAPI restarts (resuming trailing stops, high watermarks, and active momentum runs).
- Dynamic option price derivation from underlying spot ticks when direct option feeds are not active.
- Same-day intraday exit enforcement (15:00 IST entry cutoff, 15:15 IST mandatory square-off, 15:20 IST failsafe).
- Telemetry reporting for monitoring status, leader health, actual price cadence, and protective thresholds.
"""

import time
import uuid
import threading
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
from sqlalchemy import or_

from backend.app.core.database import SessionLocal
from backend.app.core.logging import app_logger
from backend.app.core.exceptions import BadRequestError
from backend.app.models.alerts import SchedulerProcessLock
from backend.app.models.paper_trading import SimulatedPosition, SimulatedOrder
from backend.app.models.instrument import Instrument
from backend.app.schemas.paper_trading import OptionsMonitorStatusResponse
from backend.app.services.calendar_service import CalendarService
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.paper_trading.options_risk import OptionsRiskManager, CrossProcessExecutionLock
from backend.app.services.paper_trading.intraday_options_strategy import IntradayOptionsStrategyService
from backend.app.services.simulated_feed_service import simulated_feed

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")


class IntradayOptionsMonitorService:
    """
    Dedicated background monitoring and trade-protection service for intraday options paper trading.
    Runs continuously, independent of client UI sessions, enforcing strict monetary risk management.
    """

    _instance: Optional["IntradayOptionsMonitorService"] = None
    _singleton_lock = threading.Lock()

    LEADER_LOCK_KEY = "intraday_options_monitor_leader"
    LEADER_LEASE_SECONDS = 6.0  # 3x standard 2s interval
    MAX_STALE_FEED_AGE_SECONDS: float = 10.0

    def __init__(self):
        self.worker_id: str = f"opt_mon_{uuid.uuid4().hex[:8]}"
        self.interval_seconds: float = 2.0
        self.price_cadence_seconds: float = 1.0  # SimulatedWebSocketFeed tick frequency
        self.mode_override: Optional[str] = "AUTO"  # AUTO, FORCE_ACTIVE, PAUSED

        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._is_running: bool = False
        self._is_leader: bool = False
        self._consecutive_errors: int = 0
        self._last_error: Optional[str] = None
        self._stale_warning: Optional[str] = None
        self.exit_protection_status: str = "AUTOMATIC_EXIT_PROTECTION_AVAILABLE"
        self.affected_positions: List[str] = []
        self.underlying_freshness_status: str = "FRESH"
        self.option_freshness_status: str = "FRESH"

        # Telemetry State
        self.last_evaluation_timestamp: Optional[datetime] = None
        self.next_evaluation_timestamp: Optional[datetime] = None
        self.last_price_update_timestamp: Optional[datetime] = None
        self.positions_exited_total: int = 0
        self.latest_trigger: Optional[Dict[str, Any]] = None
        self.last_eval_result: Optional[Dict[str, Any]] = None

    @classmethod
    def get_instance(cls) -> "IntradayOptionsMonitorService":
        with cls._singleton_lock:
            if cls._instance is None:
                cls._instance = cls()
            return cls._instance

    # ------------------------------------------------------------------------
    # Lifecycle Management
    # ------------------------------------------------------------------------

    def start_monitoring(self) -> None:
        """Starts the dedicated background monitoring daemon thread."""
        with self._singleton_lock:
            if self._is_running and self._thread and self._thread.is_alive():
                app_logger.info("IntradayOptionsMonitorService is already running.")
                return

            self._stop_event.clear()
            self._is_running = True
            self._thread = threading.Thread(
                target=self._monitoring_loop,
                name=f"IntradayOptionsMonitor-{self.worker_id}",
                daemon=True,
            )
            self._thread.start()
            app_logger.info(
                "Started IntradayOptionsMonitorService [{}] (interval: {:.1f}s, price cadence: {:.1f}s).",
                self.worker_id, self.interval_seconds, self.price_cadence_seconds
            )

    def stop_monitoring(self) -> None:
        """Stops the monitoring thread and releases leader locks cleanly."""
        with self._singleton_lock:
            if not self._is_running:
                return
            self._is_running = False
            self._stop_event.set()

        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=4.0)

        # Release leader lock if held
        try:
            with SessionLocal() as db:
                self._release_leader_lock(db)
        except Exception as exc:
            app_logger.warning("Error releasing monitor leader lock on shutdown: {}", exc)

        app_logger.info("Stopped IntradayOptionsMonitorService [{}].", self.worker_id)

    # ------------------------------------------------------------------------
    # Multi-Process Leader Election (Database-Backed)
    # ------------------------------------------------------------------------

    def _try_acquire_or_renew_leader(self, db: Session) -> bool:
        """
        Database-backed leader election using 'scheduler_process_locks'.
        Ensures only one process across multiple Uvicorn workers evaluates positions.
        """
        now_utc = datetime.now(timezone.utc)
        expires_at = now_utc + timedelta(seconds=self.LEADER_LEASE_SECONDS)

        try:
            lock = (
                db.query(SchedulerProcessLock)
                .filter(SchedulerProcessLock.lock_name == self.LEADER_LOCK_KEY)
                .first()
            )

            if not lock:
                lock = SchedulerProcessLock(
                    lock_name=self.LEADER_LOCK_KEY,
                    holder_id=self.worker_id,
                    acquired_at=now_utc,
                    expires_at=expires_at,
                    heartbeat_at=now_utc,
                )
                db.add(lock)
                db.commit()
                self._is_leader = True
                return True

            lock_exp = lock.expires_at if lock.expires_at.tzinfo else lock.expires_at.replace(tzinfo=timezone.utc)

            # Re-acquire expired lease or renew own lease
            if lock_exp <= now_utc or lock.holder_id == self.worker_id:
                lock.holder_id = self.worker_id
                lock.acquired_at = now_utc if lock.holder_id != self.worker_id else lock.acquired_at
                lock.expires_at = expires_at
                lock.heartbeat_at = now_utc
                db.commit()
                self._is_leader = True
                return True

            # Held by another active worker
            self._is_leader = False
            return False
        except Exception as exc:
            app_logger.error("Error in monitor leader election: {}", exc)
            db.rollback()
            self._is_leader = False
            return False

    def _release_leader_lock(self, db: Session) -> None:
        """Releases the leader lock if held by this worker."""
        try:
            lock = (
                db.query(SchedulerProcessLock)
                .filter(
                    SchedulerProcessLock.lock_name == self.LEADER_LOCK_KEY,
                    SchedulerProcessLock.holder_id == self.worker_id,
                )
                .first()
            )
            if lock:
                db.delete(lock)
                db.commit()
            self._is_leader = False
        except Exception as exc:
            app_logger.warning("Failed to release monitor leader lock: {}", exc)
            db.rollback()

    # ------------------------------------------------------------------------
    # Market Session & Timing Validation
    # ------------------------------------------------------------------------

    def check_session(self, now_kol: Optional[datetime] = None) -> Tuple[bool, str]:
        """
        Validates whether trading session is active (09:15 - 15:30 IST on trading days).
        Returns (is_active, reason).
        """
        if self.mode_override == "FORCE_ACTIVE":
            return True, "FORCE_SIMULATED_ACTIVE"
        if self.mode_override == "PAUSED":
            return False, "MONITOR_PAUSED"

        now_k = now_kol or datetime.now(KOLKATA_TZ)
        today = now_k.date()

        if not CalendarService.is_trading_day(today):
            return False, f"NON_TRADING_DAY ({now_k.strftime('%A, %Y-%m-%d')})"

        current_min = now_k.hour * 60 + now_k.minute
        open_min = 9 * 60 + 15
        close_min = 15 * 60 + 30

        if current_min < open_min:
            return False, f"PRE_MARKET ({now_k.strftime('%H:%M:%S')} < 09:15 IST)"
        if current_min >= close_min:
            return False, f"POST_MARKET ({now_k.strftime('%H:%M:%S')} >= 15:30 IST)"

        return True, "REGULAR_MARKET_HOURS"

    # ------------------------------------------------------------------------
    # Main Monitoring Loop
    # ------------------------------------------------------------------------

    def _monitoring_loop(self) -> None:
        """Continuous background execution loop."""
        app_logger.info("Entering intraday options monitor loop for worker {}", self.worker_id)
        while not self._stop_event.is_set():
            start_ts = time.monotonic()
            try:
                self.evaluate_cycle()
            except Exception as exc:
                self._consecutive_errors += 1
                self._last_error = str(exc)
                app_logger.error("Unhandled error in options monitor cycle: {}", exc)
            else:
                self._consecutive_errors = 0
                self._last_error = None

            # Sleep remaining time until next interval
            elapsed = time.monotonic() - start_ts
            sleep_time = max(0.2, self.interval_seconds - elapsed)
            self._stop_event.wait(timeout=sleep_time)

    def evaluate_cycle(self, external_db: Optional[Session] = None) -> Dict[str, Any]:
        """
        Executes a single monitoring cycle.
        Can be invoked automatically by the loop or directly by tests.
        """
        now_utc = datetime.now(timezone.utc)
        now_kol = datetime.now(KOLKATA_TZ)

        session_created = False
        db = external_db
        if db is None:
            db = SessionLocal()
            session_created = True

        try:
            # 1. Multi-Process Leader Election Check
            is_leader = self._try_acquire_or_renew_leader(db)
            if not is_leader and external_db is None:
                # Follower standby: sleep and do not duplicate evaluation
                return {
                    "status": "STANDBY",
                    "worker_id": self.worker_id,
                    "is_leader": False,
                    "message": "Standby worker: lock held by another process leader.",
                }

            # 2. Session Validation
            is_active_session, session_reason = self.check_session(now_kol)

            # Query open long option positions
            open_positions = (
                db.query(SimulatedPosition)
                .filter(
                    SimulatedPosition.status == "OPEN",
                    SimulatedPosition.direction == "LONG",
                )
                .all()
            )
            opt_positions = [
                p for p in open_positions
                if OptionsRiskManager.is_option_contract(p.symbol, db=db)
            ]

            if not opt_positions:
                self.exit_protection_status = "AUTOMATIC_EXIT_PROTECTION_AVAILABLE"
                self._stale_warning = None
                self.last_evaluation_timestamp = now_utc
                self.next_evaluation_timestamp = now_utc + timedelta(seconds=self.interval_seconds)
                return {
                    "status": "RUNNING" if is_active_session else "IDLE_OFF_HOURS",
                    "exit_protection_status": "AUTOMATIC_EXIT_PROTECTION_AVAILABLE",
                    "is_leader": True,
                    "positions_evaluated": 0,
                    "positions_exited": 0,
                    "session_reason": session_reason,
                }

            # If outside regular hours and NOT in force mode:
            # Check if past mandatory cutoff (15:15 IST) -> must execute mandatory square-off!
            cfg = OptionsRiskManager.get_strategy_config()
            cutoff_h, cutoff_m = map(int, cfg.get("exit_cutoff_ist", "15:15").split(":"))
            is_past_mandatory_cutoff = (now_kol.hour > cutoff_h or (now_kol.hour == cutoff_h and now_kol.minute >= cutoff_m))

            if not is_active_session and self.mode_override != "FORCE_ACTIVE" and not is_past_mandatory_cutoff:
                self.last_evaluation_timestamp = now_utc
                self.next_evaluation_timestamp = now_utc + timedelta(seconds=self.interval_seconds)
                return {
                    "status": "OFF_HOURS_SUSPENDED",
                    "exit_protection_status": self.exit_protection_status,
                    "session_reason": session_reason,
                    "positions_monitored": len(opt_positions),
                }

            # 3. Market Data Freshness & Price Collection
            force_prices: Dict[str, float] = {}
            has_stale_data = False
            stale_details = []
            affected_syms = []

            for pos in opt_positions:
                px, is_fresh, age, source, prov, stale_reason, stale_type = self._resolve_option_price_and_freshness(pos, db)
                if px is not None:
                    force_prices[pos.position_id] = px
                    force_prices[pos.symbol] = px

                if not is_fresh and not is_past_mandatory_cutoff:
                    has_stale_data = True
                    stale_details.append(f"{pos.symbol} [{stale_reason}]")
                    affected_syms.append(pos.symbol)
                    pos.safety_status = "STALE_DATA_PROTECTED"
                    pos.mtm_status = "STALE"
                else:
                    if pos.safety_status in ("STALE_DATA_PROTECTED", "STALE_DATA_SUSPENDED"):
                        # Restore previous momentum mode if highest_price_seen warranted it, else NORMAL
                        cfg = OptionsRiskManager.get_strategy_config()
                        normal_tgt = cfg.get("normal_profit_target", 1500.0)
                        max_gross = ((pos.highest_price_seen or pos.average_entry_price) - pos.average_entry_price) * pos.quantity
                        if max_gross >= normal_tgt:
                            pos.safety_status = "EXCEPTIONAL_MOMENTUM_RUN"
                        else:
                            pos.safety_status = "NORMAL"
                        pos.mtm_status = "VALID"

            db.commit()

            if has_stale_data and not is_past_mandatory_cutoff:
                self.exit_protection_status = "AUTOMATIC_EXIT_PROTECTION_UNAVAILABLE"
                self.affected_positions = affected_syms
                self._stale_warning = (
                    f"AUTOMATIC_EXIT_PROTECTION_UNAVAILABLE: Stale or interrupted market feed ({'; '.join(stale_details)}). "
                    f"Automated protective exits suspended. Displayed prices reflect last known quotes, NOT current executable prices."
                )
                self.last_evaluation_timestamp = now_utc
                self.next_evaluation_timestamp = now_utc + timedelta(seconds=self.interval_seconds)
                return {
                    "status": "DEGRADED",
                    "exit_protection_status": "AUTOMATIC_EXIT_PROTECTION_UNAVAILABLE",
                    "is_leader": True,
                    "stale_feed_warning": self._stale_warning,
                    "affected_positions": affected_syms,
                    "positions_monitored": len(opt_positions),
                    "positions_exited": 0,
                }

            self.exit_protection_status = "AUTOMATIC_EXIT_PROTECTION_AVAILABLE"
            self.affected_positions = []
            self._stale_warning = None

            # 4. Evaluate Trades Under Cross-Process Lock
            with CrossProcessExecutionLock.acquire():
                eval_res = IntradayOptionsStrategyService.evaluate_intraday_option_trades(
                    db=db,
                    force_price_update=force_prices,
                    allow_momentum_run=True,
                )

            # Update Telemetry
            self.last_evaluation_timestamp = now_utc
            self.next_evaluation_timestamp = now_utc + timedelta(seconds=self.interval_seconds)
            self.last_price_update_timestamp = now_utc
            if eval_res.positions_exited > 0:
                self.positions_exited_total += eval_res.positions_exited
                exited_trades = [t for t in eval_res.trades_evaluated if t.get("action") in ("EXITED", "SQUARED_OFF")]
                if exited_trades:
                    self.latest_trigger = exited_trades[-1]
                    app_logger.info(
                        "Automated Monitor [{}] executed {} exits: {}",
                        self.worker_id, len(exited_trades), [t.get("exit_reason") for t in exited_trades]
                    )

            res_dict = {
                "status": "RUNNING",
                "exit_protection_status": "AUTOMATIC_EXIT_PROTECTION_AVAILABLE",
                "is_leader": True,
                "worker_id": self.worker_id,
                "positions_evaluated": eval_res.positions_evaluated,
                "positions_exited": eval_res.positions_exited,
                "trades_evaluated": eval_res.trades_evaluated,
            }
            self.last_eval_result = res_dict
            return res_dict
        finally:
            if session_created:
                db.close()

    # ------------------------------------------------------------------------
    # Price Resolution and Freshness Verification
    # ------------------------------------------------------------------------

    def _resolve_option_price_and_freshness(
        self, pos: SimulatedPosition, db: Session
    ) -> Tuple[Optional[float], bool, float, str, str, Optional[str], str]:
        """
        Determines current option price and data freshness.
        Returns: (price, is_fresh, age_seconds, source, provenance, stale_reason, stale_type).
        """
        now_utc = datetime.now(timezone.utc)
        sym = pos.symbol.upper()

        # 1. Check if direct quote exists in SimulatedWebSocketFeed
        quote = simulated_feed._quotes.get(sym) or simulated_feed._quotes.get(pos.symbol)
        if quote:
            q_time = quote.get("timestamp") or now_utc
            q_dt = q_time if q_time.tzinfo else q_time.replace(tzinfo=timezone.utc)
            age = (now_utc - q_dt).total_seconds()
            if simulated_feed.is_interrupted:
                return float(quote["last_price"]), False, age, "SIMULATED_FEED_DIRECT", "SIMULATED", "Feed interrupted / disconnected", "FEED_INTERRUPTED"
            if age > self.MAX_STALE_FEED_AGE_SECONDS:
                return float(quote["last_price"]), False, age, "SIMULATED_FEED_DIRECT", "SIMULATED", f"Quote age {age:.1f}s exceeds threshold {self.MAX_STALE_FEED_AGE_SECONDS:.1f}s", "STALE_QUOTE"
            return float(quote["last_price"]), True, age, "SIMULATED_FEED_DIRECT", "SIMULATED", None, "FRESH"

        # 2. Derive option price from underlying spot feed (e.g. NIFTY 50)
        underlying_key = "NSE_INDEX|Nifty 50"
        if "BANK" in sym:
            underlying_key = "NSE_INDEX|Nifty Bank"

        spot_quote = simulated_feed._quotes.get(underlying_key)
        if spot_quote:
            q_time = spot_quote.get("timestamp") or now_utc
            q_dt = q_time if q_time.tzinfo else q_time.replace(tzinfo=timezone.utc)
            age = (now_utc - q_dt).total_seconds()
            spot_current = float(spot_quote["last_price"])
            spot_base = float(spot_quote.get("open") or spot_current)
            drift_pts = (spot_current - spot_base)
            delta = 0.50 if "CE" in sym else -0.50
            estimated_price = max(0.05, round(pos.average_entry_price + (drift_pts * delta), 2))

            if simulated_feed.is_interrupted:
                return estimated_price, False, age, "DERIVED_FROM_SPOT_FEED", "SIMULATED", "Underlying spot feed interrupted / disconnected", "FEED_INTERRUPTED"
            if age > self.MAX_STALE_FEED_AGE_SECONDS:
                return estimated_price, False, age, "DERIVED_FROM_SPOT_FEED", "SIMULATED", f"Underlying spot age {age:.1f}s exceeds threshold {self.MAX_STALE_FEED_AGE_SECONDS:.1f}s", "STALE_QUOTE"
            return estimated_price, True, age, "DERIVED_FROM_SPOT_FEED", "SIMULATED", None, "FRESH"

        # 3. Fallback to pos.current_market_price with freshness from pos.updated_at
        pos_time = pos.updated_at or pos.entry_time or now_utc
        pos_dt = pos_time if pos_time.tzinfo else pos_time.replace(tzinfo=timezone.utc)
        age = (now_utc - pos_dt).total_seconds()
        current_px = float(pos.current_market_price or pos.average_entry_price)
        if simulated_feed.is_interrupted:
            return current_px, False, age, "POSITION_RECORD_PRICE", "SIMULATED", "Feed interrupted / disconnected", "FEED_INTERRUPTED"
        if age > self.MAX_STALE_FEED_AGE_SECONDS:
            return current_px, False, age, "POSITION_RECORD_PRICE", "SIMULATED", f"Position quote age {age:.1f}s exceeds threshold {self.MAX_STALE_FEED_AGE_SECONDS:.1f}s", "STALE_QUOTE"
        return current_px, True, age, "POSITION_RECORD_PRICE", "SIMULATED", None, "FRESH"

    # ------------------------------------------------------------------------
    # Telemetry and Control API
    # ------------------------------------------------------------------------

    def release_leader(self, db: Optional[Session] = None) -> None:
        """Explicitly releases leader lock (used during process failover and testing)."""
        session_created = False
        if db is None:
            db = SessionLocal()
            session_created = True
        try:
            self._release_leader_lock(db)
        finally:
            if session_created:
                db.close()

    def get_status(self, db: Optional[Session] = None) -> OptionsMonitorStatusResponse:
        """Builds real-time operational status for UI display."""
        session_created = False
        if db is None:
            db = SessionLocal()
            session_created = True

        try:
            now_utc = datetime.now(timezone.utc)
            now_kol = datetime.now(KOLKATA_TZ)
            is_active_session, session_label = self.check_session(now_kol)

            # Determine composite status
            if not self._is_running:
                composite_status = "STOPPED"
            elif self._stale_warning:
                composite_status = "DEGRADED"
            elif not self._is_leader:
                composite_status = "STANDBY"
            else:
                composite_status = "RUNNING"

            # Monitored positions details
            open_positions = (
                db.query(SimulatedPosition)
                .filter(
                    SimulatedPosition.status == "OPEN",
                    SimulatedPosition.direction == "LONG",
                )
                .all()
            )
            opt_positions = [
                p for p in open_positions
                if OptionsRiskManager.is_option_contract(p.symbol, db=db)
            ]

            cfg = OptionsRiskManager.get_strategy_config()
            active_rules = {
                "planned_per_trade_loss": cfg.get("planned_per_trade_loss", 500.0),
                "normal_profit_target": cfg.get("normal_profit_target", 1500.0),
                "exceptional_profit_cap": cfg.get("exceptional_profit_cap", 4000.0),
                "trailing_stop_enabled": cfg.get("trailing_stop_enabled", True),
                "trailing_stop_distance_points": cfg.get("trailing_stop_distance_points", 15.0),
                "entry_cutoff_ist": cfg.get("entry_cutoff_ist", "15:00"),
                "exit_cutoff_ist": cfg.get("exit_cutoff_ist", "15:15"),
                "failsafe_eod_cutoff_ist": "15:20",
                "stale_threshold_seconds": self.MAX_STALE_FEED_AGE_SECONDS,
            }

            positions_detail = []
            for p in opt_positions:
                px = float(p.current_market_price or p.average_entry_price)
                gross = round((px - p.average_entry_price) * p.quantity, 2)
                net = round(gross - float(p.total_costs or 0.0), 2)
                is_stale_pos = (p.safety_status == "STALE_DATA_PROTECTED")
                positions_detail.append({
                    "position_id": p.position_id,
                    "symbol": p.symbol,
                    "quantity": p.quantity,
                    "entry_price": p.average_entry_price,
                    "current_price": px,
                    "last_valid_price": px,
                    "last_valid_timestamp": p.updated_at.isoformat() if p.updated_at else (p.entry_time.isoformat() if p.entry_time else None),
                    "is_executable_price": not is_stale_pos,
                    "is_stale": is_stale_pos,
                    "exit_protection_status": "AUTOMATIC_EXIT_PROTECTION_UNAVAILABLE" if is_stale_pos else "AUTOMATIC_EXIT_PROTECTION_AVAILABLE",
                    "highest_price_seen": p.highest_price_seen or px,
                    "trailing_stop_price": p.trailing_stop_price,
                    "gross_pnl": gross,
                    "net_pnl": net,
                    "mode": "EXCEPTIONAL_MOMENTUM_RUN" if p.safety_status == "EXCEPTIONAL_MOMENTUM_RUN" else "NORMAL",
                    "safety_status": p.safety_status or "NORMAL",
                })

            return OptionsMonitorStatusResponse(
                status=composite_status,
                is_leader=self._is_leader,
                worker_id=self.worker_id,
                monitoring_interval_seconds=self.interval_seconds,
                price_refresh_cadence_seconds=self.price_cadence_seconds,
                session_status="ACTIVE" if is_active_session else session_label,
                data_freshness_status="STALE" if self._stale_warning else "FRESH",
                data_provenance="SIMULATED",
                exit_protection_status=self.exit_protection_status,
                stale_threshold_seconds=self.MAX_STALE_FEED_AGE_SECONDS,
                underlying_freshness_status=self.underlying_freshness_status,
                option_freshness_status=self.option_freshness_status,
                affected_positions=self.affected_positions,
                open_positions_monitored=len(opt_positions),
                positions_exited_total=self.positions_exited_total,
                last_evaluation_timestamp=self.last_evaluation_timestamp,
                next_evaluation_timestamp=self.next_evaluation_timestamp,
                last_price_update_timestamp=self.last_price_update_timestamp,
                active_rules=active_rules,
                latest_trigger=self.latest_trigger,
                stale_feed_warning=self._stale_warning,
                last_error=self._last_error,
                positions_detail=positions_detail,
            )
        finally:
            if session_created:
                db.close()

    def control_monitor(
        self,
        action: str,
        monitoring_interval_seconds: Optional[float] = None,
        mode_override: Optional[str] = None,
        db: Optional[Session] = None,
    ) -> OptionsMonitorStatusResponse:
        """Processes control requests (START, STOP, PAUSE, RESUME, FORCE_EVALUATE)."""
        act = action.upper()
        if monitoring_interval_seconds is not None and monitoring_interval_seconds >= 0.5:
            self.interval_seconds = float(monitoring_interval_seconds)

        if mode_override is not None:
            self.mode_override = mode_override.upper()

        if act == "START" or act == "RESUME":
            self.mode_override = "AUTO"
            self.start_monitoring()
        elif act == "STOP":
            self.stop_monitoring()
        elif act == "PAUSE":
            self.mode_override = "PAUSED"
        elif act == "FORCE_EVALUATE":
            self.evaluate_cycle(external_db=db)
        else:
            raise BadRequestError(f"Unknown monitor control action: '{action}'")

        return self.get_status(db=db)


# Global Singleton Instance
options_monitor = IntradayOptionsMonitorService.get_instance()
