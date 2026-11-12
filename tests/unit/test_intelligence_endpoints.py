"""
Unit tests for Market Intelligence Source Registry endpoints.
"""

from fastapi.testclient import TestClient


def test_list_all_sources(client: TestClient):
    """Verify GET /api/v1/intelligence/sources returns configured sources."""
    response = client.get("/api/v1/intelligence/sources")
    assert response.status_code == 200
    data = response.json()
    assert data["total_sources"] >= 15
    assert data["enabled_sources"] >= 15
    assert any(cat in data["categories"] for cat in ["Indian news", "Indian financial news"])
    assert any(cat in data["categories"] for cat in ["International news", "International financial news"])


def test_filter_sources_by_category(client: TestClient):
    """Verify category filtering on GET /api/v1/intelligence/sources."""
    list_res = client.get("/api/v1/intelligence/sources")
    first_cat = list_res.json()["categories"][0]
    response = client.get(f"/api/v1/intelligence/sources?category={first_cat}")
    assert response.status_code == 200
    data = response.json()
    for source in data["sources"]:
        assert source["category"] == first_cat


def test_toggle_source_status(client: TestClient):
    """Verify POST /api/v1/intelligence/sources/{id}/toggle updates state."""
    # List sources first to get an ID
    list_res = client.get("/api/v1/intelligence/sources")
    first_source = list_res.json()["sources"][0]
    source_id = first_source["id"]

    # Toggle to False
    toggle_res = client.post(
        f"/api/v1/intelligence/sources/{source_id}/toggle",
        json={"is_enabled": False},
    )
    assert toggle_res.status_code == 200
    assert toggle_res.json()["is_enabled"] is False

    # Toggle back to True
    toggle_back = client.post(
        f"/api/v1/intelligence/sources/{source_id}/toggle",
        json={"is_enabled": True},
    )
    assert toggle_back.status_code == 200
    assert toggle_back.json()["is_enabled"] is True


def test_toggle_nonexistent_source(client: TestClient):
    """Verify 404 response when toggling invalid source ID."""
    response = client.post(
        "/api/v1/intelligence/sources/9999/toggle",
        json={"is_enabled": False},
    )
    assert response.status_code == 404
    assert response.json()["success"] is False
    assert response.json()["error"]["code"] == "RESOURCE_NOT_FOUND"
