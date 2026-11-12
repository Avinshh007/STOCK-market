"""
Unit tests for Historical Market Data Service.
Tests synthetic candle generation, resampling, storage, and queries.
"""

from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session

from backend.app.services.historical_data_service import HistoricalDataService
from backend.app.models.market_data import MarketCandle


def test_generate_synthetic_1m_candles():
    """Verify synthetic 1m candle generator creates valid OHLCV series."""
    start = datetime(2026, 11, 12, 9, 15, tzinfo=timezone.utc)
    candles = HistoricalDataService.generate_synthetic_1m_candles(
        instrument_key="NSE_INDEX|Nifty 50",
        start_time=start,
        count=60,
        base_price=24500.0,
    )
    assert len(candles) == 60
    first = candles[0]
    assert first["instrument_key"] == "NSE_INDEX|Nifty 50"
    assert first["timeframe"] == "1m"
    assert first["is_simulated"] is True
    assert first["high"] >= max(first["open"], first["close"])
    assert first["low"] <= min(first["open"], first["close"])


def test_resample_candles_to_higher_timeframes():
    """Verify 1m candles resample correctly to 5m and 15m."""
    start = datetime(2026, 11, 12, 9, 15, tzinfo=timezone.utc)
    raw_1m = HistoricalDataService.generate_synthetic_1m_candles(
        instrument_key="NSE_INDEX|Nifty 50",
        start_time=start,
        count=60,  # 60 1m candles -> should produce 12 5m candles
        base_price=24500.0,
    )

    resampled_5m = HistoricalDataService.resample_candles(raw_1m, "5m")
    assert len(resampled_5m) == 12
    first_5m = resampled_5m[0]
    assert first_5m["timeframe"] == "5m"
    assert first_5m["open"] == raw_1m[0]["open"]
    assert first_5m["close"] == raw_1m[4]["close"]
    assert first_5m["high"] == max(c["high"] for c in raw_1m[:5])
    assert first_5m["low"] == min(c["low"] for c in raw_1m[:5])

    resampled_15m = HistoricalDataService.resample_candles(raw_1m, "15m")
    assert len(resampled_15m) == 4


def test_store_and_duplicate_prevention(db_session: Session):
    """Verify storing candles and updating existing records without duplicates."""
    test_key = "NSE_EQ|TEST_STORE_DUP"
    start = datetime(2026, 11, 12, 9, 15, tzinfo=timezone.utc)
    candles = HistoricalDataService.generate_synthetic_1m_candles(
        instrument_key=test_key,
        start_time=start,
        count=10,
        base_price=2900.0,
    )

    inserted, updated = HistoricalDataService.store_candles(db_session, candles)
    assert inserted == 10
    assert updated == 0

    # Store again with modified close and valid high
    candles[0]["high"] = 3005.0
    candles[0]["close"] = 2999.0
    inserted2, updated2 = HistoricalDataService.store_candles(db_session, candles)
    assert inserted2 == 0
    assert updated2 == 10

    # Verify no duplicates in database
    count = (
        db_session.query(MarketCandle)
        .filter_by(instrument_key=test_key, timeframe="1m")
        .count()
    )
    assert count == 10


def test_get_candles_query_pagination(db_session: Session):
    """Verify paginated candle queries."""
    result = HistoricalDataService.get_candles(
        db=db_session,
        instrument_key="NSE_INDEX|Nifty 50",
        timeframe="1m",
        page=1,
        page_size=20,
    )
    assert result.instrument_key == "NSE_INDEX|Nifty 50"
    assert result.timeframe == "1m"
    assert result.is_simulated is True
    assert len(result.candles) <= 20
    assert "SIMULATED" in result.label
