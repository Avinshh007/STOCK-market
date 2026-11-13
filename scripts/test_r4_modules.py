"""
Automated Verification Suite for Milestone R4:
- Module 03: Instrument Master
- Module 04: Market Data Monitor & Streaming Feed
- Module 05: Technical Analysis & Market Structure
"""

import sys
from pathlib import Path

# Add project root to path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import json
import urllib.request
import urllib.parse
from datetime import datetime

BASE_URL = "http://127.0.0.1:8000/api/v1"

def api_get(path: str, params: dict = None) -> dict:
    url = f"{BASE_URL}{path}"
    if params:
        url += f"?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        assert resp.status == 200, f"Expected 200 from {url}, got {resp.status}"
        return json.loads(resp.read().decode())

def api_post(path: str, payload: dict = None) -> dict:
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload or {}).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        assert resp.status == 200, f"Expected 200 from {url}, got {resp.status}"
        return json.loads(resp.read().decode())

def test_instrument_master():
    print("=== TEST 1: Instrument Master Endpoints ===")
    
    # 1. Status
    status = api_get("/instruments/status")
    print(f"  [✓] /instruments/status: total={status.get('total_instruments')}, stocks={status.get('stocks_count')}, indices={status.get('indices_count')}")
    assert status.get("total_instruments", 0) > 0, "No cataloged instruments found"
    
    # 2. Pagination
    page = api_get("/instruments", {"page": 1, "page_size": 10})
    items = page.get("instruments", [])
    print(f"  [✓] /instruments (pagination): retrieved {len(items)} items on page 1 of {page.get('total_pages')}")
    assert len(items) > 0, "Expected at least 1 instrument in catalog"
    
    # 3. Search
    search = api_get("/instruments/search", {"q": "NIFTY", "limit": 5})
    search_items = search.get("instruments", [])
    print(f"  [✓] /instruments/search: found {len(search_items)} matches for 'NIFTY'")
    assert any("Nifty" in item.get("name", "") or "NIFTY" in item.get("tradingsymbol", "") for item in search_items), "Expected NIFTY in search results"
    
    # 4. Lookup by key
    first_key = items[0]["instrument_key"]
    detail = api_get(f"/instruments/{urllib.parse.quote(first_key, safe='')}")
    print(f"  [✓] /instruments/{{key}}: fetched detail for {detail.get('instrument_key')} ({detail.get('name')})")
    assert detail.get("instrument_key") == first_key
    print("  --> Instrument Master suite PASSED\n")

def test_market_data():
    print("=== TEST 2: Market Data & Live Feed Endpoints ===")
    
    # 1. Market feed status
    status = api_get("/market/status")
    print(f"  [✓] /market/status: is_simulating={status.get('is_simulating')}, connection={status.get('connection_status')}, provider={status.get('feed_provider')}")
    assert status.get("is_simulated") is True, "Feed must be explicitly marked as simulated"
    
    # 2. Historical candles
    candles = api_get("/market/candles", {
        "instrument_key": "NSE_INDEX|Nifty 50",
        "timeframe": "5m",
        "page": 1,
        "page_size": 10
    })
    candle_list = candles.get("candles", [])
    print(f"  [✓] /market/candles: total={candles.get('total_candles')}, page_candles={len(candle_list)}, label='{candles.get('label')}'")
    assert candles.get("is_simulated") is True, "Candles must be marked is_simulated=True"
    assert "SIMULATED" in candles.get("label", ""), "Candle response must carry SIMULATED label"
    assert len(candle_list) > 0, "Expected non-empty candle history"
    
    # Verify candle fields
    first_c = candle_list[0]
    for field in ["open", "high", "low", "close", "volume", "timestamp"]:
        assert field in first_c, f"Missing candle field: {field}"
        
    # 3. Latest quote snapshot
    quotes = api_get("/market/latest", {"instrument_key": "NSE_INDEX|Nifty 50"})
    print(f"  [✓] /market/latest: returned {len(quotes)} quote for Nifty 50, LTP={quotes[0].get('last_price') if quotes else 'None'}")
    assert len(quotes) > 0, "Expected latest quote"
    assert quotes[0].get("is_simulated") is True
    
    # 4. Data Quality Telemetry
    dq = api_get("/market/data-quality", {"instrument_key": "NSE_INDEX|Nifty 50"})
    print(f"  [✓] /market/data-quality: freshness={dq.get('freshness_status')}, anomalies={dq.get('total_anomalies')}, is_stale={dq.get('is_feed_stale')}")
    assert "freshness_status" in dq
    
    # 5. Simulation lifecycle controls
    stop_resp = api_post("/market/simulation/stop")
    assert stop_resp.get("success") is True
    print(f"  [✓] /market/simulation/stop: successfully paused feed (is_simulating={stop_resp.get('is_simulating')})")
    
    start_resp = api_post("/market/simulation/start")
    assert start_resp.get("success") is True
    print(f"  [✓] /market/simulation/start: successfully resumed feed (is_simulating={start_resp.get('is_simulating')})")
    print("  --> Market Data suite PASSED\n")

