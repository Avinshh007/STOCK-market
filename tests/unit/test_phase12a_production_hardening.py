"""
Phase 12A Production Readiness & Deployment Hardening Test Suite.
Verifies production configuration guardrails, SQLite WAL mode, database backup/restore,
login rate limiting, candle sequence integrity, and the 14-dimension monitoring dashboard.
"""

import os
import time
import pytest
from datetime import datetime, timezone, timedelta
from pathlib import Path
from sqlalchemy import text
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.core.database import SessionLocal, get_database_telemetry
from backend.app.services.backup_service import DatabaseBackupService
from backend.app.services.auth.operator_auth_service import OperatorAuthService
from backend.app.services.data_integrity_service import CandleIntegrityService
from backend.app.services.operations.operations_health_service import OperationsHealthService
from backend.app.main import app


@pytest.fixture(autouse=True)
def clean_rate_limits():
    """Ensures a clean rate limiter state before and after each test."""
    OperatorAuthService.clear_all_rate_limits()
    yield
    OperatorAuthService.clear_all_rate_limits()


# =========================================================================
# 1. PRODUCTION CONFIGURATION GUARDRAILS
# =========================================================================

def test_production_config_rejects_default_secret_key():
    """Production mode must reject default or sample secret key."""
    with pytest.raises(ValueError, match="Production mode cannot use the default"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            SECRET_KEY="dev-secret-key-market-analyzer-2026-replace-in-prod",
            OPERATOR_ADMIN_PASSWORD="StrongSecureProductionPassword2026!#",
        )


def test_production_config_rejects_short_secret_key():
    """Production mode must reject secret keys under 32 characters."""
    with pytest.raises(ValueError, match="at least 32 characters"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            SECRET_KEY="short-secret-key",
            OPERATOR_ADMIN_PASSWORD="StrongSecureProductionPassword2026!#",
        )


def test_production_config_rejects_default_operator_password():
    """Production mode must reject default operator admin password."""
    with pytest.raises(ValueError, match="strong, non-default OPERATOR_ADMIN_PASSWORD"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            SECRET_KEY="a" * 32,
            OPERATOR_ADMIN_PASSWORD="MarketAnalyzerAdmin2026!",
        )


def test_production_config_rejects_debug_true():
    """Production mode must reject DEBUG=True."""
    with pytest.raises(ValueError, match="DEBUG=False"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=True,
            SECRET_KEY="a" * 32,
            OPERATOR_ADMIN_PASSWORD="StrongSecureProductionPassword2026!#",
        )


def test_production_config_rejects_wildcard_cors():
    """Production mode must reject wildcard '*' in ALLOWED_ORIGINS."""
    with pytest.raises(ValueError, match="prohibited in production"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            SECRET_KEY="a" * 32,
            OPERATOR_ADMIN_PASSWORD="StrongSecureProductionPassword2026!#",
            ALLOWED_ORIGINS=["*"],
        )


def test_production_config_valid():
    """Valid production configuration passes validation without errors."""
    prod_settings = Settings(
        ENVIRONMENT="production",
        DEBUG=False,
        SECRET_KEY="9a7c3e5f1b2d4a6c8e0f2a4b6d8e0f1a3c5e7b9d1f3a5c7e9b1d3f5a7c9e1b3d",
        OPERATOR_ADMIN_PASSWORD="StrongSecureProductionPassword2026!#",
        ALLOWED_ORIGINS=["http://localhost:8501", "https://analyzer.example.com"],
    )
    assert prod_settings.ENVIRONMENT == "production"
    assert prod_settings.DEBUG is False


# =========================================================================
# 2. SQLITE WAL MODE & PRAGMAS
# =========================================================================

def test_sqlite_wal_mode_and_telemetry():
    """Verifies SQLite engine runs in WAL mode with busy_timeout and foreign keys."""
    with SessionLocal() as db:
        telemetry = get_database_telemetry(db)
        assert telemetry["engine"] == "sqlite"
        assert telemetry["journal_mode"] == "WAL"
        assert telemetry["busy_timeout_ms"] == 5000
        assert telemetry["foreign_keys"] is True
        assert telemetry["exists"] is True
        assert telemetry["size_bytes"] > 0


# =========================================================================
# 3. DATABASE ONLINE BACKUP & INTEGRITY VERIFICATION
# =========================================================================

