"""
ORM models for News Articles, Market Events, and Source Ingestion Sync Logs.
Tracks ingested news, normalized sentiment, entity tagging, event deduplication,
impact horizons, and operational telemetry.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float, Text, Index, ForeignKey
from backend.app.core.database import Base


class NewsArticle(Base):
    """Normalized financial news article with sentiment, entity tagging, and event grouping."""

    __tablename__ = "news_articles"

    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(String(100), unique=True, nullable=False, index=True)  # Hash of canonical URL or title+time
    title = Column(String(500), nullable=False, index=True)
    source_name = Column(String(100), nullable=False, index=True)
    source_category = Column(String(50), nullable=False, index=True)
    url = Column(String(1000), nullable=True)
    published_at = Column(DateTime, nullable=False, index=True)
    summary = Column(Text, nullable=True)
    content = Column(Text, nullable=True)
    author = Column(String(100), nullable=True)

    # Sentiment Analytics
    sentiment_score = Column(Float, default=0.0, nullable=False)  # -1.0 (Bearish) to +1.0 (Bullish)
    sentiment_label = Column(String(20), default="NEUTRAL", nullable=False, index=True)  # BULLISH, BEARISH, NEUTRAL
    confidence = Column(Float, default=0.5, nullable=False)  # 0.0 to 1.0
    impact_rating = Column(String(20), default="MEDIUM", nullable=False, index=True)  # HIGH, MEDIUM, LOW
    sentiment_reasoning = Column(Text, nullable=True)  # Specific breakdown of drivers
    is_mixed_sentiment = Column(Boolean, default=False, nullable=False)

    # Entity & Event Tagging
    primary_entity = Column(String(50), nullable=True, index=True)  # e.g., NIFTY, RELIANCE, RBI
    tagged_entities = Column(Text, nullable=True)  # JSON-encoded list of symbols e.g. '["NIFTY", "RELIANCE"]'
    event_category = Column(String(50), nullable=True, index=True)  # EARNINGS, MACRO, REGULATORY, CORPORATE_ACTION, etc.

    # Impact Horizon & Importance Scoring
    importance_score = Column(Float, default=5.0, nullable=False)  # 1.0 to 10.0 scale
    impact_horizon = Column(String(30), default="IMMEDIATE_INTRADAY", nullable=False)  # IMMEDIATE_INTRADAY, SHORT_TERM_DAYS, STRUCTURAL_WEEKS
    impact_explanation = Column(Text, nullable=True)

    # Cross-Publisher Event Grouping (Deduplication)
    event_group_id = Column(String(100), nullable=True, index=True)  # Shared cluster ID for cross-publisher coverage
    event_group_title = Column(String(500), nullable=True)
    group_confidence = Column(Float, nullable=True)
    group_reasons = Column(Text, nullable=True)

    # Provenance and AI Processing Metadata
    is_simulated = Column(Boolean, default=False, nullable=False)
    raw_metadata = Column(Text, nullable=True)  # JSON payload of raw feed entry
    ai_processed = Column(Boolean, default=False, nullable=False)
    ai_provider = Column(String(50), nullable=True)
    ai_model = Column(String(50), nullable=True)
    ai_processed_at = Column(DateTime, nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    __table_args__ = (
        Index("ix_news_articles_source_pub", "source_name", "published_at"),
        Index("ix_news_articles_sentiment_impact", "sentiment_label", "impact_rating"),
        Index("ix_news_articles_group_id", "event_group_id"),
    )


class MarketEvent(Base):
    """High-conviction structured financial or macroeconomic market event."""

    __tablename__ = "market_events"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String(100), unique=True, nullable=False, index=True)
    event_type = Column(String(50), nullable=False, index=True)  # EARNINGS_RELEASE, RBI_POLICY, SEBI_CIRCULAR, etc.
    event_nature = Column(String(30), default="SCHEDULED", nullable=False)  # SCHEDULED vs UNEXPECTED
    headline = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    impact_level = Column(String(20), default="MODERATE", nullable=False, index=True)  # CRITICAL, HIGH, MODERATE, LOW
    sentiment = Column(String(20), default="NEUTRAL", nullable=False)  # BULLISH, BEARISH, NEUTRAL
    affected_tickers = Column(Text, nullable=True)  # JSON-encoded list of symbols
    event_timestamp = Column(DateTime, nullable=False, index=True)
    source = Column(String(100), nullable=True)

    # Event Methodology Fields
    importance_score = Column(Float, default=5.0, nullable=False)  # 1.0 to 10.0
    impact_horizon = Column(String(30), default="SHORT_TERM_DAYS", nullable=False)
    confidence = Column(Float, default=0.8, nullable=False)
    explanation = Column(Text, nullable=True)

    # Provenance
    is_simulated = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_market_events_type_time", "event_type", "event_timestamp"),
    )


class SourceSyncLog(Base):
    """Audit log of individual intelligence source synchronization attempts."""

    __tablename__ = "source_sync_logs"

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("intelligence_sources.id", ondelete="SET NULL"), nullable=True, index=True)
    source_name = Column(String(100), nullable=False, index=True)
    sync_timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    status = Column(String(30), nullable=False)  # SUCCESS, PARTIAL, ERROR, SKIPPED, AUTH_REQUIRED, LICENSE_REQUIRED
    http_status = Column(Integer, nullable=True)
    articles_fetched = Column(Integer, default=0, nullable=False)
    articles_ingested = Column(Integer, default=0, nullable=False)
    duration_ms = Column(Float, nullable=True)
    error_message = Column(Text, nullable=True)
    endpoint_url = Column(String(500), nullable=True)

    __table_args__ = (
        Index("ix_source_sync_logs_src_time", "source_name", "sync_timestamp"),
    )