def test_technical_analysis():
    print("=== TEST 3: Technical Analysis & Market Structure Endpoints ===")
    
    # 1. Technical Indicators calculation
    ind = api_get("/analytics/indicators", {
        "instrument_key": "NSE_INDEX|Nifty 50",
        "timeframe": "5m",
        "limit": 50
    })
    print(f"  [✓] /analytics/indicators: calculated {ind.get('candles_count')} points for Nifty 50 (is_simulated={ind.get('is_simulated')})")
    assert ind.get("is_simulated") is True
    latest = ind.get("latest_indicators", {})
    for ind_name in ["ema_9", "ema_20", "ema_50", "rsi_14", "macd", "supertrend", "atr_14"]:
        assert ind_name in latest, f"Missing indicator in latest snapshot: {ind_name}"
    print(f"      Snapshot values: EMA20={latest.get('ema_20')}, RSI14={latest.get('rsi_14')}, Supertrend={latest.get('supertrend')}")
    
    # 2. Daily Pivot Points
    pivots = api_get("/analytics/pivots", {"instrument_key": "NSE_INDEX|Nifty 50"})
    print(f"  [✓] /analytics/pivots: Floor Pivot={pivots.get('pivot')}, R1={pivots.get('r1')}, S1={pivots.get('s1')}, Fib R1={pivots.get('fib_r1')}")
    assert pivots.get("pivot") is not None
    assert pivots.get("r1") is not None
    assert pivots.get("s1") is not None
    
    # 3. Support & Resistance Zones
    sr = api_get("/analytics/support-resistance", {
        "instrument_key": "NSE_INDEX|Nifty 50",
        "timeframe": "5m",
        "window": 2
    })
    supports = sr.get("supports", [])
    resistances = sr.get("resistances", [])
    swings = sr.get("recent_swings", [])
    print(f"  [✓] /analytics/support-resistance: {len(supports)} supports, {len(resistances)} resistances, {len(swings)} confirmed swings")
    assert len(supports) > 0 or len(resistances) > 0, "Expected clustered S/R levels"
    
    # 4. Candlestick Patterns
    patterns = api_get("/analytics/candle-patterns", {
        "instrument_key": "NSE_INDEX|Nifty 50",
        "timeframe": "5m",
        "limit": 100
    })
    pattern_items = patterns.get("patterns", [])
    print(f"  [✓] /analytics/candle-patterns: detected {len(pattern_items)} patterns (total={patterns.get('total_patterns')})")
    if pattern_items:
        first_p = pattern_items[0]
        print(f"      Latest pattern: {first_p.get('pattern_name')} ({first_p.get('direction')}) at price {first_p.get('price')}")
    
    # 5. Market Structure & Regime
    ms = api_get("/analytics/market-structure", {
        "instrument_key": "NSE_INDEX|Nifty 50",
        "timeframe": "5m"
    })
    trend = ms.get("trend", {})
    prev_day = ms.get("previous_day", {})
    orb = ms.get("opening_range", {})
    print(f"  [✓] /analytics/market-structure: Regime={trend.get('trend')}, Conviction={trend.get('conviction')}, PDH={prev_day.get('pdh')}, PDL={prev_day.get('pdl')}")
    assert trend.get("trend") in ["BULLISH", "BEARISH", "SIDEWAYS"]
    assert "reasons" in trend
    print("  --> Technical Analysis suite PASSED\n")

def test_data_provenance_and_safety():
    print("=== TEST 4: Data Provenance, Simulation Markers & Broker Safety ===")
    
    # Check that Upstox credentials are absent / inactive
    from backend.app.core.config import settings
    assert not settings.UPSTOX_API_KEY or settings.UPSTOX_API_KEY == "", "Upstox API key must remain empty/unconfigured"
    print(f"  [✓] Backend config: UPSTOX_API_KEY is unset (No live broker credentials)")
    
    # Check Upstox auth status remains offline
    upstox_status = api_get("/upstox/status")
    print(f"  [✓] /upstox/status: is_authenticated={upstox_status.get('is_authenticated')}, status={upstox_status.get('status')}")
    assert upstox_status.get("is_authenticated") is False, "Upstox must NOT be authenticated"
    
    print("  --> Data Provenance & Safety suite PASSED\n")

if __name__ == "__main__":
    print(f"Starting Milestone R4 Automated Test Suite at {datetime.now().isoformat()}...\n")
    test_instrument_master()
    test_market_data()
    test_technical_analysis()
    test_data_provenance_and_safety()
    print("ALL MILESTONE R4 TESTS COMPLETED SUCCESSFULLY (4/4 TEST SUITES PASSED)!")
