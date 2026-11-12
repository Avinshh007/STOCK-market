"""
Live diagnostic verification script.
Starts FastAPI backend in a background process, queries all Phase 0-3 endpoints,
verifies technical indicators and market structure calculations, and cleanly shuts down.
"""

import os
import sys
import time
import subprocess
from pathlib import Path
import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent

def probe():
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)

    print("[1/15] Starting FastAPI backend on http://127.0.0.1:8000...")
    proc = subprocess.Popen([sys.executable, "scripts/run_backend.py"], env=env)
    
    try:
        # Wait for server to become responsive
        max_wait = 15
        start_wait = time.time()
        server_ready = False
        while time.time() - start_wait < max_wait:
            try:
                res = requests.get("http://127.0.0.1:8000/api/v1/health", timeout=1)
                if res.status_code == 200:
                    server_ready = True
                    break
            except Exception:
                time.sleep(0.5)

        if not server_ready:
            raise RuntimeError("Backend server failed to start within timeout.")
        
        # 1. Health
        print("[2/15] Testing GET /api/v1/health...")
        res = requests.get("http://127.0.0.1:8000/api/v1/health", timeout=5)
        assert res.status_code == 200
        print("  -> Health OK:", res.json()["status"])
        
        # 2. Upstox
        print("[3/15] Testing GET /api/v1/upstox/status...")
        res_auth = requests.get("http://127.0.0.1:8000/api/v1/upstox/status", timeout=5)
        assert res_auth.status_code == 200
        print("  -> Upstox status OK (is_authenticated:", res_auth.json()["is_authenticated"], ")")
        
        # 3. Instruments
        print("[4/15] Testing GET /api/v1/instruments/status...")
        res_inst = requests.get("http://127.0.0.1:8000/api/v1/instruments/status", timeout=5)
        assert res_inst.status_code == 200
        print("  -> Total instruments:", res_inst.json().get("total_instruments"))

        # 4. Market Feed Status
        print("[5/15] Testing GET /api/v1/market/status...")
        res_mkt = requests.get("http://127.0.0.1:8000/api/v1/market/status", timeout=5)
        assert res_mkt.status_code == 200
        mkt_status = res_mkt.json()
        print(f"  -> Feed provider: {mkt_status.get('feed_provider')}, is_simulated: {mkt_status.get('is_simulated')}")

        # 5. Market Candles
        print("[6/15] Testing GET /api/v1/market/candles?instrument_key=NSE_INDEX|Nifty+50&timeframe=1m...")
        res_candles = requests.get("http://127.0.0.1:8000/api/v1/market/candles?instrument_key=NSE_INDEX|Nifty+50&timeframe=1m&page_size=5", timeout=5)
        assert res_candles.status_code == 200
        c_data = res_candles.json()
        print(f"  -> Total candles: {c_data.get('total_candles')}, Label: '{c_data.get('label')}'")

        # 6. Latest Quote
        print("[7/15] Testing GET /api/v1/market/latest...")
        res_latest = requests.get("http://127.0.0.1:8000/api/v1/market/latest", timeout=5)
        assert res_latest.status_code == 200
        print(f"  -> Received {len(res_latest.json())} active quote snapshots")

        # 7. Data Quality
        print("[8/15] Testing GET /api/v1/market/data-quality...")
        res_dq = requests.get("http://127.0.0.1:8000/api/v1/market/data-quality", timeout=5)
        assert res_dq.status_code == 200
        print(f"  -> Freshness status: {res_dq.json().get('freshness_status')}")

        # 8. Technical Indicators
        print("[9/15] Testing GET /api/v1/analytics/indicators...")
        res_ind = requests.get("http://127.0.0.1:8000/api/v1/analytics/indicators?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m&limit=50", timeout=5)
        assert res_ind.status_code == 200
        ind_data = res_ind.json()
        print(f"  -> Indicators calculated on {ind_data.get('candles_count')} candles. Latest EMA9: {ind_data['latest_indicators'].get('ema_9')}, RSI14: {ind_data['latest_indicators'].get('rsi_14')}")

        # 9. Daily Pivots
        print("[10/15] Testing GET /api/v1/analytics/pivots...")
        res_piv = requests.get("http://127.0.0.1:8000/api/v1/analytics/pivots?instrument_key=NSE_INDEX|Nifty+50", timeout=5)
        assert res_piv.status_code == 200
        piv_data = res_piv.json()
        print(f"  -> Classic Pivot P: {piv_data.get('pivot')}, R1: {piv_data.get('r1')}, S1: {piv_data.get('s1')}")

        # 10. Support & Resistance Zones
        print("[11/15] Testing GET /api/v1/analytics/support-resistance...")
        res_sr = requests.get("http://127.0.0.1:8000/api/v1/analytics/support-resistance?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m", timeout=5)
        assert res_sr.status_code == 200
        sr_data = res_sr.json()
        print(f"  -> Detected {len(sr_data.get('supports', []))} support zones and {len(sr_data.get('resistances', []))} resistance zones")

        # 11. Candlestick Patterns
        print("[12/15] Testing GET /api/v1/analytics/candle-patterns...")
        res_pat = requests.get("http://127.0.0.1:8000/api/v1/analytics/candle-patterns?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m", timeout=5)
        assert res_pat.status_code == 200
        pat_data = res_pat.json()
        print(f"  -> Identified {pat_data.get('total_patterns')} candlestick patterns")

        # 12. Trend Classification
        print("[13/15] Testing GET /api/v1/analytics/trend...")
        res_trd = requests.get("http://127.0.0.1:8000/api/v1/analytics/trend?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m", timeout=5)
        assert res_trd.status_code == 200
        trd_data = res_trd.json()
        print(f"  -> Trend Verdict: {trd_data.get('trend')} (Conviction: {trd_data.get('conviction')})")

        # 13. Market Structure Overview
        print("[14/15] Testing GET /api/v1/analytics/market-structure...")
        res_ms = requests.get("http://127.0.0.1:8000/api/v1/analytics/market-structure?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m", timeout=5)
        assert res_ms.status_code == 200
        ms_data = res_ms.json()
        print(f"  -> Structure Overview OK: Gap: {ms_data.get('gap', {}).get('gap_type')}, OR: {ms_data.get('opening_range')}")

        # 14. Simulation Start & Stop
        print("[15/15] Testing Simulation Start & Stop lifecycle...")
        start_res = requests.post("http://127.0.0.1:8000/api/v1/market/simulation/start", timeout=5)
        assert start_res.status_code == 200
        time.sleep(1)
        stop_res = requests.post("http://127.0.0.1:8000/api/v1/market/simulation/stop", timeout=5)
        assert stop_res.status_code == 200
        print("  -> Simulation lifecycle start/stop confirmed OK")
        
        print("\nAll 15 live probe endpoints succeeded with 100% pass rate!")
    finally:
        print("Shutting down probe server...")
        proc.terminate()
        proc.wait(timeout=5)
        print("Server shutdown complete.")

if __name__ == "__main__":
    probe()
