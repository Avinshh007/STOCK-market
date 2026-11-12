"""
Safety Controller & Emergency Kill-Switch Engine (Module 16).
Provides centralized kill-switch trip/resume management, safety pauses,
and automatic lockout enforcement with immutable event audit logging.
"""

from datetime import datetime, timezone, timedelta
import json
from typing import Optional, Tuple
from sqlalchemy.orm import Session

from backend.app.models.risk import SafetyControlState, KillSwitchEvent, RiskLimitUsage
from backend.app.models.system import SystemAuditLog
from backend.app.core.logging import app_logger


class SafetyController:
    """Controls emergency kill switch and automatic risk lockouts."""

    @classmethod
    def get_or_create_state(cls, db: Session) -> SafetyControlState:
        """Retrieves or initializes singleton safety control state."""
        state = db.query(SafetyControlState).first()
        if not state:
            state = SafetyControlState(
                is_kill_switch_active=False,
                pause_all_alerts=False,
                pause_opportunity_alerts=False,
                pause_risk_assessment=False,
                auto_lockout_active=False,
            )
            db.add(state)
            db.commit()
            db.refresh(state)
        return state

    @classmethod
    def is_kill_switch_active(cls, db: Session) -> bool:
        """Returns True if the emergency kill switch is currently engaged."""
        state = cls.get_or_create_state(db)
        return state.is_kill_switch_active

    @classmethod
    def trip_kill_switch(
        cls,
        db: Session,
        operator: str,
        reason: str,
    ) -> SafetyControlState:
        """
        Engages the emergency kill switch.
        Blocks new confirmed alerts and prevents hypothetical proposals from receiving risk approval.
        """
        state = cls.get_or_create_state(db)
        state.is_kill_switch_active = True
        state.last_tripped_at = datetime.now(timezone.utc)
        state.tripped_by = operator
        state.trip_reason = reason
        state.updated_at = datetime.now(timezone.utc)

        # Record immutable audit log
        event = KillSwitchEvent(
            action="ACTIVATED",
            operator=operator,
            reason=reason,
            active_safety_state_json=json.dumps({
                "is_kill_switch_active": True,
                "pause_all_alerts": state.pause_all_alerts,
                "pause_risk_assessment": state.pause_risk_assessment,
            }),
            timestamp=datetime.now(timezone.utc),
        )
        db.add(event)

        audit = SystemAuditLog(
            event_type="KILL_SWITCH_TRIPPED",
            source=f"OPERATOR:{operator}",
            message=f"Emergency kill switch activated: {reason}",
            level="CRITICAL",
            created_at=datetime.now(timezone.utc),
        )
        db.add(audit)
        db.commit()
        db.refresh(state)

        app_logger.warning("🚨 EMERGENCY KILL SWITCH ACTIVATED by {} | Reason: {}", operator, reason)
        return state

    @classmethod
    def resume_operations(
        cls,
        db: Session,
        operator: str,
        acknowledgement: str,
        reason: str,
    ) -> Tuple[bool, str, Optional[SafetyControlState]]:
        """
        Manually deactivates the emergency kill switch after safety validation.
        Requires explicit acknowledgement text.
        """
        if len(acknowledgement.strip()) < 5:
            return False, "Acknowledgement statement is required to confirm safety verification.", None

        state = cls.get_or_create_state(db)
        state.is_kill_switch_active = False
        state.auto_lockout_active = False
        state.updated_at = datetime.now(timezone.utc)

        event = KillSwitchEvent(
            action="RESUMED",
            operator=operator,
            reason=f"Resume: {reason} | Ack: {acknowledgement}",
            active_safety_state_json=json.dumps({"is_kill_switch_active": False}),
            timestamp=datetime.now(timezone.utc),
        )
        db.add(event)

        audit = SystemAuditLog(
            event_type="KILL_SWITCH_RESUMED",
            source=f"OPERATOR:{operator}",
            message=f"Kill switch resumed: {reason} (Ack: {acknowledgement})",
            level="INFO",
            created_at=datetime.now(timezone.utc),
        )
        db.add(audit)
        db.commit()
        db.refresh(state)

        app_logger.info("✅ Kill switch resumed by {} | Reason: {}", operator, reason)
        return True, "Kill switch successfully deactivated. Normal operations resumed.", state

    @classmethod
    def update_safety_pauses(
        cls,
        db: Session,
        pause_all_alerts: Optional[bool],
        pause_opportunity_alerts: Optional[bool],
        pause_risk_assessment: Optional[bool],
        operator: str = "OPERATOR",
        reason: Optional[str] = None,
    ) -> SafetyControlState:
        """Toggles fine-grained safety pause switches."""
        state = cls.get_or_create_state(db)
        if pause_all_alerts is not None:
            state.pause_all_alerts = pause_all_alerts
        if pause_opportunity_alerts is not None:
            state.pause_opportunity_alerts = pause_opportunity_alerts
        if pause_risk_assessment is not None:
            state.pause_risk_assessment = pause_risk_assessment

        state.updated_at = datetime.now(timezone.utc)

        audit = SystemAuditLog(
            event_type="SAFETY_PAUSE_UPDATE",
            source=f"OPERATOR:{operator}",
            message=f"Safety pauses updated: alerts={state.pause_all_alerts}, opps={state.pause_opportunity_alerts}, risk={state.pause_risk_assessment} | Reason: {reason or 'None'}",
            level="WARNING",
            created_at=datetime.now(timezone.utc),
        )
        db.add(audit)
        db.commit()
        db.refresh(state)
        app_logger.info(
            "Safety pause controls updated by {}: alerts={}, opps={}, risk={} | Reason: {}",
            operator, state.pause_all_alerts, state.pause_opportunity_alerts, state.pause_risk_assessment, reason
        )
        return state
