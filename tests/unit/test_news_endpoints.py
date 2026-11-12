"""
Unit and integration tests for News Intelligence REST endpoints.
"""

from fastapi.testclient import TestClient


def test_get_news_sources_endpoint(client: TestClient):
    """Verify GET /api/v1/news/sources returns all 20 configured sources."""
    res = client.get("/api/v1/news/sources")
    assert res.status_code == 200
    data = res.json()
    assert data["total_sources"] == 20
    assert len(data["sources"]) == 20
    assert "categories" in data


def test_toggle_news_source_endpoint(client: TestClient):
    """Verify POST /api/v1/news/sources/{source_id}/toggle."""
    # Toggle source 1 to False
    res_off = client.post("/api/v1/news/sources/1/toggle", json={"is_enabled": False})
    assert res_off.status_code == 200
    assert res_off.json()["is_enabled"] is False

    # Toggle back to True
    res_on = client.post("/api/v1/news/sources/1/toggle", json={"is_enabled": True})
    assert res_on.status_code == 200
    assert res_on.json()["is_enabled"] is True


def test_get_news_articles_endpoint(client: TestClient):
    """Verify GET /api/v1/news/articles with pagination and filtering."""
    res = client.get("/api/v1/news/articles?page=1&page_size=5")
    assert res.status_code == 200
    data = res.json()
    assert data["total_articles"] > 0
    assert len(data["articles"]) <= 5

    first_art = data["articles"][0]
    assert "article_id" in first_art
    assert "title" in first_art
    assert "sentiment_score" in first_art
    assert "sentiment_label" in first_art
    assert "impact_rating" in first_art


def test_get_news_articles_ticker_filter(client: TestClient):
    """Verify ticker-specific filtering."""
    res = client.get("/api/v1/news/articles?ticker=TCS")
    assert res.status_code == 200
    data = res.json()
    assert data["total_articles"] > 0
    for art in data["articles"]:
        assert "TCS" in (art["tagged_entities"] or "") or art["primary_entity"] == "TCS"


def test_get_article_details_endpoint(client: TestClient):
    """Verify GET /api/v1/news/articles/{article_id}."""
    # Get first article ID
    list_res = client.get("/api/v1/news/articles?page_size=1")
    assert list_res.status_code == 200
    first_id = list_res.json()["articles"][0]["article_id"]

    res = client.get(f"/api/v1/news/articles/{first_id}")
    assert res.status_code == 200
    art = res.json()
    assert art["article_id"] == first_id
    assert "title" in art


def test_get_article_details_not_found(client: TestClient):
    """Verify 404 on invalid article ID."""
    res = client.get("/api/v1/news/articles/NON_EXISTENT_ID")
    assert res.status_code == 404


def test_get_market_sentiment_summary_endpoint(client: TestClient):
    """Verify GET /api/v1/news/sentiment/summary."""
    res = client.get("/api/v1/news/sentiment/summary?time_window_hours=24")
    assert res.status_code == 200
    data = res.json()
    assert "market_sentiment_index" in data
    assert "sentiment_verdict" in data
    assert -100 <= data["market_sentiment_index"] <= 100
    assert "bullish_pct" in data
    assert "top_bullish_tickers" in data


def test_get_market_events_endpoint(client: TestClient):
    """Verify GET /api/v1/news/events."""
    res = client.get("/api/v1/news/events?limit=10")
    assert res.status_code == 200
    data = res.json()
    assert data["total_events"] > 0
    assert len(data["events"]) <= 10


def test_news_sync_endpoint(client: TestClient):
    """Verify POST /api/v1/news/sync triggers ingestion."""
    res = client.post("/api/v1/news/sync")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] in ("SUCCESS", "PARTIAL")
    assert data["total_articles_in_db"] > 0


def test_news_updates_module_9_status(client: TestClient):
    """Verify querying news updates Module 9 (News intelligence) status to operational."""
    client.get("/api/v1/news/sentiment/summary")

    res = client.get("/api/v1/system/overview")
    assert res.status_code == 200
    data = res.json()
    modules = {m["module_number"]: m for m in data["modules"]}
    assert modules[9]["status"] == "operational"  # News intelligence
