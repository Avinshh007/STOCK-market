"""
Unit tests for NewsService orchestrator and source registry.
Validates deduplication, sentiment aggregation, and event detection.
"""

import pytest
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from backend.app.services.news.news_service import NewsService
from backend.app.services.news.provider_base import NewsItem
from backend.app.services.intelligence_service import IntelligenceService
from backend.app.models.news import NewsArticle, MarketEvent
from backend.app.models.intelligence import IntelligenceSource


def test_source_registry_complete_catalog(db_session: Session):
    """Verify all 20 specified sources are registered with distinct operational statuses."""
    res = IntelligenceService.get_sources(db=db_session)
    assert res.total_sources == 20
    assert res.enabled_sources == 20

    sources_by_name = {s.source_name: s for s in res.sources}

    # Verify Indian Financial News
    assert "Moneycontrol" in sources_by_name
    assert "Economic Times Markets" in sources_by_name
    assert "Business Standard" in sources_by_name
    assert "Mint / Livemint" in sources_by_name
    assert "CNBC-TV18" in sources_by_name
    assert "NDTV Profit" in sources_by_name
    assert "Financial Express" in sources_by_name

    # Verify International Financial News
    assert "Reuters India" in sources_by_name
    assert "Bloomberg" in sources_by_name
    assert sources_by_name["Bloomberg"].operational_status == "PENDING_LICENSE"
    assert sources_by_name["Bloomberg"].auth_required is True

    # Verify Global Market Information
    assert "GIFT Nifty" in sources_by_name
    assert sources_by_name["GIFT Nifty"].operational_status == "PENDING_LICENSE"
    assert "Investing.com" in sources_by_name
    assert "Yahoo Finance" in sources_by_name
    assert "CNBC US Markets" in sources_by_name

    # Verify Additional Sources
    assert "Google News RSS" in sources_by_name
    assert "NSE Announcements and Circulars" in sources_by_name
    assert "BSE Corporate Announcements" in sources_by_name
    assert "Company Filings and IR Releases" in sources_by_name
    assert "NSE FII/DII Data" in sources_by_name
    assert "Trendlyne" in sources_by_name
    assert sources_by_name["Trendlyne"].auth_required is True
    assert "Screener.in" in sources_by_name
    assert sources_by_name["Screener.in"].auth_required is True


def test_article_ingestion_and_deduplication(db_session: Session):
    """Verify duplicate articles are rejected based on canonical identifier."""
    now = datetime.now(timezone.utc)
    item1 = NewsItem(
        title="Larsen & Toubro Wins Mega ₹5,000 Crore Hydrocarbon Order",
        source_name="Business Standard",
        source_category="Indian financial news",
        published_at=now,
        url="https://www.business-standard.com/order-win-lt-001",
        summary="L&T Hydrocarbon business secured a significant engineering contract in the Middle East.",
        guid="LT_ORDER_WIN_001",
        is_simulated=True,
    )

    # First ingestion
    ingested_1 = NewsService.ingest_news_items(db_session, [item1])
    assert ingested_1 == 1

    # Second ingestion of identical item
    ingested_2 = NewsService.ingest_news_items(db_session, [item1])
    assert ingested_2 == 0  # Deduplicated!


def test_market_sentiment_summary_calculation(db_session: Session):
    """Verify composite Market News Sentiment Index and breakdown."""
    summary = NewsService.get_market_sentiment_summary(db_session, time_window_hours=24)

    assert summary.total_articles_analyzed > 0
    assert -100.0 <= summary.market_sentiment_index <= 100.0
    assert summary.sentiment_verdict in ("BULLISH", "BEARISH", "NEUTRAL")
    assert round(summary.bullish_pct + summary.bearish_pct + summary.neutral_pct) in (99, 100, 101)


def test_market_events_generation(db_session: Session):
    """Verify high-impact news items automatically create MarketEvent records."""
    events = NewsService.get_events(db_session, limit=10)
    assert events.total_events > 0
    first_evt = events.events[0]
    assert first_evt.event_type.endswith("_EVENT")
    assert first_evt.impact_level in ("HIGH", "MODERATE", "CRITICAL")
