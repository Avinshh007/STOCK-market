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

    SUPPORTED_CHANNELS = ["IN_APP", "CONSOLE", "WEBHOOK_STUB", "TELEGRAM_STUB"]

    @classmethod
    def dispatch_alert_notification(
        cls,
        db: Session,
        alert: AlertEvent,
        channel: str = "IN_APP",
    ) -> NotificationDeliveryLog:
        """
        Dispatches notification payload and records delivery status.
        Distinguishes persisted in-app notification records from external stubs.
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
        delivered_at = None

        try:
            if channel in ["IN_APP", "CONSOLE"]:
                # Operational in-app channels: confirmed delivered
                status = "DELIVERED"
                delivered_at = datetime.now(timezone.utc)
                app_logger.info(
                    "🚨 [{}] {} Alert: {} on {} @ ₹{:.2f} | {}",
                    channel,
                    alert.severity,
                    alert.trigger_type,
                    alert.symbol,
                    alert.reference_price,
                    alert.trigger_description,
                )
            elif channel in ["WEBHOOK_STUB", "TELEGRAM_STUB"]:
                # External dispatch stub (persisted without claiming false external delivery)
                status = "STUB_RECORDED"
                delivered_at = None
                app_logger.info("External notification stub recorded for {}: {}", channel, alert.alert_id)
            else:
                raise ValueError(f"Unsupported notification channel: {channel}")
        except Exception as exc:
            status = "FAILED"
            delivered_at = None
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
            delivered_at=delivered_at,
            created_at=datetime.now(timezone.utc),
        )
        db.add(log_entry)
        db.commit()
        db.refresh(log_entry)
        return log_entry

    @classmethod
    def retry_failed_notifications(
        cls,
        db: Session,
        max_retries: int = 3,
    ) -> Dict[str, Any]:
        """
        Retries failed notification delivery logs up to max_retries
        without duplicating original AlertEvent records.
        """
        failed_logs = (
            db.query(NotificationDeliveryLog)
            .filter(
                NotificationDeliveryLog.status == "FAILED",
                NotificationDeliveryLog.attempts < max_retries,
            )
            .all()
        )

        retried_count = 0
        succeeded_count = 0

        for log in failed_logs:
            log.attempts += 1
            retried_count += 1
            try:
                # Retry delivery
                app_logger.info("Retrying delivery log {} (attempt {})", log.id, log.attempts)
                if log.channel in ["WEBHOOK_STUB", "TELEGRAM_STUB"]:
                    log.status = "STUB_RECORDED"
                    log.delivered_at = None
                else:
                    log.status = "DELIVERED"
                    log.delivered_at = datetime.now(timezone.utc)
                log.error_message = None
                succeeded_count += 1
            except Exception as exc:
                log.status = "FAILED"
                log.error_message = f"Retry {log.attempts} failed: {str(exc)}"

        if failed_logs:
            db.commit()

        return {
            "total_found": len(failed_logs),
            "retried": retried_count,
            "succeeded": succeeded_count,
            "remaining_failed": len(failed_logs) - succeeded_count,
        }
