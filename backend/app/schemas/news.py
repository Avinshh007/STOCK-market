"""
Pydantic schemas for News Intelligence, Sentiment Analysis, and Event Detection.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class NewsArticleSchema(BaseModel):
    """Normalized news article with sentiment & entity extraction."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    article_id: str
    title: str
    source_name: str
    source_category: str
    url: Optional[str] = None
    published_at: datetime
    summary: Optional[str] = None
    content: Optional[str] = None
    author: Optional[str] = None

    # Sentiment & Impact
    sentiment_score: float = Field(..., description="Normalized score from -1.0 (Bearish) to +1.0 (Bullish)")
    sentiment_label: str = Field(..., description="BULLISH, BEARISH, or NEUTRAL")
    confidence: float = Field(..., description="0.0 to 1.0 confidence score")
    impact_rating: str = Field(..., description="HIGH, MEDIUM, or LOW")

    # Entities and Event
    primary_entity: Optional[str] = None
    tagged_entities: Optional[str] = None  # JSON string or list
    event_category: Optional[str] = None

    # Provenance
    is_simulated: bool = False
    created_at: datetime


class NewsArticleListResponse(BaseModel):
    """Paginated list of news articles."""

    total_articles: int
    page: int
    page_size: int
    articles: List[NewsArticleSchema]
    is_simulated: bool = False
    label: str = "REAL & SIMULATED INTELLIGENCE"
    timestamp: datetime


class MarketEventSchema(BaseModel):
    """Detected corporate or macroeconomic event."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    event_id: str
    event_type: str
    headline: str
    description: Optional[str] = None
    impact_level: str
    sentiment: str
    affected_tickers: Optional[str] = None
    event_timestamp: datetime
    source: Optional[str] = None
    is_simulated: bool = False
    created_at: datetime


class EventListResponse(BaseModel):
    """List of high-conviction market events."""

    total_events: int
    events: List[MarketEventSchema]
    timestamp: datetime


class TickerSentimentItem(BaseModel):
    """Aggregate sentiment score for a specific ticker/entity."""

    ticker: str
    mention_count: int
    avg_sentiment_score: float
    sentiment_label: str
    bullish_articles: int
    bearish_articles: int
    neutral_articles: int


class CategorySentimentItem(BaseModel):
    """Sentiment breakdown by source category."""

    category: str
    article_count: int
    avg_sentiment_score: float
    bullish_pct: float
    bearish_pct: float
    neutral_pct: float


class MarketSentimentSummaryResponse(BaseModel):
    """Comprehensive Market News Sentiment Index & Breakdown."""

    time_window_hours: int
    total_articles_analyzed: int
    market_sentiment_index: float = Field(..., description="Overall index from -100 (Extreme Fear/Bearish) to +100 (Extreme Greed/Bullish)")
    sentiment_verdict: str  # BULLISH, BEARISH, NEUTRAL
    bullish_pct: float
    bearish_pct: float
    neutral_pct: float
    high_impact_news_count: int
    top_bullish_tickers: List[TickerSentimentItem]
    top_bearish_tickers: List[TickerSentimentItem]
    category_breakdown: List[CategorySentimentItem]
    recent_events_count: int
    ai_summary: Optional[str] = None  # Claude AI executive synthesis if available
    is_simulated: bool = False
    label: str = "MARKET INTELLIGENCE SENTIMENT AGGREGATION"
    timestamp: datetime


class NewsSyncResponse(BaseModel):
    """Response returned when an ingestion sync is triggered."""

    status: str
    sources_synced: int
    new_articles_ingested: int
    total_articles_in_db: int
    errors: List[str] = []
    timestamp: datetime
