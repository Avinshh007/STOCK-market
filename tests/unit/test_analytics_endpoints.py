"""
Unit and integration tests for Technical Analysis and Market Structure REST APIs.
"""

from fastapi.testclient import TestClient


def test_get_indicators_endpoint(client: TestClient):
    """Verify GET /api/v1/analytics/indicators."""
    response = client.get("/api/v1/analytics/indicators?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m&limit=50")
    assert response.status_code == 200
    data = response.json()
    assert data["instrument_key"] == "NSE_INDEX|Nifty 50"
    assert data["timeframe"] == "5m"
    assert data["is_simulated"] is True
    assert "SIMULATED" in data["label"]
    assert data["candles_count"] > 0
    assert "latest_indicators" in data
    assert "series" in data
    assert len(data["series"]) > 0

    latest = data["latest_indicators"]
    assert "close" in latest
    assert "ema_9" in latest
    assert "rsi_14" in latest
    assert "supertrend" in latest


def test_get_indicators_invalid_instrument(client: TestClient):
    """Verify 404 on nonexistent instrument key."""
    response = client.get("/api/v1/analytics/indicators?instrument_key=NON_EXISTENT_KEY&timeframe=5m")
    assert response.status_code == 404


def test_get_pivots_endpoint(client: TestClient):
    """Verify GET /api/v1/analytics/pivots."""
    response = client.get("/api/v1/analytics/pivots?instrument_key=NSE_INDEX|Nifty+50")
    assert response.status_code == 200
    data = response.json()
    assert data["instrument_key"] == "NSE_INDEX|Nifty 50"
    assert data["is_simulated"] is True
    assert "pivot" in data
    assert "r1" in data
    assert "s1" in data
    assert "fib_r1" in data
    assert "fib_s1" in data
    assert data["r1"] >= data["pivot"]
    assert data["pivot"] >= data["s1"]


def test_get_support_resistance_endpoint(client: TestClient):
    """Verify GET /api/v1/analytics/support-resistance."""
    response = client.get("/api/v1/analytics/support-resistance?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m&window=2")
    assert response.status_code == 200
    data = response.json()
    assert data["instrument_key"] == "NSE_INDEX|Nifty 50"
    assert data["is_simulated"] is True
    assert "supports" in data
    assert "resistances" in data
    assert "recent_swings" in data

    for s in data["supports"]:
        assert s["level_type"] == "SUPPORT"
        assert s["touch_count"] >= 1
    for r in data["resistances"]:
        assert r["level_type"] == "RESISTANCE"
        assert r["touch_count"] >= 1


def test_get_candle_patterns_endpoint(client: TestClient):
    """Verify GET /api/v1/analytics/candle-patterns."""
    response = client.get("/api/v1/analytics/candle-patterns?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m&limit=100")
    assert response.status_code == 200
    data = response.json()
    assert data["instrument_key"] == "NSE_INDEX|Nifty 50"
    assert data["is_simulated"] is True
    assert "total_patterns" in data
    assert "patterns" in data


def test_get_trend_endpoint(client: TestClient):
    """Verify GET /api/v1/analytics/trend."""
    response = client.get("/api/v1/analytics/trend?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m")
    assert response.status_code == 200
    data = response.json()
    assert data["instrument_key"] == "NSE_INDEX|Nifty 50"
    assert data["is_simulated"] is True
    assert data["trend"] in ["BULLISH", "BEARISH", "SIDEWAYS"]
    assert 0.0 <= data["conviction"] <= 1.0
    assert "reasons" in data
    assert "score" in data


def test_get_market_structure_overview(client: TestClient):
    """Verify GET /api/v1/analytics/market-structure."""
    response = client.get("/api/v1/analytics/market-structure?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m")
    assert response.status_code == 200
    data = response.json()
    assert data["instrument_key"] == "NSE_INDEX|Nifty 50"
    assert data["is_simulated"] is True
    assert "SIMULATED" in data["label"]
    assert "previous_day" in data
    assert "opening_range" in data
    assert "gap" in data
    assert "trend" in data
    assert "pivots" in data
    assert "key_supports" in data
    assert "key_resistances" in data
    assert "recent_patterns" in data


def test_analytics_updates_system_modules(client: TestClient):
    """Verify querying analytics automatically marks Module 5, 7, 8 as operational."""
    # First query market structure to trigger module update
    client.get("/api/v1/analytics/market-structure?instrument_key=NSE_INDEX|Nifty+50")

    # Query system overview
    res = client.get("/api/v1/system/overview")
    assert res.status_code == 200
    data = res.json()
    modules = {m["module_number"]: m for m in data["modules"]}

    assert modules[5]["status"] == "operational"  # Technical analysis
    assert modules[7]["status"] == "operational"  # Market structure
    assert modules[8]["status"] == "operational"  # Market regime
