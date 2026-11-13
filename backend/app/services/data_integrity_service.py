"""
Market Data & Candle Sequence Integrity Service (Phase 12A Data Hardening).
Validates bar geometry (High >= Open/Close/Low), timestamp monotonicity,
duplicate candles, timeframe continuity / gap detection during trading hours,
and data provenance integrity across real and simulated feeds.
"""

from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
from typing import List, Dict, Any, Optional

from backend.app.core.logging import app_logger

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")

TIMEFRAME_MINUTES = {
    "1m": 1,
    "3m": 3,
    "5m": 5,
    "15m": 15,
    "30m": 30,
    "60m": 60,
    "1h": 60,
    "1d": 375,
}


class CandleIntegrityService:
    """Validates candle sequence continuity, geometry sanity, and provenance."""

    @classmethod
    def validate_candle_sequence(
        cls,
        candles: List[Dict[str, Any]],
        expected_timeframe: str = "1m",
        check_trading_hours_only: bool = True,
    ) -> Dict[str, Any]:
        """
        Validates a sequence of OHLCV candles:
        - Chronological order (no backward steps)
        - No duplicate timestamps
        - Geometry invariants:
            High >= max(Open, Close)
            Low <= min(Open, Close)
            High >= Low
            Volume >= 0
            Open, High, Low, Close > 0
        - Gap detection during active NSE trading hours (09:15 - 15:30 IST)
        """
        total_candles = len(candles)
        if total_candles == 0:
            return {
                "is_valid": True,
                "total_candles": 0,
                "anomalies_count": 0,
                "duplicate_count": 0,
                "out_of_order_count": 0,
                "geometry_violation_count": 0,
                "gap_count": 0,
                "integrity_score": 100.0,
                "issues": [],
            }

        issues: List[Dict[str, Any]] = []
        duplicate_count = 0
        out_of_order_count = 0
        geometry_violation_count = 0
        gap_count = 0

        tf_minutes = TIMEFRAME_MINUTES.get(expected_timeframe.lower(), 1)
        expected_delta = timedelta(minutes=tf_minutes)

        seen_timestamps = set()
        prev_dt: Optional[datetime] = None

        for idx, candle in enumerate(candles):
            raw_ts = candle.get("timestamp")
            if isinstance(raw_ts, str):
                try:
                    dt = datetime.fromisoformat(raw_ts.replace("Z", "+00:00"))
                except Exception:
                    issues.append({
                        "index": idx,
                        "type": "INVALID_TIMESTAMP_FORMAT",
                        "detail": f"Unparseable timestamp: {raw_ts}",
                    })
                    continue
            elif isinstance(raw_ts, datetime):
                dt = raw_ts
            else:
                issues.append({
                    "index": idx,
                    "type": "MISSING_TIMESTAMP",
                    "detail": f"Candle at index {idx} has no timestamp",
                })
                continue

            # Ensure timezone-aware
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=KOLKATA_TZ)
            else:
                dt = dt.astimezone(KOLKATA_TZ)

            ts_iso = dt.isoformat()

            # 1. Duplicate check
            if ts_iso in seen_timestamps:
                duplicate_count += 1
                issues.append({
                    "index": idx,
                    "timestamp": ts_iso,
                    "type": "DUPLICATE_TIMESTAMP",
                    "detail": f"Duplicate timestamp found at index {idx}: {ts_iso}",
                })
            seen_timestamps.add(ts_iso)

            # 2. Chronological order check
            if prev_dt is not None:
                if dt < prev_dt:
                    out_of_order_count += 1
                    issues.append({
                        "index": idx,
                        "timestamp": ts_iso,
                        "type": "OUT_OF_ORDER",
                        "detail": f"Candle at index {idx} ({ts_iso}) is earlier than previous ({prev_dt.isoformat()})",
                    })
                elif dt == prev_dt:
                    pass  # already flagged as duplicate
                else:
                    # 3. Gap detection within same session day
                    delta = dt - prev_dt
                    if dt.date() == prev_dt.date() and expected_timeframe != "1d":
                        # Check if within trading hours (09:15 to 15:30 IST)
                        prev_min = prev_dt.hour * 60 + prev_dt.minute
                        curr_min = dt.hour * 60 + dt.minute
                        if 555 <= prev_min <= 930 and 555 <= curr_min <= 930:
                            if delta > expected_delta * 1.5:
                                gap_count += 1
                                issues.append({
                                    "index": idx,
                                    "timestamp": ts_iso,
                                    "type": "TIME_GAP",
                                    "detail": f"Gap of {delta} between {prev_dt.isoformat()} and {ts_iso} (expected ~{expected_delta})",
                                })

            # 4. Geometry checks
            try:
                op = float(candle.get("open", 0.0))
                hi = float(candle.get("high", 0.0))
                lo = float(candle.get("low", 0.0))
                cl = float(candle.get("close", 0.0))
                vol = float(candle.get("volume", 0.0))

                geo_errors = []
                if op <= 0 or hi <= 0 or lo <= 0 or cl <= 0:
                    geo_errors.append("Non-positive price component")
                if hi < lo:
                    geo_errors.append(f"High ({hi}) < Low ({lo})")
                if hi < op:
                    geo_errors.append(f"High ({hi}) < Open ({op})")
                if hi < cl:
                    geo_errors.append(f"High ({hi}) < Close ({cl})")
                if lo > op:
                    geo_errors.append(f"Low ({lo}) > Open ({op})")
                if lo > cl:
                    geo_errors.append(f"Low ({lo}) > Close ({cl})")
                if vol < 0:
                    geo_errors.append(f"Negative volume ({vol})")

                if geo_errors:
                    geometry_violation_count += 1
                    issues.append({
                        "index": idx,
                        "timestamp": ts_iso,
                        "type": "GEOMETRY_VIOLATION",
                        "detail": "; ".join(geo_errors),
                    })
            except Exception as num_err:
                geometry_violation_count += 1
                issues.append({
                    "index": idx,
                    "timestamp": ts_iso,
                    "type": "NUMERIC_PARSE_ERROR",
                    "detail": str(num_err),
                })

            prev_dt = dt

        total_anomalies = duplicate_count + out_of_order_count + geometry_violation_count + gap_count
        penalty = min(100.0, (total_anomalies / max(total_candles, 1)) * 100.0 * 2.0)
        integrity_score = round(max(0.0, 100.0 - penalty), 2)
        is_valid = (geometry_violation_count == 0 and out_of_order_count == 0 and duplicate_count == 0)

        return {
            "is_valid": is_valid,
            "total_candles": total_candles,
            "anomalies_count": total_anomalies,
            "duplicate_count": duplicate_count,
            "out_of_order_count": out_of_order_count,
            "geometry_violation_count": geometry_violation_count,
            "gap_count": gap_count,
            "integrity_score": integrity_score,
            "issues": issues[:50],  # Return up to first 50 issues
        }

    @classmethod
    def audit_data_provenance(cls, records: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Audits the provenance classification of candle or feed records.
        Strictly categorizes REAL vs SIMULATED vs UNKNOWN and calculates percentage.
        """
        total = len(records)
        if total == 0:
            return {
                "total_records": 0,
                "real_count": 0,
                "simulated_count": 0,
                "unknown_count": 0,
                "real_pct": 0.0,
                "simulated_pct": 0.0,
                "provenance_summary": "EMPTY",
            }

        counts = {"REAL": 0, "SIMULATED": 0, "MIXED": 0, "UNKNOWN": 0}
        for r in records:
            prov = str(r.get("provenance", "UNKNOWN")).upper()
            if prov in counts:
                counts[prov] += 1
            else:
                counts["UNKNOWN"] += 1

        real_pct = round((counts["REAL"] / total) * 100.0, 2)
        sim_pct = round((counts["SIMULATED"] / total) * 100.0, 2)
        mixed_pct = round((counts["MIXED"] / total) * 100.0, 2)
        unknown_pct = round((counts["UNKNOWN"] / total) * 100.0, 2)

        if real_pct == 100.0:
            summary = "100% REAL MARKET DATA"
        elif sim_pct == 100.0:
            summary = "100% SIMULATED SYNTHETIC FEED"
        elif counts["UNKNOWN"] > 0:
            summary = f"UNVERIFIED PROVENANCE DETECTED ({unknown_pct}%)"
        else:
            summary = f"HYBRID: {real_pct}% Real / {sim_pct}% Simulated"

        return {
            "total_records": total,
            "real_count": counts["REAL"],
            "simulated_count": counts["SIMULATED"],
            "mixed_count": counts["MIXED"],
            "unknown_count": counts["UNKNOWN"],
            "real_pct": real_pct,
            "simulated_pct": sim_pct,
            "mixed_pct": mixed_pct,
            "unknown_pct": unknown_pct,
            "provenance_summary": summary,
        }
