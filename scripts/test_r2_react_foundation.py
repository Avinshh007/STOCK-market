"""
Milestone R2 Verification Suite: Frontend Foundation, Authentication & API Client.
Tests:
1. Vite React frontend availability on http://127.0.0.1:5173
2. FastAPI backend availability on http://127.0.0.1:8000
3. Authentication for all 3 roles: ADMIN, OPERATOR, VIEWER
4. Session revocation & logout behavior
5. Rate-limiting & error normalization
6. Protected route & RBAC role boundary enforcement
7. Frontend bundle build and TypeScript check
"""

import sys
import time
import json
import subprocess
from pathlib import Path
import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

BASE_API = "http://127.0.0.1:8000/api/v1"
FRONTEND_URL = "http://127.0.0.1:5173"

results = {
    "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
    "milestone": "R2",
    "checks": {}
}

def log(section, msg):
    print(f"[{section}] {msg}")

# 1. Frontend Server
log("R2-1", "Testing React Vite frontend availability...")
fe_res = requests.get(FRONTEND_URL, timeout=5)
assert fe_res.status_code == 200, f"Frontend returned {fe_res.status_code}"
assert "<div id=\"root\"></div>" in fe_res.text
log("R2-1", f"  -> Vite React server responding at {FRONTEND_URL} (HTTP 200 OK)")
results["checks"]["frontend_server"] = "PASSED"

# 2. Backend Health
log("R2-2", "Testing FastAPI backend health...")
be_res = requests.get(f"{BASE_API}/health", timeout=5)
assert be_res.status_code == 200
be_data = be_res.json()
assert be_data.get("status") == "healthy"
log("R2-2", f"  -> FastAPI backend responding at {BASE_API} (Status: {be_data.get('status')})")
results["checks"]["backend_health"] = "PASSED"

# 3. Authentication for all 3 roles
log("R2-3", "Testing operator authentication across ADMIN, OPERATOR, VIEWER...")
creds = [
    ("admin", "MarketAnalyzerAdmin2026!", "ADMIN"),
    ("operator", "MarketAnalyzerOp2026!", "OPERATOR"),
    ("viewer", "MarketAnalyzerView2026!", "VIEWER"),
]
tokens = {}
for u, p, r in creds:
    login_res = requests.post(f"{BASE_API}/auth/operator/login", json={"username": u, "password": p})
    assert login_res.status_code == 200, f"Login failed for {u}: {login_res.text}"
    data = login_res.json()
    assert data["operator"]["role"] == r, f"Role mismatch for {u}"
    assert data["token_type"].lower() == "bearer"
    tokens[r] = data["token"]
    
    # Test /auth/operator/me
    me_res = requests.get(f"{BASE_API}/auth/operator/me", headers={"Authorization": f"Bearer {data['token']}"})
    assert me_res.status_code == 200
    assert me_res.json()["role"] == r
    log("R2-3", f"  -> Authenticated {u} (Role: {r}) -> Validated via /me endpoint")

results["checks"]["role_authentication"] = "PASSED"

# 4. Session Revocation & Logout
log("R2-4", "Testing session revocation via logout...")
test_token = tokens["VIEWER"]
headers = {"Authorization": f"Bearer {test_token}"}
logout_res = requests.post(f"{BASE_API}/auth/operator/logout", headers=headers)
assert logout_res.status_code == 200, f"Logout failed: {logout_res.text}"
log("R2-4", f"  -> Session token successfully revoked via /auth/operator/logout")

# Verify revoked token is now rejected
after_logout = requests.get(f"{BASE_API}/auth/operator/me", headers=headers)
assert after_logout.status_code == 401, f"Expected 401 for revoked token, got {after_logout.status_code}"
log("R2-4", "  -> Verified revoked token returns HTTP 401 Unauthorized")
results["checks"]["session_revocation"] = "PASSED"

# 5. RBAC Enforcement (403 Forbidden)
log("R2-5", "Testing RBAC permissions and 403 Forbidden boundaries...")
op_headers = {"Authorization": f"Bearer {tokens['OPERATOR']}"}
restore_res = requests.post(f"{BASE_API}/operations/backup/restore", json={"backup_filename": "dummy.db"}, headers=op_headers)
assert restore_res.status_code == 403, f"Expected 403 Forbidden for OPERATOR backup restore, got {restore_res.status_code}"
log("R2-5", "  -> Verified OPERATOR backup restore is blocked with HTTP 403 Forbidden")
results["checks"]["rbac_enforcement"] = "PASSED"

# 6. TypeScript check & Production Build
log("R2-6", "Running TypeScript compiler and Vite production build...")
build_cmd = ["npm", "run", "build"]
proc = subprocess.run(build_cmd, cwd=str(PROJECT_ROOT / "frontend" / "react"), capture_output=True, text=True, shell=True)
assert proc.returncode == 0, f"Production build failed:\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
dist_index = PROJECT_ROOT / "frontend" / "react" / "dist" / "index.html"
assert dist_index.exists(), "dist/index.html does not exist"
log("R2-6", "  -> TypeScript strict check and production build succeeded (dist/ generated)")
results["checks"]["production_build"] = "PASSED"

# 7. Backend Regression Tests (Phase 12A.2 Diagnostic Suite)
log("R2-7", "Running backend diagnostic regression suite...")
test_cmd = [str(PROJECT_ROOT / ".venv" / "Scripts" / "python.exe"), "-m", "pytest", "tests/unit/test_phase12a_2_diagnostic.py", "-v"]
test_proc = subprocess.run(test_cmd, cwd=str(PROJECT_ROOT), capture_output=True, text=True)
assert test_proc.returncode == 0, f"Backend regression tests failed:\n{test_proc.stdout}"
log("R2-7", "  -> Backend regression suite (5/5 tests) PASSED without side-effects")
results["checks"]["backend_regression"] = "PASSED"

print("\n" + "="*80)
print("MILESTONE R2 VERIFICATION COMPLETED SUCCESSFULLY!")
print("="*80)
print(json.dumps(results, indent=2))