def test_database_backup_creation_and_integrity():
    """Verifies atomic online SQLite backup, SHA-256 calculation, and integrity check."""
    with SessionLocal() as db:
        backup_result = DatabaseBackupService.create_backup(
            db=db,
            label="test_phase12a",
            operator_username="TEST_RUNNER",
        )

        assert backup_result["status"] == "success"
        assert "backup_filename" in backup_result
        assert backup_result["integrity_check"] == "ok"
        assert len(backup_result["sha256"]) == 64
        assert backup_result["size_bytes"] > 0

        # Verify integrity of the created file
        verify_result = DatabaseBackupService.verify_backup_integrity(backup_result["backup_filename"])
        assert verify_result["status"] == "verified"
        assert verify_result["is_healthy"] is True
        assert verify_result["sha256"] == backup_result["sha256"]

        # List backups
        all_backups = DatabaseBackupService.list_backups()
        filenames = [b["filename"] for b in all_backups]
        assert backup_result["backup_filename"] in filenames


def test_database_backup_pruning():
    """Verifies that pruning preserves at least 1 backup even if expired."""
    pruned = DatabaseBackupService.prune_old_backups()
    assert isinstance(pruned, int)
    remaining = DatabaseBackupService.list_backups()
    assert len(remaining) >= 1


# =========================================================================
# 4. LOGIN RATE LIMITING
# =========================================================================

def test_operator_login_rate_limiting_unit():
    """Tests the in-memory rate limiter logic."""
    ident = "test_ip:test_user"

    # Initial state: allowed
    is_allowed, retry = OperatorAuthService.check_rate_limit(ident)
    assert is_allowed is True
    assert retry == 0

    # Record 4 failed attempts: still allowed
    for _ in range(4):
        OperatorAuthService.record_failed_attempt(ident)
    is_allowed, retry = OperatorAuthService.check_rate_limit(ident)
    assert is_allowed is True

    # 5th failed attempt: triggers lockout
    OperatorAuthService.record_failed_attempt(ident)
    is_allowed, retry = OperatorAuthService.check_rate_limit(ident)
    assert is_allowed is False
    assert retry > 0

    # Reset upon success
    OperatorAuthService.reset_failed_attempts(ident)
    is_allowed, retry = OperatorAuthService.check_rate_limit(ident)
    assert is_allowed is True


def test_operator_login_rate_limiting_http():
    """Tests HTTP 429 response when failed login threshold is exceeded."""
    client = TestClient(app)

    # Make 5 failed login attempts
    for _ in range(5):
        res = client.post(
            "/api/v1/auth/operator/login",
            json={"username": "admin", "password": "WrongPassword123!"},
        )
        assert res.status_code == 401

    # 6th attempt must be rejected with 429 Too Many Requests
    locked_res = client.post(
        "/api/v1/auth/operator/login",
        json={"username": "admin", "password": "WrongPassword123!"},
    )
    assert locked_res.status_code == 429
    res_json = locked_res.json()
    error_msg = res_json.get("error", {}).get("message") or res_json.get("detail", "")
    assert "Too many failed login attempts" in error_msg
    assert "Retry-After" in locked_res.headers


# =========================================================================
# 5. CANDLE SEQUENCE INTEGRITY & DATA PROVENANCE
# =========================================================================

def test_candle_integrity_valid_sequence():
    """Valid monotonic candle sequence returns 100% integrity score."""
    base_time = datetime(2026, 11, 13, 9, 15, tzinfo=timezone.utc)
    candles = [
        {
            "timestamp": (base_time + timedelta(minutes=i)).isoformat(),
            "open": 24000.0 + i * 2,
            "high": 24050.0 + i * 2,
            "low": 23990.0 + i * 2,
            "close": 24030.0 + i * 2,
            "volume": 1500,
            "provenance": "REAL",
        }
        for i in range(10)
    ]
    res = CandleIntegrityService.validate_candle_sequence(candles, expected_timeframe="1m")
    assert res["is_valid"] is True
    assert res["anomalies_count"] == 0
    assert res["integrity_score"] == 100.0

    prov = CandleIntegrityService.audit_data_provenance(candles)
    assert prov["real_pct"] == 100.0
    assert prov["simulated_pct"] == 0.0


