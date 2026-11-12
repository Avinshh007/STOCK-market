"""
Market Intelligence Hub source registry service.
Configures and manages official, permitted news, global cues, and market feeds.
"""

from datetime import datetime, timezone
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
from backend.app.models.intelligence import IntelligenceSource
from backend.app.schemas.intelligence import (
    IntelligenceSourceSchema,
    SourceRegistryResponse,
)
from backend.app.core.logging import app_logger

# Authoritative Financial News & Market Intelligence Sources Catalogue
# Structure: (source_name, category, access_method, url, auth_required, auth_type, license_notes, sync_interval, operational_status, health_status, notes)
SOURCES_CATALOG: List[Tuple[str, str, str, Optional[str], bool, str, str, int, str, str, str]] = [
    # 1. Indian Financial News
    (
        "Moneycontrol",
        "Indian financial news",
        "RSS",
        "https://www.moneycontrol.com/rss/MCtopnews.xml",
        False,
        "None",
        "Public RSS feed for personal intelligence; non-commercial fair use.",
        15,
        "OPERATIONAL",
        "HEALTHY",
        "Top Indian financial and market news via official RSS",
    ),
    (
        "Economic Times Markets",
        "Indian financial news",
        "RSS",
        "https://economictimes.indiatimes.com/markets/rssfeeds/1977021501.cms",
        False,
        "None",
        "Public market RSS feed; personal research fair use.",
        15,
        "OPERATIONAL",
        "HEALTHY",
        "ET markets, corporate results, and sector trends",
    ),
    (
        "Business Standard",
        "Indian financial news",
        "RSS",
        "https://www.business-standard.com/rss/markets-106.rss",
        False,
        "None",
        "Public market RSS feed.",
        15,
        "OPERATIONAL",
        "HEALTHY",
        "Business Standard market analysis and corporate coverage",
    ),
    (
        "Mint / Livemint",
        "Indian financial news",
        "RSS",
        "https://www.livemint.com/rss/markets",
        False,
        "None",
        "Public financial news RSS feed.",
        15,
        "OPERATIONAL",
        "HEALTHY",
        "Mint market intelligence, IPO analysis, and policy news",
    ),
    (
        "CNBC-TV18",
        "Indian financial news",
        "RSS",
        "https://www.cnbctv18.com/commonfeeds/v1/cnews/rss/market.xml",
        False,
        "None",
        "Public market updates RSS feed.",
        15,
        "OPERATIONAL",
        "HEALTHY",
        "CNBC-TV18 live market updates and management interviews",
    ),
    (
        "NDTV Profit",
        "Indian financial news",
        "RSS",
        "https://feeds.feedburner.com/ndtvprofit-latest",
        False,
        "None",
        "Public financial feed.",
        15,
        "OPERATIONAL",
        "HEALTHY",
        "NDTV Profit financial feed and market commentary",
    ),
    (
        "Financial Express",
        "Indian financial news",
        "RSS",
        "https://www.financialexpress.com/market/feed/",
        False,
        "None",
        "Public market headlines RSS feed.",
        15,
        "OPERATIONAL",
        "HEALTHY",
        "Financial Express market headlines and economy",
    ),

    # 2. International Financial News
    (
        "Reuters India",
        "International financial news",
        "Official Wire / RSS",
        "https://www.reutersagency.com/feed/?taxonomy=markets&post_type=best",
        False,
        "None",
        "Permitted news agency RSS wire.",
        30,
        "OPERATIONAL",
        "HEALTHY",
        "Reuters global financial and India economic coverage",
    ),
    (
        "Bloomberg",
        "International financial news",
        "Licensed Feed / API",
        "https://feeds.bloomberg.com/markets/news.rss",
        True,
        "Enterprise License",
        "Requires Bloomberg Enterprise Data license. Operates in synthetic / test stub mode without active license.",
        30,
        "PENDING_LICENSE",
        "IDLE",
        "Bloomberg global markets (licensed/simulated)",
    ),

    # 3. Global Market Information
    (
        "GIFT Nifty",
        "Global market information",
        "Licensed Feed / API",
        "https://www.nseix.com/api/gift-nifty-feed",
        True,
        "Exchange Data Vendor Agreement",
        "NSE International Exchange proprietary futures feed. Requires licensed market data distributor credentials.",
        5,
        "PENDING_LICENSE",
        "IDLE",
        "GIFT Nifty futures benchmark early morning indicator",
    ),
    (
        "Investing.com",
        "Global market information",
        "Permitted Feed / RSS",
        "https://www.investing.com/rss/news_25.rss",
        False,
        "None",
        "Global macro indices, commodities, and FX feed.",
        15,
        "OPERATIONAL",
        "HEALTHY",
        "Global indices, crude oil, US dollar, and commodities cues",
    ),
    (
        "Yahoo Finance",
        "Global market information",
        "Public API / RSS",
        "https://finance.yahoo.com/news/rssindex",
        False,
        "None",
        "International benchmarks and US market headlines.",
        10,
        "OPERATIONAL",
        "HEALTHY",
        "US index benchmarks (S&P 500, Nasdaq, Dow) and tech cues",
    ),
    (
        "CNBC US Markets",
        "Global market information",
        "RSS",
        "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=15839069",
        False,
        "None",
        "Wall Street, US Treasury yields, and FOMC cues.",
        15,
        "OPERATIONAL",
        "HEALTHY",
        "Wall Street closing cues, US yields, and Federal Reserve updates",
    ),

    # 4. Additional Sources
    (
        "Google News RSS",
        "Additional sources",
        "Aggregator RSS",
        "https://news.google.com/rss/search?q=NSE+BSE+Indian+Stock+Market&hl=en-IN&gl=IN&ceid=IN:en",
        False,
        "None",
        "Real-time discovery aggregator and fallback.",
        10,
        "OPERATIONAL",
        "HEALTHY",
        "Aggregated real-time market headlines and breaking stories",
    ),
    (
        "NSE Announcements and Circulars",
        "Additional sources",
        "Official Exchange API",
        "https://www.nseindia.com/api/circulars",
        False,
        "Session Cookie / Public API",
        "Official exchange regulatory notices, trading holidays, and lot size revisions.",
        30,
        "OPERATIONAL",
        "HEALTHY",
        "NSE official regulatory announcements, circulars, and trading advisories",
    ),
    (
        "BSE Corporate Announcements",
        "Additional sources",
        "Official Exchange API",
        "https://api.bseindia.com/BseIndiaAPI/api/AnnSubCategoryGetData/w",
        False,
        "Public API",
        "Official BSE corporate action filings, board meeting outcomes, and quarterly reports.",
        30,
        "OPERATIONAL",
        "HEALTHY",
        "BSE corporate announcement filings and disclosures",
    ),
    (
        "Company Filings and IR Releases",
        "Additional sources",
        "Official Disclosure API",
        "https://www.nseindia.com/api/corporate-announcements",
        False,
        "Public Disclosure API",
        "Quarterly investor presentations, earnings transcripts, and financial disclosures.",
        60,
        "OPERATIONAL",
        "HEALTHY",
        "Corporate earnings filings and investor relations disclosures",
    ),
    (
        "NSE FII/DII Data",
        "Additional sources",
        "Official Exchange Feed",
        "https://www.nseindia.com/api/fiidiiTradeReact",
        False,
        "Public API",
        "Official end-of-day institutional gross purchase and sale figures.",
        60,
        "OPERATIONAL",
        "HEALTHY",
        "Official daily FII and DII net cash market investment numbers",
    ),
    (
        "Trendlyne",
        "Additional sources",
        "Licensed API",
        "https://api.trendlyne.com/v1/market-data/",
        True,
        "API Key / Subscription",
        "Institutional holdings, FII activity, and DII delivery percentage screeners. Requires Trendlyne Pro subscription.",
        120,
        "AUTH_REQUIRED",
        "IDLE",
        "Institutional delivery percentages and corporate screeners",
    ),
    (
        "Screener.in",
        "Additional sources",
        "Permitted Export",
        "https://www.screener.in/api/company/",
        True,
        "User Account / Export",
        "Fundamental historical ratios, balance sheet statements, and annual reports. Requires permitted user session.",
        180,
        "AUTH_REQUIRED",
        "IDLE",
        "Fundamental financial metrics, quarterly ratios, and annual results",
    ),
]


