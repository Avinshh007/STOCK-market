"""
Unit tests for health check endpoints.
"""

from fastapi.testclient import TestClient


def test_root_endpoint(client: TestClient):
    """Verify that root endpoint returns operational metadata."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["project"] == "Market Analyzer"
    assert data["status"] == "operational"
    assert "/docs" in data["docs_url"]


def test_basic_health_ping(client: TestClient):
    """Verify lightweight GET /api/v1/health."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["project_name"] == "Market Analyzer"
    assert "timestamp" in data


def test_detailed_health(client: TestClient):
    """Verify detailed diagnostics GET /api/v1/health/detailed."""
    response = client.get("/api/v1/health/detailed")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert "database" in data
    assert data["database"]["connected"] is True
    assert data["database"]["latency_ms"] >= 0.0
    assert data["active_modules_count"] == 22


def test_database_health_check(client: TestClient):
    """Verify direct DB ping GET /api/v1/health/db."""
    response = client.get("/api/v1/health/db")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "healthy"
    assert data["connected"] is True
    assert data["latency_ms"] >= 0.0
