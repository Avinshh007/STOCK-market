"""
Unit and integration tests for Instrument Master services and endpoints.
"""

from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.services.instrument_service import InstrumentService
from backend.app.models.instrument import Instrument


def test_classify_asset_type():
    """Verify raw Upstox instrument_type categorization."""
    assert InstrumentService.classify_asset_type("EQ") == "STOCK"
    assert InstrumentService.classify_asset_type("BE") == "STOCK"
    assert InstrumentService.classify_asset_type("INDEX") == "INDEX"
    assert InstrumentService.classify_asset_type("FUTIDX") == "FUTURE"
    assert InstrumentService.classify_asset_type("FUTSTK") == "FUTURE"
    assert InstrumentService.classify_asset_type("OPTIDX") == "OPTION"
    assert InstrumentService.classify_asset_type("OPTSTK") == "OPTION"


def test_parse_record():
    """Verify parsing and validation of a raw Upstox instrument JSON object."""
    raw = {
        "instrument_key": "NSE_FO|60000",
        "exchange_token": "60000",
        "tradingsymbol": "NIFTY24DEC25000CE",
        "name": "NIFTY 25000 CALL",
        "exchange": "NSE",
        "segment": "NSE_FO",
        "instrument_type": "OPTIDX",
        "expiry": 1798732800000,
        "strike": 25000.0,
        "tick_size": 0.05,
        "lot_size": 25,
        "underlying_symbol": "NIFTY",
    }
    parsed = InstrumentService.parse_record(raw)
    assert parsed is not None
    assert parsed["instrument_key"] == "NSE_FO|60000"
    assert parsed["tradingsymbol"] == "NIFTY24DEC25000CE"
    assert parsed["asset_type"] == "OPTION"
    assert parsed["strike"] == 25000.0
    assert parsed["lot_size"] == 25
    assert parsed["expiry"] is not None


def test_duplicate_prevention_on_upsert(db_session: Session):
    """Verify that multiple upserts of the same instrument key do not create duplicate rows."""
    initial_count = db_session.query(Instrument).count()

    test_records = [
        {
            "instrument_key": "NSE_EQ|TESTDUP1",
            "tradingsymbol": "TESTDUP",
            "name": "Test Company",
            "exchange": "NSE",
            "segment": "NSE_EQ",
            "instrument_type": "EQ",
            "asset_type": "STOCK",
            "expiry": None,
            "strike": None,
            "tick_size": 0.05,
            "lot_size": 1,
            "underlying_symbol": "TESTDUP",
        }
    ]

    # Insert once
    InstrumentService.batch_upsert_instruments(db_session, test_records)
    count_after_first = db_session.query(Instrument).count()
    assert count_after_first == initial_count + 1

    # Insert same record again with updated name
    test_records[0]["name"] = "Test Company Updated"
    InstrumentService.batch_upsert_instruments(db_session, test_records)
    count_after_second = db_session.query(Instrument).count()

    # Verify no duplicates
    assert count_after_second == count_after_first
    updated = db_session.query(Instrument).filter_by(instrument_key="NSE_EQ|TESTDUP1").first()
    assert updated.name == "Test Company Updated"


def test_get_paginated_instruments(client: TestClient):
    """Verify GET /api/v1/instruments pagination."""
    response = client.get("/api/v1/instruments?page=1&page_size=5")
    assert response.status_code == 200
    data = response.json()
    assert "total" in data
    assert "instruments" in data
    assert len(data["instruments"]) <= 5
    assert data["page"] == 1
    assert data["page_size"] == 5


def test_search_instruments_by_symbol(client: TestClient):
    """Verify GET /api/v1/instruments/search finds target symbols."""
    response = client.get("/api/v1/instruments/search?q=RELIANCE")
    assert response.status_code == 200
    data = response.json()
    assert data["count"] >= 1
    symbols = [inst["tradingsymbol"] for inst in data["instruments"]]
    assert any("RELIANCE" in s for s in symbols)


def test_search_instruments_with_asset_type_filter(client: TestClient):
    """Verify asset_type filtering in search."""
    response = client.get("/api/v1/instruments/search?q=NIFTY&asset_type=OPTION")
    assert response.status_code == 200
    data = response.json()
    for inst in data["instruments"]:
        assert inst["asset_type"] == "OPTION"


def test_get_instrument_by_key_success(client: TestClient):
    """Verify GET /api/v1/instruments/{instrument_key} for an existing instrument."""
    response = client.get("/api/v1/instruments/NSE_EQ|INE002A01018")
    assert response.status_code == 200
    data = response.json()
    assert data["tradingsymbol"] == "RELIANCE"
    assert data["exchange"] == "NSE"
    assert data["asset_type"] == "STOCK"


def test_get_instrument_by_key_not_found(client: TestClient):
    """Verify 404 response for nonexistent instrument key."""
    response = client.get("/api/v1/instruments/NONEXISTENT_KEY|123456")
    assert response.status_code == 404
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "RESOURCE_NOT_FOUND"


def test_instrument_sync_status(client: TestClient):
    """Verify GET /api/v1/instruments/status returns category counts."""
    response = client.get("/api/v1/instruments/status")
    assert response.status_code == 200
    data = response.json()
    assert "total_instruments" in data
    assert data["total_instruments"] >= 5
    assert "stocks_count" in data
    assert "indices_count" in data


@patch("httpx.Client.get")
def test_refresh_instruments_with_mock_data(mock_get, client: TestClient, db_session: Session):
    """Verify POST /api/v1/instruments/refresh downloads, decompresses, and indexes records."""
    mock_response = MagicMock()
    mock_response.status_code = 200
    # Return mock JSON string of records
    import gzip, json
    mock_records = [
        {
            "instrument_key": "NSE_EQ|MOCK001",
            "exchange_token": "99001",
            "tradingsymbol": "MOCKSTOCK",
            "name": "Mock Technologies Ltd",
            "exchange": "NSE",
            "segment": "NSE_EQ",
            "instrument_type": "EQ",
            "lot_size": 1,
            "tick_size": 0.05,
        }
    ]
    mock_response.content = gzip.compress(json.dumps(mock_records).encode("utf-8"))
    mock_get.return_value = mock_response

    response = client.post("/api/v1/instruments/refresh")
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["status"] == "completed"

    # Verify new record is queryable
    mock_item = db_session.query(Instrument).filter_by(instrument_key="NSE_EQ|MOCK001").first()
    assert mock_item is not None
    assert mock_item.tradingsymbol == "MOCKSTOCK"