class IntelligenceService:
    """Service to handle the Source Registry of Market Intelligence Hub."""

    @staticmethod
    def seed_sources_if_empty(db: Session) -> None:
        """Seeds or refreshes default permitted news and financial sources."""
        try:
            # Clean up old legacy names if they exist alongside new names
            legacy_map = {"Livemint": "Mint / Livemint", "Reuters": "Reuters India"}
            for old_name, new_name in legacy_map.items():
                old_src = db.query(IntelligenceSource).filter(IntelligenceSource.source_name == old_name).first()
                new_src = db.query(IntelligenceSource).filter(IntelligenceSource.source_name == new_name).first()
                if old_src and new_src:
                    db.delete(old_src)
                elif old_src and not new_src:
                    old_src.source_name = new_name
            db.commit()

            for item in SOURCES_CATALOG:
                name, cat, method, url, auth_req, auth_type, lic_notes, interval, op_status, health, notes = item
                existing = db.query(IntelligenceSource).filter(IntelligenceSource.source_name == name).first()
                if not existing:
                    src = IntelligenceSource(
                        source_name=name,
                        category=cat,
                        access_method=method,
                        endpoint_or_feed_url=url,
                        is_enabled=True,
                        auth_required=auth_req,
                        auth_type=auth_type,
                        license_notes=lic_notes,
                        sync_interval_minutes=interval,
                        operational_status=op_status,
                        health_status=health,
                        notes=notes,
                        reliability_score=0.95,
                    )
                    db.add(src)
                else:
                    # Update fields if changed
                    existing.category = cat
                    existing.access_method = method
                    existing.endpoint_or_feed_url = url
                    existing.auth_required = auth_req
                    existing.auth_type = auth_type
                    existing.license_notes = lic_notes
                    existing.sync_interval_minutes = interval
                    existing.operational_status = op_status
                    if not existing.health_status:
                        existing.health_status = health
            db.commit()
            app_logger.info("Successfully registered/updated {} intelligence sources.", len(SOURCES_CATALOG))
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
        operational_count = sum(1 for s in sources if s.operational_status == "OPERATIONAL")

        return SourceRegistryResponse(
            total_sources=len(sources),
            enabled_sources=enabled_count,
            operational_sources=operational_count,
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
