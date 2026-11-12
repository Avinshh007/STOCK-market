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
    sync intervals, operational status, and reliability tracking without violating access controls.
    """

    __tablename__ = "intelligence_sources"

    id = Column(Integer, primary_key=True, index=True)
    source_name = Column(String(100), unique=True, nullable=False, index=True)
    category = Column(
        String(50), nullable=False
    )  # Indian financial news, International financial news, Global market information, Additional sources, Aggregator
    access_method = Column(
        String(50), nullable=False
    )  # RSS, Official API, Licensed Feed, Manual/Configured
    endpoint_or_feed_url = Column(String(500), nullable=True)
    is_enabled = Column(Boolean, default=True, nullable=False)
    auth_required = Column(Boolean, default=False, nullable=False)
    auth_type = Column(String(50), default="None", nullable=False)  # None, API Key, Bearer Token, OAuth2, Exchange License
    license_notes = Column(Text, nullable=True)
    sync_interval_minutes = Column(Integer, default=15, nullable=False)
    last_successful_sync = Column(DateTime, nullable=True)
    last_sync_attempt = Column(DateTime, nullable=True)
    last_error_message = Column(Text, nullable=True)
    error_count = Column(Integer, default=0, nullable=False)
    reliability_score = Column(Float, default=1.0, nullable=False)  # 0.0 to 1.0
    articles_count = Column(Integer, default=0, nullable=False)
    health_status = Column(String(30), default="IDLE", nullable=False)  # HEALTHY, DEGRADED, ERROR, IDLE
    operational_status = Column(String(50), default="DISCONNECTED", nullable=False)  # OPERATIONAL, PENDING_LICENSE, AUTH_REQUIRED, SIMULATED_ACTIVE, DISCONNECTED
    notes = Column(String(255), nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )

    @property
    def source_url(self) -> str:
        """Alias for endpoint_or_feed_url."""
        return self.endpoint_or_feed_url or ""

    @source_url.setter
    def source_url(self, value: str) -> None:
        self.endpoint_or_feed_url = value
