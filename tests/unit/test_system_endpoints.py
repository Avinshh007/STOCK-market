"""
Unit tests for system architecture endpoints.
"""

from fastapi.testclient import TestClient


def test_list_all_modules(client: TestClient):
    """Verify GET /api/v1/system/modules returns 22 modules in order."""
    response = client.get("/api/v1/system/modules")
    assert response.status_code == 200
    modules = response.json()
    assert len(modules) == 22

    # Verify first and last modules
    assert modules[0]["module_number"] == 1
    assert modules[0]["module_name"] == "Upstox authentication"

    assert modules[-1]["module_number"] == 22
    assert modules[-1]["module_name"] == "System monitoring"


def test_system_overview(client: TestClient):
    """Verify GET /api/v1/system/overview aggregates system architecture metrics."""
    response = client.get("/api/v1/system/overview")
    assert response.status_code == 200
    data = response.json()
    assert data["total_modules"] == 22
    assert data["operational_modules"] == 22
    assert data["system_status"] == "healthy"
    assert len(data["modules"]) == 22
