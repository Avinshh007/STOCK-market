"""
Market Intelligence Hub source registry service.
Configures and manages official and permitted news and market feeds.
"""

from datetime import datetime, timezone
from typing import List, Optional
from sqlalchemy.orm import Session
from backend.app.models.intelligence import IntelligenceSource
from backend.app.schemas.intelligence import (
    IntelligenceSourceSchema,
    SourceRegistryResponse,
)
from backend.app.core.logging import app_logger

# Initial Source Registry Catalogue
SOURCES_CATALOG = [
    # Indian News Sources
    ("Moneycontrol", "Indian news", "RSS", "https://www.moneycontrol.com/rss/MCtopnews.xml", 15, "Top Indian financial news via RSS"),
    ("Economic Times Markets", "Indian news", "RSS", "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms", 15, "ET markets RSS feed"),
    ("Business Standard", "Indian news", "RSS", "https://www.business-standard.com/rss/markets-106.rss", 15, "Business Standard market feed"),
    ("Livemint", "Indian news", "RSS", "https://www.livemint.com/rss/markets", 15, "Mint financial news RSS feed"),
    ("CNBC-TV18", "Indian news", "RSS", "https://www.cnbctv18.com/commonfeeds/v1/cnews/rss/market.xml", 15, "CNBC-TV18 market updates"),
    ("NDTV Profit", "Indian news", "RSS", "https://feeds.feedburner.com/ndtvprofit-latest", 15, "NDTV Profit financial feed"),
    ("Financial Express", "Indian news", "RSS", "https://www.financialexpress.com/market/feed/", 15, "Financial Express market headlines"),
    # International News
    ("Reuters", "International news", "Official API / Permitted RSS", "https://www.reutersagency.com/feed/?taxonomy=markets&post_type=best", 30, "Reuters global business wire"),
    ("Bloomberg", "International news", "Official API / Licensed Feed", "https://feeds.bloomberg.com/markets/news.rss", 30, "Bloomberg global financial news (licensed/RSS)"),
    # Global Market Information
    ("GIFT Nifty", "Global market", "Official API / Permitted Feed", None, 5, "NSE International Exchange GIFT Nifty futures"),
    ("Investing.com", "Global market", "Official API / Permitted Feed", None, 15, "Global indices, commodities, and currencies"),
    ("Yahoo Finance", "Global market", "Official API / Permitted Feed", None, 10, "US and international index benchmark feeds"),
    ("CNBC US Markets", "Global market", "RSS", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=15839069", 15, "Wall Street and macroeconomic cues"),
    # Official and Research Information
    ("NSE FII/DII Data", "Official / Research", "Official NSE API", "https://www.nseindia.com/api/fiidiiTradeReact", 60, "Official end-of-day institutional flows"),
    ("Trendlyne", "Official / Research", "Licensed API / Feed", None, 120, "Institutional holdings and stock screening data"),
    ("Screener.in", "Official / Research", "Official / Permitted Export", None, 180, "Fundamental financial metrics and quarterly results"),
    # Aggregator
    ("Google News RSS", "Aggregator", "RSS", "https://news.google.com/rss/search?q=NSE+BSE+Indian+Stock+Market&hl=en-IN&gl=IN&ceid=IN:en", 10, "Aggregated real-time market headlines"),
]


class IntelligenceService:
    """Service to handle the Source Registry of Market Intelligence Hub."""

    @staticmethod
    def seed_sources_if_empty(db: Session) -> None:
        """Seeds default permitted news and financial sources."""
        try:
            count = db.query(IntelligenceSource).count()
            if count == 0:
                app_logger.info("Seeding intelligence sources registry into database...")
                for name, cat, method, url, interval, notes in SOURCES_CATALOG:
                    src = IntelligenceSource(
                        source_name=name,
                        category=cat,
                        access_method=method,
                        endpoint_or_feed_url=url,
                        is_enabled=True,
                        sync_interval_minutes=interval,
                        notes=notes,
                        reliability_score=0.95,
                    )
                    db.add(src)
                db.commit()
                app_logger.info("Successfully registered {} intelligence sources.", len(SOURCES_CATALOG))
        except Exception as exc:
            app_logger.error("Error seeding intelligence sources: {}", exc)
            db.rollback()

    @staticmethod
    def get_sources(
        db: Session, category: Optional[str] = None
    ) -> SourceRegistryResponse:
        """Retrieves registered sources with optional category filtering."""
        query = db.query(IntelligenceSource)
        if category:
            query = query.filter(IntelligenceSource.category == category)

        sources = query.order_by(IntelligenceSource.category.asc(), IntelligenceSource.source_name.asc()).all()
        categories = list(set(s.category for s in sources))
        enabled_count = sum(1 for s in sources if s.is_enabled)

        return SourceRegistryResponse(
            total_sources=len(sources),
            enabled_sources=enabled_count,
            categories=sorted(categories),
            sources=[IntelligenceSourceSchema.model_validate(s) for s in sources],
            timestamp=datetime.now(timezone.utc),
        )

    @staticmethod
    def toggle_source(db: Session, source_id: int, is_enabled: bool) -> Optional[IntelligenceSourceSchema]:
        """Toggles a source between enabled and disabled status."""
        source = db.query(IntelligenceSource).filter(IntelligenceSource.id == source_id).first()
        if not source:
            return None
        source.is_enabled = is_enabled
        db.commit()
        db.refresh(source)
        app_logger.info(
            "Source '{}' (ID: {}) status updated to enabled={}",
            source.source_name,
            source.id,
            is_enabled,
        )
        return IntelligenceSourceSchema.model_validate(source)
