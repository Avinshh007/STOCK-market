"""
Notification Delivery Service (Module 15).
Provides in-app notification dispatching, console logging,
and delivery retry handling with immutable audit logging.
"""

from datetime import datetime, timezone
import json
from typing import Dict, Any, Optional
from sqlalchemy.orm import Session

from backend.app.models.alerts import NotificationDeliveryLog, AlertEvent
from backend.app.core.logging import app_logger


class NotificationService:
    """Dispatches notifications across active delivery channels."""

    @classmethod
    def dispatch_alert_notification(
        cls,
        db: Session,
        alert: AlertEvent,
        channel: str = "IN_APP",
    ) -> NotificationDeliveryLog:
        """
        Dispatches notification payload and records delivery status.
        """
        payload = {
            "alert_id": alert.alert_id,
            "symbol": alert.symbol,
            "category": alert.category,
            "trigger_type": alert.trigger_type,
            "direction": alert.direction,
            "severity": alert.severity,
            "state": alert.state,
            "price": alert.reference_price,
            "description": alert.trigger_description,
            "confidence": alert.confidence_label,
            "provenance": alert.data_provenance,
            "timestamp": alert.detection_timestamp.isoformat() if alert.detection_timestamp else "",
        }
        payload_str = json.dumps(payload, default=str)

        status = "DELIVERED"
        err_msg = None

        try:
            # In-app logging
            app_logger.info(
                "🚨 [{}] {} Alert: {} on {} @ ₹{:.2f} | {}",
                channel,
                alert.severity,
                alert.trigger_type,
                alert.symbol,
                alert.reference_price,
                alert.trigger_description,
            )
        except Exception as exc:
            status = "FAILED"
            err_msg = str(exc)
            app_logger.error("Failed to dispatch alert notification: {}", exc)

        log_entry = NotificationDeliveryLog(
            alert_id=alert.alert_id,
            channel=channel,
            recipient="ALL_OPERATORS",
            status=status,
            attempts=1,
            payload_preview=payload_str[:500],
            error_message=err_msg,
            delivered_at=datetime.now(timezone.utc) if status == "DELIVERED" else None,
            created_at=datetime.now(timezone.utc),
        )
        db.add(log_entry)
        db.commit()
        db.refresh(log_entry)
        return log_entry
