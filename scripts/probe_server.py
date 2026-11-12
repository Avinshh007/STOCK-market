"""
Live diagnostic verification script.
Starts FastAPI backend in a background process, queries all endpoints,
verifies responses, and cleanly shuts down.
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

    print("[1/9] Starting FastAPI backend on http://127.0.0.1:8000...")
    proc = subprocess.Popen([sys.executable, "scripts/run_backend.py"], env=env)
    
    try:
        time.sleep(3)
        
        # Health
        print("[2/9] Testing GET /api/v1/health...")
        res = requests.get("http://127.0.0.1:8000/api/v1/health", timeout=5)
        assert res.status_code == 200
        print("  -> Health OK:", res.json()["status"])
        
        # Upstox
        print("[3/9] Testing GET /api/v1/upstox/status...")
        res_auth = requests.get("http://127.0.0.1:8000/api/v1/upstox/status", timeout=5)
        assert res_auth.status_code == 200
        print("  -> Upstox status OK (is_authenticated:", res_auth.json()["is_authenticated"], ")")
        
        # Instruments
        print("[4/9] Testing GET /api/v1/instruments/status...")
        res_inst = requests.get("http://127.0.0.1:8000/api/v1/instruments/status", timeout=5)
        assert res_inst.status_code == 200
        print("  -> Total instruments:", res_inst.json().get("total_instruments"))

        # Market Feed Status
        print("[5/9] Testing GET /api/v1/market/status...")
        res_mkt = requests.get("http://127.0.0.1:8000/api/v1/market/status", timeout=5)
        assert res_mkt.status_code == 200
        mkt_status = res_mkt.json()
        print(f"  -> Feed provider: {mkt_status.get('feed_provider')}, is_simulated: {mkt_status.get('is_simulated')}")

        # Market Candles
        print("[6/9] Testing GET /api/v1/market/candles?instrument_key=NSE_INDEX|Nifty+50&timeframe=1m...")
        res_candles = requests.get("http://127.0.0.1:8000/api/v1/market/candles?instrument_key=NSE_INDEX|Nifty+50&timeframe=1m&page_size=5", timeout=5)
        assert res_candles.status_code == 200
        c_data = res_candles.json()
        print(f"  -> Total candles available: {c_data.get('total_candles')}, Label: '{c_data.get('label')}'")

        # Latest Quote
        print("[7/9] Testing GET /api/v1/market/latest...")
        res_latest = requests.get("http://127.0.0.1:8000/api/v1/market/latest", timeout=5)
        assert res_latest.status_code == 200
        print(f"  -> Received {len(res_latest.json())} active quote snapshots")

        # Data Quality
        print("[8/9] Testing GET /api/v1/market/data-quality...")
        res_dq = requests.get("http://127.0.0.1:8000/api/v1/market/data-quality", timeout=5)
        assert res_dq.status_code == 200
        print(f"  -> Freshness status: {res_dq.json().get('freshness_status')}")

        # Start and Stop Simulation
        print("[9/9] Testing Simulation Start & Stop lifecycle...")
        start_res = requests.post("http://127.0.0.1:8000/api/v1/market/simulation/start", timeout=5)
        assert start_res.status_code == 200
        time.sleep(1)
        stop_res = requests.post("http://127.0.0.1:8000/api/v1/market/simulation/stop", timeout=5)
        assert stop_res.status_code == 200
        print("  -> Simulation lifecycle start/stop confirmed OK")
        
        print("\nAll 9 live probe endpoints succeeded!")
    finally:
        print("Shutting down probe server...")
        proc.terminate()
        proc.wait(timeout=5)
        print("Server shutdown complete.")

if __name__ == "__main__":
    probe()
