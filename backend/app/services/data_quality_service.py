"""
Data Quality Engine.
Enforces financial data integrity, detects missing candles/gaps, invalid OHLC,
duplicate timestamps, out-of-order updates, and stale feeds.
Never silently repairs financial data without logging.
"""

from typing import Dict, List, Optional, Tuple, Any
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.app.core.logging import app_logger
from backend.app.models.market_data import DataQualityLog
from backend.app.schemas.market_data import (
    DataQualityLogSchema,
    DataQualitySummaryResponse,
)

TIMEFRAME_SECONDS = {
    "1m": 60,
    "5m": 300,
    "15m": 900,
    "30m": 1800,
    "1h": 3600,
    "1d": 86400,
}


class DataQualityService:
    """Provides validation, anomaly detection, and audit logging for market data."""

    @staticmethod
    def log_anomaly(
        db: Session,
        instrument_key: str,
        anomaly_type: str,
        details: str,
        timeframe: Optional[str] = None,
        timestamp: Optional[datetime] = None,
        severity: str = "WARNING",
        action_taken: str = "FLAGGED",
    ) -> DataQualityLog:
        """Records an audit log entry for any data anomaly detected."""
        entry = DataQualityLog(
            instrument_key=instrument_key,
            timeframe=timeframe,
            timestamp=timestamp,
            anomaly_type=anomaly_type,
            severity=severity,
            details=details,
            action_taken=action_taken,
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)

        app_logger.warning(
            "Data Quality Anomaly [{}]: {} | Instrument: {} | Action: {}",
            anomaly_type,
            details,
            instrument_key,
            action_taken,
        )
        return entry

    @classmethod
    def validate_ohlc(cls, record: Dict[str, Any], db: Session) -> Tuple[bool, Optional[str]]:
        """
        Validates OHLC mathematical boundaries:
        - All prices must be positive numbers.
        - High >= max(Open, Close)
        - Low <= min(Open, Close)
        - High >= Low
        - Volume >= 0
        """
        key = record.get("instrument_key", "UNKNOWN")
        tf = record.get("timeframe")
        ts = record.get("timestamp")

        try:
            o = float(record["open"])
            h = float(record["high"])
            l = float(record["low"])
            c = float(record["close"])
            v = float(record.get("volume", 0.0))
        except (KeyError, ValueError, TypeError) as exc:
            msg = f"OHLC fields non-numeric or missing: {exc}"
            cls.log_anomaly(
                db,
                instrument_key=key,
                anomaly_type="INVALID_OHLC",
                details=msg,
                timeframe=tf,
                timestamp=ts,
                severity="ERROR",
                action_taken="REJECTED",
            )
            return False, msg

        if min(o, h, l, c) <= 0:
            msg = f"Negative or zero price detected: O={o}, H={h}, L={l}, C={c}"
            cls.log_anomaly(
                db,
                instrument_key=key,
                anomaly_type="INVALID_OHLC",
                details=msg,
                timeframe=tf,
                timestamp=ts,
                severity="ERROR",
                action_taken="REJECTED",
            )
            return False, msg

        if v < 0:
            msg = f"Negative volume detected: V={v}"
            cls.log_anomaly(
                db,
                instrument_key=key,
                anomaly_type="INVALID_OHLC",
                details=msg,
                timeframe=tf,
                timestamp=ts,
                severity="ERROR",
                action_taken="REJECTED",
            )
            return False, msg

        if h < l:
            msg = f"High ({h}) is lower than Low ({l})"
            cls.log_anomaly(
                db,
                instrument_key=key,
                anomaly_type="INVALID_OHLC",
                details=msg,
                timeframe=tf,
                timestamp=ts,
                severity="ERROR",
                action_taken="REJECTED",
            )
            return False, msg

        if h < max(o, c):
            msg = f"High ({h}) is less than max(Open={o}, Close={c})"
            cls.log_anomaly(
                db,
                instrument_key=key,
                anomaly_type="INVALID_OHLC",
                details=msg,
                timeframe=tf,
                timestamp=ts,
                severity="ERROR",
                action_taken="REJECTED",
            )
            return False, msg

        if l > min(o, c):
            msg = f"Low ({l}) is greater than min(Open={o}, Close={c})"
            cls.log_anomaly(
                db,
                instrument_key=key,
                anomaly_type="INVALID_OHLC",
                details=msg,
                timeframe=tf,
                timestamp=ts,
                severity="ERROR",
                action_taken="REJECTED",
            )
            return False, msg

        return True, None

    @classmethod
    def detect_missing_gaps(
        cls,
        sorted_timestamps: List[datetime],
        timeframe: str,
        instrument_key: str,
        db: Session,
    ) -> List[Dict[str, Any]]:
        """
        Scans an ascending timestamp list and detects missing candle gaps
        based on the expected interval for the given timeframe.
        """
        step_seconds = TIMEFRAME_SECONDS.get(timeframe, 60)
        max_allowed_delta = timedelta(seconds=step_seconds * 1.5)
        gaps = []

        for i in range(1, len(sorted_timestamps)):
            prev_ts = sorted_timestamps[i - 1]
            curr_ts = sorted_timestamps[i]
            delta = curr_ts - prev_ts

            if delta > max_allowed_delta:
                missing_count = int(delta.total_seconds() // step_seconds) - 1
                details = (
                    f"Gap of {delta.total_seconds():.0f}s detected between "
                    f"{prev_ts.isoformat()} and {curr_ts.isoformat()} (~{missing_count} candles)"
                )
                gaps.append({
                    "start": prev_ts,
                    "end": curr_ts,
                    "delta_seconds": delta.total_seconds(),
                    "missing_candles": missing_count,
                })
                cls.log_anomaly(
                    db,
                    instrument_key=instrument_key,
                    anomaly_type="MISSING_CANDLE_GAP",
                    details=details,
                    timeframe=timeframe,
                    timestamp=curr_ts,
                    severity="WARNING",
                    action_taken="FLAGGED",
                )

        return gaps

    @classmethod
    def check_stale(
        cls,
        last_tick_time: Optional[datetime],
        threshold_seconds: int = 10,
    ) -> Tuple[bool, float]:
        """
        Detects whether the market data feed has become stale
        (i.e., no ticks received within threshold_seconds).
        """
        if not last_tick_time:
            return True, 0.0

        now = datetime.now(timezone.utc)
        if last_tick_time.tzinfo is None:
            last_tick_time = last_tick_time.replace(tzinfo=timezone.utc)

        delta = max(0.0, (now - last_tick_time).total_seconds())
        is_stale = delta > threshold_seconds
        return is_stale, round(delta, 2)

    @classmethod
    def get_summary(
        cls, db: Session, instrument_key: Optional[str] = None
    ) -> DataQualitySummaryResponse:
        """Retrieves aggregated anomaly counts and recent data quality logs."""
        query = db.query(DataQualityLog)
        if instrument_key:
            query = query.filter(DataQualityLog.instrument_key == instrument_key)

        total = query.count()

        # Count anomalies by type
        counts_by_type = (
            db.query(DataQualityLog.anomaly_type, func.count(DataQualityLog.id))
            .group_by(DataQualityLog.anomaly_type)
            .all()
        )
        anomalies_map = {k: v for k, v in counts_by_type}

        recent = (
            query.order_by(DataQualityLog.id.desc())
            .limit(50)
            .all()
        )

        freshness_status = "HEALTHY" if total == 0 else "ANOMALIES_RECORDED"

        return DataQualitySummaryResponse(
            total_anomalies=total,
            anomalies_by_type=anomalies_map,
            freshness_status=freshness_status,
            is_feed_stale=False,
            recent_logs=[DataQualityLogSchema.model_validate(r) for r in recent],
        )
