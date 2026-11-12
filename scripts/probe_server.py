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

    print("[1/6] Starting FastAPI backend on http://127.0.0.1:8000...")
    proc = subprocess.Popen([sys.executable, "scripts/run_backend.py"], env=env)
    
    try:
        # Wait for server to boot
        time.sleep(3)
        
        # Probe health endpoint
        print("[2/6] Testing GET /api/v1/health...")
        res = requests.get("http://127.0.0.1:8000/api/v1/health", timeout=5)
        print("  -> Status:", res.status_code, res.json())
        assert res.status_code == 200
        
        # Probe Upstox auth status
        print("[3/6] Testing GET /api/v1/upstox/status...")
        res_auth = requests.get("http://127.0.0.1:8000/api/v1/upstox/status", timeout=5)
        print("  -> Status:", res_auth.status_code, res_auth.json())
        assert res_auth.status_code == 200
        
        # Probe Upstox auth dialog URL
        print("[4/6] Testing GET /api/v1/upstox/auth/url...")
        res_url = requests.get("http://127.0.0.1:8000/api/v1/upstox/auth/url", timeout=5)
        print("  -> Status:", res_url.status_code, "URL generated successfully")
        assert res_url.status_code == 200

        # Probe Instrument Master status
        print("[5/6] Testing GET /api/v1/instruments/status...")
        res_inst = requests.get("http://127.0.0.1:8000/api/v1/instruments/status", timeout=5)
        inst_data = res_inst.json()
        print(f"  -> Total instruments: {inst_data.get('total_instruments')}, Stocks: {inst_data.get('stocks_count')}")
        assert res_inst.status_code == 200
        assert inst_data.get("total_instruments", 0) > 0

        # Probe Instrument Search
        print("[6/6] Testing GET /api/v1/instruments/search?q=NIFTY...")
        res_search = requests.get("http://127.0.0.1:8000/api/v1/instruments/search?q=NIFTY", timeout=5)
        search_data = res_search.json()
        print(f"  -> Found {search_data.get('count')} matching instruments for query 'NIFTY'")
        assert res_search.status_code == 200
        assert search_data.get("count", 0) > 0
        
        print("\nAll live endpoint probes succeeded!")
    finally:
        print("Shutting down probe server...")
        proc.terminate()
        proc.wait(timeout=5)
        print("Server shutdown complete.")

if __name__ == "__main__":
    probe()
