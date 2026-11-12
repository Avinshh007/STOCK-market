"""
Abstract base class and data transfer objects for News Ingestion Providers.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any


@dataclass
class NewsItem:
    """Normalized news item representation before database persistence."""

    title: str
    source_name: str
    source_category: str
    published_at: datetime
    url: Optional[str] = None
    summary: Optional[str] = None
    content: Optional[str] = None
    author: Optional[str] = None
    guid: Optional[str] = None
    is_simulated: bool = False
    raw_data: Optional[Dict[str, Any]] = field(default_factory=dict)


class NewsProvider(ABC):
    """Abstract interface for all news ingestion providers (RSS, Official API, Licensed Feed)."""

    def __init__(self, source_name: str, category: str, feed_url: Optional[str] = None):
        self.source_name = source_name
        self.category = category
        self.feed_url = feed_url

    @abstractmethod
    def fetch_news(self, limit: int = 20) -> List[NewsItem]:
        """Fetches and normalizes news items from the source."""
        pass

    @abstractmethod
    def health_check(self) -> Dict[str, Any]:
        """Verifies endpoint connectivity and operational status."""
        pass
