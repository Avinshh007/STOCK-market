"""
Market Intelligence Hub source registry ORM model.
Tracks all permitted news, financial, and official data integrations.
"""

from datetime import datetime, timezone
from sqlalchemy import Column, Integer, String, Boolean, DateTime, Float, Text
from backend.app.core.database import Base


class IntelligenceSource(Base):
    """
    Registry of all news and financial data sources.
    Enforces configurable enabled/disabled status, access method,
    sync intervals, and reliability tracking without violating access controls.
    """

    __tablename__ = "intelligence_sources"

    id = Column(Integer, primary_key=True, index=True)
    source_name = Column(String(100), unique=True, nullable=False, index=True)
    category = Column(
        String(50), nullable=False
    )  # Indian News, International News, Global Market, Official/Research, Aggregator
    access_method = Column(
        String(50), nullable=False
    )  # RSS, Official API, Licensed Feed, Manual/Configured
    endpoint_or_feed_url = Column(String(500), nullable=True)
    is_enabled = Column(Boolean, default=True, nullable=False)
    sync_interval_minutes = Column(Integer, default=15, nullable=False)
    last_successful_sync = Column(DateTime, nullable=True)
    last_sync_attempt = Column(DateTime, nullable=True)
    last_error_message = Column(Text, nullable=True)
    error_count = Column(Integer, default=0, nullable=False)
    reliability_score = Column(Float, default=1.0, nullable=False)  # 0.0 to 1.0
    notes = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
