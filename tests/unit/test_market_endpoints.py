"""
Unit and integration tests for Market Data REST and WebSocket API endpoints.
"""

from fastapi.testclient import TestClient


def test_get_market_feed_status(client: TestClient):
    """Verify GET /api/v1/market/status."""
    response = client.get("/api/v1/market/status")
    assert response.status_code == 200
    data = response.json()
    assert "is_simulating" in data
    assert "connection_status" in data
    assert "active_instruments" in data
    assert data["is_simulated"] is True


def test_get_market_candles(client: TestClient):
    """Verify GET /api/v1/market/candles."""
    response = client.get("/api/v1/market/candles?instrument_key=NSE_INDEX|Nifty+50&timeframe=1m&page=1&page_size=10")
    assert response.status_code == 200
    data = response.json()
    assert data["instrument_key"] == "NSE_INDEX|Nifty 50"
    assert data["timeframe"] == "1m"
    assert data["is_simulated"] is True
    assert "SIMULATED" in data["label"]
    assert len(data["candles"]) <= 10


def test_get_market_latest(client: TestClient):
    """Verify GET /api/v1/market/latest."""
    response = client.get("/api/v1/market/latest")
    assert response.status_code == 200
    quotes = response.json()
    assert len(quotes) >= 4
    for q in quotes:
        assert q["is_simulated"] is True
        assert q["source"] == "SIMULATED_FEED"


def test_get_market_instruments(client: TestClient):
    """Verify GET /api/v1/market/instruments."""
    response = client.get("/api/v1/market/instruments")
    assert response.status_code == 200
    insts = response.json()
    assert len(insts) >= 4
    assert any("Nifty" in i for i in insts)


def test_get_market_data_quality(client: TestClient):
    """Verify GET /api/v1/market/data-quality."""
    response = client.get("/api/v1/market/data-quality")
    assert response.status_code == 200
    data = response.json()
    assert "total_anomalies" in data
    assert "freshness_status" in data


def test_simulation_start_and_stop_endpoints(client: TestClient):
    """Verify POST /api/v1/market/simulation/start and /stop."""
    # Start
    start_res = client.post("/api/v1/market/simulation/start")
    assert start_res.status_code == 200
    assert start_res.json()["is_simulating"] is True
    assert start_res.json()["connection_status"] == "connected"

    # Stop
    stop_res = client.post("/api/v1/market/simulation/stop")
    assert stop_res.status_code == 200
    assert stop_res.json()["is_simulating"] is False
    assert stop_res.json()["connection_status"] == "disconnected"


def test_market_websocket_connection(client: TestClient):
    """Verify WebSocket handshake and initial snapshot reception."""
    with client.websocket_connect("/api/v1/market/ws") as websocket:
        # Client should receive initial SNAPSHOT message
        data = websocket.receive_json()
        assert data["type"] == "SNAPSHOT"
        assert data["is_simulated"] is True
        assert "SIMULATED" in data["label"]
        assert len(data["quotes"]) >= 4
