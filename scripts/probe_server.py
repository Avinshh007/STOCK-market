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

    print("[1/4] Starting FastAPI backend on http://127.0.0.1:8000...")
    proc = subprocess.Popen([sys.executable, "scripts/run_backend.py"], env=env)
    
    try:
        # Wait for server to boot
        time.sleep(3)
        
        # Probe health endpoint
        print("[2/4] Testing GET /api/v1/health...")
        res = requests.get("http://127.0.0.1:8000/api/v1/health", timeout=5)
        print("  -> Status:", res.status_code, res.json())
        assert res.status_code == 200
        
        # Probe detailed diagnostics
        print("[3/4] Testing GET /api/v1/health/detailed...")
        res_detailed = requests.get("http://127.0.0.1:8000/api/v1/health/detailed", timeout=5)
        print("  -> Status:", res_detailed.status_code, res_detailed.json())
        assert res_detailed.status_code == 200
        
        # Probe system overview
        print("[4/4] Testing GET /api/v1/system/overview...")
        res_sys = requests.get("http://127.0.0.1:8000/api/v1/system/overview", timeout=5)
        data = res_sys.json()
        print(f"  -> Total modules: {data.get('total_modules')}, Operational: {data.get('operational_modules')}")
        assert data.get("total_modules") == 22
        
        print("\nAll live endpoint probes succeeded!")
    finally:
        print("Shutting down probe server...")
        proc.terminate()
        proc.wait(timeout=5)
        print("Server shutdown complete.")

if __name__ == "__main__":
    probe()
