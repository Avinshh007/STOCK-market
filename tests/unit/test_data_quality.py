"""
Unit tests for the Data Quality Engine.
Tests OHLC boundaries, gap detection, stale feeds, and anomaly logging.
"""

from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session

from backend.app.services.data_quality_service import DataQualityService
from backend.app.models.market_data import DataQualityLog


def test_validate_ohlc_valid(db_session: Session):
    """Verify that valid OHLC record passes validation."""
    valid_candle = {
        "instrument_key": "NSE_INDEX|Nifty 50",
        "timeframe": "1m",
        "timestamp": datetime.now(timezone.utc),
        "open": 24500.0,
        "high": 24520.0,
        "low": 24490.0,
        "close": 24510.0,
        "volume": 12000.0,
    }
    is_valid, err = DataQualityService.validate_ohlc(valid_candle, db_session)
    assert is_valid is True
    assert err is None


def test_validate_ohlc_invalid_high_lower_than_low(db_session: Session):
    """Verify rejection when High is lower than Low."""
    invalid_candle = {
        "instrument_key": "NSE_INDEX|Nifty 50",
        "timeframe": "1m",
        "timestamp": datetime.now(timezone.utc),
        "open": 24500.0,
        "high": 24400.0,  # Invalid: lower than Low
        "low": 24490.0,
        "close": 24450.0,
        "volume": 1000.0,
    }
    is_valid, err = DataQualityService.validate_ohlc(invalid_candle, db_session)
    assert is_valid is False
    assert "High (24400.0) is lower than Low" in err

    # Verify anomaly log was created
    log = db_session.query(DataQualityLog).filter_by(anomaly_type="INVALID_OHLC").first()
    assert log is not None
    assert log.action_taken == "REJECTED"


def test_validate_ohlc_negative_price(db_session: Session):
    """Verify rejection when any price is zero or negative."""
    invalid_candle = {
        "instrument_key": "NSE_INDEX|Nifty 50",
        "timeframe": "1m",
        "timestamp": datetime.now(timezone.utc),
        "open": -10.0,
        "high": 24520.0,
        "low": 24490.0,
        "close": 24510.0,
        "volume": 1000.0,
    }
    is_valid, err = DataQualityService.validate_ohlc(invalid_candle, db_session)
    assert is_valid is False
    assert "Negative or zero price detected" in err


def test_detect_missing_candle_gaps(db_session: Session):
    """Verify detection of missing candle gaps in an ascending time series."""
    base_ts = datetime(2026, 11, 12, 9, 15, tzinfo=timezone.utc)
    # Timestamps with a 5-minute jump in a 1m series
    timestamps = [
        base_ts,
        base_ts + timedelta(minutes=1),
        base_ts + timedelta(minutes=2),
        base_ts + timedelta(minutes=7),  # 5 min gap
        base_ts + timedelta(minutes=8),
    ]

    gaps = DataQualityService.detect_missing_gaps(
        sorted_timestamps=timestamps,
        timeframe="1m",
        instrument_key="NSE_INDEX|Nifty 50",
        db=db_session,
    )
    assert len(gaps) == 1
    assert gaps[0]["missing_candles"] == 4

    # Verify gap was logged in database
    log = db_session.query(DataQualityLog).filter_by(anomaly_type="MISSING_CANDLE_GAP").first()
    assert log is not None
    assert log.severity == "WARNING"


def test_stale_feed_detection():
    """Verify that stagnant tick timestamps trigger stale feed flags."""
    now = datetime.now(timezone.utc)
    fresh_tick = now - timedelta(seconds=2)
    is_stale, delta = DataQualityService.check_stale(fresh_tick, threshold_seconds=10)
    assert is_stale is False
    assert delta <= 3.0

    stale_tick = now - timedelta(seconds=25)
    is_stale, delta = DataQualityService.check_stale(stale_tick, threshold_seconds=10)
    assert is_stale is True
    assert delta >= 24.0


def test_quality_summary_query(db_session: Session):
    """Verify that quality summary aggregates anomaly types properly."""
    summary = DataQualityService.get_summary(db_session)
    assert "total_anomalies" in summary.model_dump()
    assert "anomalies_by_type" in summary.model_dump()
    assert "recent_logs" in summary.model_dump()
