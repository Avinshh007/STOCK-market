"""
Automated Verification Suite for Milestone R5:
- Module 06: Options Analytics, Option Chain & Derivatives Intelligence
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

def test_option_chain():
    print("=== TEST 1: Option Chain Matrix & Greeks ===")
    
    # 1. Option Chain for Nifty 50
    chain = api_get("/options/chain", {"underlying_key": "NSE_INDEX|Nifty 50"})
    print(f"  [✓] /options/chain: underlying={chain.get('underlying_symbol')} (Spot: {chain.get('underlying_price')}), ATM Strike={chain.get('atm_strike')}")
    assert chain.get("is_simulated") is True, "Option chain must be marked is_simulated=True"
    assert "SIMULATED" in chain.get("label", ""), "Label must indicate simulation"
    assert chain.get("underlying_symbol") == "NIFTY"
    assert chain.get("lot_size") == 25
    assert chain.get("settlement_type") == "CASH_SETTLED"
    
    # Verify strikes ladder
    rows = chain.get("chain", [])
    print(f"      Retrieved {len(rows)} strikes in option chain matrix")
    assert len(rows) >= 20, "Expected at least 20 strikes in chain"
    
    # Find ATM row
    atm_row = next((r for r in rows if r.get("is_atm")), None)
    assert atm_row is not None, "ATM row must be identified in chain"
    print(f"      ATM Row confirmed at strike {atm_row.get('strike')}")
    
    # Verify Call & Put item fields & Greeks
    call = atm_row.get("call", {})
    put = atm_row.get("put", {})
    assert call.get("option_type") == "CE"
    assert put.get("option_type") == "PE"
    assert "ltp" in call and "open_interest" in call and "delta" in call and "iv" in call
    assert "ltp" in put and "open_interest" in put and "delta" in put and "iv" in put
    
    # Check Greek sign conventions (Call delta > 0, Put delta < 0)
    print(f"      ATM Greeks: Call Delta={call.get('delta')}, Put Delta={put.get('delta')}, ATM IV={call.get('iv')}%")
    assert call.get("delta") > 0, "Call delta must be positive"
    assert put.get("delta") < 0, "Put delta must be negative"
    
    # 2. Bank Nifty Chain
    bn_chain = api_get("/options/chain", {"underlying_key": "NSE_INDEX|Nifty Bank"})
    print(f"  [✓] /options/chain (Bank Nifty): Spot={bn_chain.get('underlying_price')}, Lot={bn_chain.get('lot_size')}, Strikes={len(bn_chain.get('chain', []))}")
    assert bn_chain.get("lot_size") == 15
    print("  --> Option Chain suite PASSED\n")

def test_pcr_and_max_pain():
    print("=== TEST 2: PCR & Max Pain Analytics ===")
    
    # 1. Put-Call Ratio
    pcr = api_get("/options/pcr", {"underlying_key": "NSE_INDEX|Nifty 50"})
    print(f"  [✓] /options/pcr: PCR OI={pcr.get('pcr_oi')}, PCR Vol={pcr.get('pcr_volume')}, Signal='{pcr.get('nature_of_signal')}'")
    assert pcr.get("is_simulated") is True
    assert pcr.get("pcr_oi") is not None
    assert "interpretation" in pcr
    print(f"      Interpretation: {pcr.get('interpretation')}")
    
    # 2. Max Pain Analysis
    mp = api_get("/options/max-pain", {"underlying_key": "NSE_INDEX|Nifty 50"})
    print(f"  [✓] /options/max-pain: Strike={mp.get('max_pain_strike')}, Min Total Payout=₹{mp.get('min_total_payout', 0)/1e7:.1f} Cr")
    assert mp.get("is_simulated") is True
    assert mp.get("max_pain_strike") is not None
    payout_table = mp.get("payout_table", [])
    print(f"      Payout table projection rows: {len(payout_table)}")
    assert len(payout_table) > 0, "Expected non-empty payout projection table"
    print("  --> PCR & Max Pain suite PASSED\n")

def test_oi_and_iv_analytics():
    print("=== TEST 3: Open Interest Walls & IV Skew ===")
    
    # 1. Open Interest Walls & Buildup
    oi = api_get("/options/oi-analysis", {"underlying_key": "NSE_INDEX|Nifty 50"})
    print(f"  [✓] /options/oi-analysis: Call Wall={oi.get('call_wall_strike')} (OI: {oi.get('call_wall_oi')}), Put Wall={oi.get('put_wall_strike')} (OI: {oi.get('put_wall_oi')})")
    assert oi.get("is_simulated") is True
    assert oi.get("call_wall_strike") is not None
    assert oi.get("put_wall_strike") is not None
    assert "buildup_summary" in oi
    print(f"      Buildup breakdown: {oi.get('buildup_summary')}")
    
    # 2. Implied Volatility & Skew
    iv = api_get("/options/iv-analysis", {"underlying_key": "NSE_INDEX|Nifty 50"})
    print(f"  [✓] /options/iv-analysis: ATM IV={iv.get('atm_iv')}%, Skew={iv.get('iv_skew')}, IV Percentile={iv.get('iv_percentile')}%")
    assert iv.get("is_simulated") is True
    assert iv.get("atm_iv") is not None
    skew_curve = iv.get("skew_curve", [])
    assert len(skew_curve) > 0, "Expected non-empty IV smile curve"
    print("  --> OI & IV Analytics suite PASSED\n")

def test_expiry_analysis_and_simulation():
    print("=== TEST 4: Expiry Cycles & Simulation Controls ===")
    
    # 1. Multi-Expiry Comparison
    exp = api_get("/options/expiry-analysis", {"underlying_key": "NSE_INDEX|Nifty 50"})
    expiries = exp.get("expiries", [])
    print(f"  [✓] /options/expiry-analysis: Convention='{exp.get('calendar_convention')}', Expiries count={len(expiries)}")
    assert len(expiries) >= 2, "Expected at least 2 upcoming weekly expiries"
    for e in expiries:
        print(f"      Cycle: {e.get('expiry')} ({e.get('days_to_expiry'):.1f} DTE), MaxPain={e.get('max_pain')}, PCR={e.get('pcr_oi')}")
        
    # 2. Options Simulation Lifecycle
    start_sim = api_post("/options/simulation/start")
    print(f"  [✓] /options/simulation/start: is_simulating={start_sim.get('is_simulating')}, tracked={len(start_sim.get('underlyings_tracked', []))} underlyings")
    assert start_sim.get("is_simulating") is True
    
    stop_sim = api_post("/options/simulation/stop")
    print(f"  [✓] /options/simulation/stop: is_simulating={stop_sim.get('is_simulating')}")
    assert stop_sim.get("is_simulating") is False
    print("  --> Expiry & Simulation suite PASSED\n")

def test_regression_safety():
    print("=== TEST 5: System Health, Upstox Disconnection & Data Safety ===")
    
    # Health check
    health = api_get("/health")
    print(f"  [✓] /health: status={health.get('status')}")
    assert health.get("status") == "healthy"
    
    # Upstox offline check
    upstox = api_get("/upstox/status")
    print(f"  [✓] /upstox/status: is_authenticated={upstox.get('is_authenticated')}")
    assert upstox.get("is_authenticated") is False, "Upstox must remain disconnected"
    
    # Market Data regression
    mkt = api_get("/market/status")
    print(f"  [✓] /market/status: is_simulating={mkt.get('is_simulating')}, connection={mkt.get('connection_status')}")
    
    print("  --> Regression & Safety suite PASSED\n")

if __name__ == "__main__":
    print(f"Starting Milestone R5 Options Analytics Test Suite at {datetime.now().isoformat()}...\n")
    test_option_chain()
    test_pcr_and_max_pain()
    test_oi_and_iv_analytics()
    test_expiry_analysis_and_simulation()
    test_regression_safety()
    print("ALL MILESTONE R5 TESTS COMPLETED SUCCESSFULLY (5/5 TEST SUITES PASSED)!")
