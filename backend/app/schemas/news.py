"""
Pydantic schemas for News Intelligence, Sentiment Analysis, Event Detection,
Source Verification, and Operational Telemetry.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class NewsArticleSchema(BaseModel):
    """Normalized news article with sentiment, entity extraction, impact, and event grouping."""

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
    sentiment_reasoning: Optional[str] = None
    is_mixed_sentiment: bool = False

    # Entities and Event
    primary_entity: Optional[str] = None
    tagged_entities: Optional[str] = None  # JSON string or list
    event_category: Optional[str] = None

    # Methodology & Horizons
    importance_score: float = 5.0
    impact_horizon: str = "IMMEDIATE_INTRADAY"
    impact_explanation: Optional[str] = None

    # Cross-Publisher Event Grouping
    event_group_id: Optional[str] = None
    event_group_title: Optional[str] = None
    group_confidence: Optional[float] = None
    group_reasons: Optional[str] = None

    # AI Processing Metadata
    ai_processed: bool = False
    ai_provider: Optional[str] = None
    ai_model: Optional[str] = None
    ai_processed_at: Optional[datetime] = None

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
    event_nature: str = "SCHEDULED"  # SCHEDULED vs UNEXPECTED
    headline: str
    description: Optional[str] = None
    impact_level: str
    sentiment: str
    affected_tickers: Optional[str] = None
    event_timestamp: datetime
    source: Optional[str] = None
    importance_score: float = 5.0
    impact_horizon: str = "SHORT_TERM_DAYS"
    confidence: float = 0.8
    explanation: Optional[str] = None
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
    market_sentiment_index: float = Field(..., description="Overall index from -100 (Extreme Bearish) to +100 (Extreme Bullish)")
    sentiment_verdict: str  # BULLISH, BEARISH, NEUTRAL
    bullish_pct: float
    bearish_pct: float
    neutral_pct: float
    high_impact_news_count: int
    top_bullish_tickers: List[TickerSentimentItem]
    top_bearish_tickers: List[TickerSentimentItem]
    category_breakdown: List[CategorySentimentItem]
    recent_events_count: int
    ai_summary: Optional[str] = None
    ai_metadata: Optional[Dict[str, Any]] = None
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


# --- Phase 5.1 New Schemas ---

class SourceStatusDetail(BaseModel):
    """Detailed verification record for an individual source."""

    id: int
    source_name: str
    category: str
    access_method: str
    endpoint_url: Optional[str] = None
    is_enabled: bool
    operational_classification: str  # OPERATIONAL, PENDING_LICENSE, AUTH_REQUIRED, TEMPORARILY_UNAVAILABLE, REGISTRY_ONLY
    health_status: str  # HEALTHY, DEGRADED, ERROR, IDLE
    http_status: Optional[int] = None
    auth_required: bool
    auth_type: str
    license_notes: Optional[str] = None
    sync_interval_minutes: int
    last_successful_sync: Optional[datetime] = None
    last_error: Optional[str] = None
    articles_collected: int = 0
    connectivity_verified: bool = False


class NewsSystemStatusResponse(BaseModel):
    """Complete system health and verification audit across all 20 sources."""

    module_number: int = 9
    module_name: str = "News intelligence"
    system_status: str  # operational, degraded, offline
    total_sources: int = 20
    operational_sources_count: int
    pending_license_count: int
    auth_required_count: int
    temporarily_unavailable_count: int
    registry_only_count: int
    sources: List[SourceStatusDetail]
    timestamp: datetime


class EntityIntelligenceItem(BaseModel):
    """Comprehensive entity tracking intelligence."""

    ticker: str
    mention_count: int
    avg_sentiment_score: float
    sentiment_label: str
    bullish_articles: int
    bearish_articles: int
    neutral_articles: int
    recent_headlines: List[str]
    recent_event: Optional[str] = None


class EntityIntelligenceResponse(BaseModel):
    """List of tracked market entities with aggregated sentiment & coverage."""

    total_entities_tracked: int
    entities: List[EntityIntelligenceItem]
    timestamp: datetime


class ImpactAnalysisResponse(BaseModel):
    """News articles and events segmented by impact horizon."""

    immediate_intraday: List[NewsArticleSchema]
    short_term_days: List[NewsArticleSchema]
    structural_weeks: List[NewsArticleSchema]
    total_high_impact: int
    methodology: str = (
        "Impact scoring considers entity market capitalization tier, event category, "
        "and sentiment magnitude. Horizons reflect expected transmission duration."
    )
    timestamp: datetime


class EventGroupSummary(BaseModel):
    """Cross-publisher grouped event cluster."""

    group_id: str
    group_title: str
    article_count: int
    publishers: List[str]
    primary_entity: Optional[str]
    group_confidence: float
    supporting_reasons: str
    earliest_published_at: datetime
    latest_published_at: datetime


class NewsDigestResponse(BaseModel):
    """Executive daily/intraday financial intelligence digest."""

    time_window_hours: int
    generated_at: datetime
    market_sentiment_index: float
    sentiment_verdict: str
    breaking_top_stories: List[NewsArticleSchema]
    high_impact_events: List[MarketEventSchema]
    cross_publisher_event_groups: List[EventGroupSummary]
    entity_leaders: List[TickerSentimentItem]
    ai_synthesis: Optional[str] = None
    ai_metadata: Optional[Dict[str, Any]] = None
    disclaimer: str = "Market Analyzer Intelligence Hub heuristic textual sentiment; not guaranteed directional predictions."


class SourceSyncLogSchema(BaseModel):
    """Audit log item for a single ingestion synchronization run."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    source_name: str
    sync_timestamp: datetime
    status: str
    http_status: Optional[int] = None
    articles_fetched: int
    articles_ingested: int
    duration_ms: Optional[float] = None
    error_message: Optional[str] = None
    endpoint_url: Optional[str] = None


class SyncLogsResponse(BaseModel):
    """Paginated list of feed sync audit logs."""

    total_logs: int
    logs: List[SourceSyncLogSchema]
    timestamp: datetime