def test_candle_integrity_detects_duplicates_and_out_of_order():
    """Detects duplicate and out-of-order candle timestamps."""
    t0 = datetime(2026, 11, 13, 9, 15, tzinfo=timezone.utc)
    t1 = datetime(2026, 11, 13, 9, 16, tzinfo=timezone.utc)
    t2 = datetime(2026, 11, 13, 9, 14, tzinfo=timezone.utc)  # Backward step!

    candles = [
        {"timestamp": t0.isoformat(), "open": 24000, "high": 24050, "low": 23990, "close": 24020, "volume": 100},
        {"timestamp": t1.isoformat(), "open": 24020, "high": 24060, "low": 24010, "close": 24050, "volume": 120},
        {"timestamp": t1.isoformat(), "open": 24020, "high": 24060, "low": 24010, "close": 24050, "volume": 120},  # Duplicate
        {"timestamp": t2.isoformat(), "open": 23980, "high": 24010, "low": 23970, "close": 24000, "volume": 90},   # Out of order
    ]
    res = CandleIntegrityService.validate_candle_sequence(candles, expected_timeframe="1m")
    assert res["is_valid"] is False
    assert res["duplicate_count"] == 1
    assert res["out_of_order_count"] == 1
    assert res["integrity_score"] < 100.0


def test_candle_integrity_detects_geometry_violations():
    """Detects High < Low and non-positive price geometry errors."""
    t0 = datetime(2026, 11, 13, 9, 15, tzinfo=timezone.utc)
    candles = [
        {
            "timestamp": t0.isoformat(),
            "open": 24000,
            "high": 23900,  # High < Open and High < Low!
            "low": 23950,
            "close": 23920,
            "volume": -50,  # Negative volume!
        }
    ]
    res = CandleIntegrityService.validate_candle_sequence(candles, expected_timeframe="1m")
    assert res["is_valid"] is False
    assert res["geometry_violation_count"] == 1
    assert len(res["issues"]) > 0


# =========================================================================
# 6. OPERATIONAL MONITORING DASHBOARD (14 DIMENSIONS)
# =========================================================================

def test_operational_monitoring_dashboard_aggregation():
    """Verifies that all 14 required operational dimensions are present and structured."""
    with SessionLocal() as db:
        dash = OperationsHealthService.get_operational_monitoring_dashboard(db)

        # 1. Overall Status
        assert dash.overall_status in ["OPERATIONAL", "DEGRADED", "CRITICAL"]

        # 2. Backend
        assert dash.backend["version"] == "0.1.0"
        assert dash.backend["port"] == 8000

        # 3. Frontend
        assert dash.frontend["port"] == 8501
        assert "http://localhost:8501" in dash.frontend["allowed_origins"]

        # 4. Database
        assert dash.database["engine"] == "sqlite"
        assert dash.database["journal_mode"] == "WAL"
        assert dash.database["size_bytes"] > 0

        # 5. Scheduler
        assert "is_running" in dash.scheduler
        assert dash.scheduler["registered_jobs_count"] >= 10

        # 6. WebSocket
        assert "active_connections" in dash.websocket

        # 7. Data Freshness
        assert dash.data_freshness["status"] in ["FRESH", "STALE", "UNKNOWN"]

        # 8. Instrument Master
        assert dash.instrument_master["total_instruments"] > 0

        # 9. News Intelligence
        assert "sentiment_engine" in dash.news_intelligence

        # 10. Failed Jobs
        assert isinstance(dash.failed_jobs_24h, int)

        # 11. API Errors
        assert isinstance(dash.api_errors_24h, int)

        # 12. Host Disk Usage
        assert dash.host_disk_usage["total_gb"] > 0
        assert dash.host_disk_usage["free_gb"] > 0
        assert 0.0 <= dash.host_disk_usage["percent_used"] <= 100.0

        # 13. Backups
        assert dash.database_backups["total_backups"] >= 1

        # 14. Simulated Positions & Risk Safety
        assert isinstance(dash.active_simulated_positions, int)
        assert "trading_system_enabled" in dash.risk_and_safety
        assert "kill_switch_active" in dash.risk_and_safety


def test_monitoring_dashboard_endpoint_http():
    """Verifies GET /api/v1/operations/monitoring-dashboard HTTP endpoint."""
    client = TestClient(app)
    res = client.get("/api/v1/operations/monitoring-dashboard")
    assert res.status_code == 200
    data = res.json()
    assert "overall_status" in data
    assert data["database"]["journal_mode"] == "WAL"
    assert data["host_disk_usage"]["total_gb"] > 0
