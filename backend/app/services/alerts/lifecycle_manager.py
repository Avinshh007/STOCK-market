"""
Alert Lifecycle, Fingerprinting & Cooldown Manager (Module 15).
Ensures duplicate prevention, suppression of repetitive noise,
clean state transitions, and persistent audit logging.
"""

import hashlib
import json
import threading
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.app.models.alerts import AlertEvent, AlertLifecycleLog
from backend.app.core.logging import app_logger


class AlertLifecycleManager:
    """Manages alert deduplication, cooldowns, and immutable state transitions."""

    _lifecycle_lock = threading.RLock()

    SEVERITY_RANKS = {
        "LOW": 1,
        "MEDIUM": 2,
        "HIGH": 3,
        "CRITICAL": 4,
    }

    @classmethod
    def generate_fingerprint(
        cls,
        symbol: str,
        category: str,
        trigger_type: str,
        direction: Optional[str] = None,
        session_date: Optional[str] = None,
    ) -> str:
        """
        Creates a deterministic 64-character SHA-256 hash representing the trigger condition:
        symbol:category:trigger_type:direction:session_date.
        """
        s_date = session_date or datetime.now(timezone.utc).strftime("%Y-%m-%d")
        dir_str = (direction or "NONE").upper()
        raw = f"{symbol.upper()}:{category.upper()}:{trigger_type.upper()}:{dir_str}:{s_date}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    @classmethod
    def should_suppress_alert(
        cls,
        db: Session,
        fingerprint: str,
        new_severity: str,
        cooldown_minutes: int = 15,
    ) -> Tuple[bool, Optional[str]]:
        """
        Evaluates whether an alert should be suppressed due to active cooldown or snooze.
        Suppression is bypassed if:
        1. Previous alert is terminal (RESOLVED, INVALIDATED, EXPIRED) -> allows recurrence.
        2. New trigger escalates in severity over the previous active alert.
        """
        with cls._lifecycle_lock:
            recent = (
                db.query(AlertEvent)
                .filter(AlertEvent.fingerprint == fingerprint)
                .order_by(desc(AlertEvent.created_at))
                .first()
            )

            if not recent:
                return False, None

            # Terminal states allow recurrence of genuine alert events
            if recent.state in ["RESOLVED", "INVALIDATED", "EXPIRED"]:
                return False, None

            now = datetime.now(timezone.utc)

            # If recent alert is snoozed, check if snooze window has elapsed
            if recent.state == "SNOOZED" and recent.snoozed_until:
                snooze_time = recent.snoozed_until
                if snooze_time.tzinfo is None:
                    snooze_time = snooze_time.replace(tzinfo=timezone.utc)
                if now < snooze_time:
                    return True, f"Alert snoozed until {snooze_time.isoformat()}"

            created_time = recent.created_at
            if created_time.tzinfo is None:
                created_time = created_time.replace(tzinfo=timezone.utc)

            elapsed_mins = (now - created_time).total_seconds() / 60.0

            if elapsed_mins < cooldown_minutes:
                # Check for severity escalation
                old_rank = cls.SEVERITY_RANKS.get(recent.severity.upper(), 2)
                new_rank = cls.SEVERITY_RANKS.get(new_severity.upper(), 2)

                if new_rank > old_rank:
                    app_logger.info(
                        "Cooldown bypassed due to severity escalation: {} -> {} for alert {}",
                        recent.severity, new_severity, recent.alert_id
                    )
                    return False, f"Escalated from {recent.severity} to {new_severity}"
                else:
                    return True, f"Active cooldown: {elapsed_mins:.1f}m < {cooldown_minutes}m limit"

            return False, None

    @classmethod
    def transition_state(
        cls,
        db: Session,
        alert_id: str,
        new_state: str,
        reason: str,
        operator: str = "SYSTEM",
        snooze_until: Optional[datetime] = None,
    ) -> Optional[AlertEvent]:
        """
        Executes a thread-safe validated state transition and writes an immutable audit record.
        """
        with cls._lifecycle_lock:
            alert = db.query(AlertEvent).filter(AlertEvent.alert_id == alert_id).first()
            if not alert:
                return None

            old_state = alert.state
            alert.state = new_state
            if snooze_until:
                alert.snoozed_until = snooze_until

            alert.updated_at = datetime.now(timezone.utc)

            # Log transition
            audit_log = AlertLifecycleLog(
                alert_id=alert_id,
                from_state=old_state,
                to_state=new_state,
                reason=reason,
                operator=operator,
                timestamp=datetime.now(timezone.utc),
            )
            db.add(audit_log)
            db.commit()
            db.refresh(alert)

            app_logger.info(
                "Alert [{}] transitioned: {} -> {} | Reason: {}",
                alert_id, old_state, new_state, reason
            )
            return alert

    @classmethod
    def expire_stale_alerts(cls, db: Session) -> int:
        """
        Scans and expires active alerts whose expiration timestamp has elapsed.
        """
        with cls._lifecycle_lock:
            now = datetime.now(timezone.utc)
            active_states = ["DETECTED", "PENDING_CONFIRMATION", "CONFIRMED_ALERT"]
            stale_alerts = (
                db.query(AlertEvent)
                .filter(
                    AlertEvent.state.in_(active_states),
                    AlertEvent.expires_at.isnot(None),
                    AlertEvent.expires_at < now,
                )
                .all()
            )

            expired_count = 0
            for alt in stale_alerts:
                cls.transition_state(
                    db=db,
                    alert_id=alt.alert_id,
                    new_state="EXPIRED",
                    reason="Alert time horizon expired without resolution.",
                    operator="SYSTEM_SCHEDULER",
                )
                expired_count += 1

            return expired_count
