"""
ORM models for News Articles and Market Events.
Tracks ingested news, normalized sentiment, entity tagging, and event classifications.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float, Text, Index
from backend.app.core.database import Base


class NewsArticle(Base):
    """Normalized financial news article with sentiment and entity tagging."""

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

    # Entity & Event Tagging
    primary_entity = Column(String(50), nullable=True, index=True)  # e.g., NIFTY, RELIANCE, RBI
    tagged_entities = Column(Text, nullable=True)  # JSON-encoded list of symbols e.g. '["NIFTY", "RELIANCE"]'
    event_category = Column(String(50), nullable=True, index=True)  # EARNINGS, MACRO, REGULATORY, CORPORATE_ACTION, etc.

    # Provenance and Simulation Metadata
    is_simulated = Column(Boolean, default=False, nullable=False)
    raw_metadata = Column(Text, nullable=True)  # JSON payload of raw feed entry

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
    )


class MarketEvent(Base):
    """High-conviction structured financial or macroeconomic market event."""

    __tablename__ = "market_events"

    id = Column(Integer, primary_key=True, index=True)
    event_id = Column(String(100), unique=True, nullable=False, index=True)
    event_type = Column(String(50), nullable=False, index=True)  # EARNINGS_RELEASE, RBI_POLICY, SEBI_CIRCULAR, etc.
    headline = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    impact_level = Column(String(20), default="MODERATE", nullable=False, index=True)  # CRITICAL, HIGH, MODERATE, LOW
    sentiment = Column(String(20), default="NEUTRAL", nullable=False)  # BULLISH, BEARISH, NEUTRAL
    affected_tickers = Column(Text, nullable=True)  # JSON-encoded list of symbols
    event_timestamp = Column(DateTime, nullable=False, index=True)
    source = Column(String(100), nullable=True)

    # Provenance
    is_simulated = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        Index("ix_market_events_type_time", "event_type", "event_timestamp"),
    )
