"""
News Intelligence & Financial Sentiment REST endpoints.
Provides financial news ingestion, sentiment analysis, entity extraction,
Market News Sentiment Index, cross-publisher event grouping, impact horizon analysis,
and system operational telemetry.
"""

from typing import Optional
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query, Path, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.exceptions import ResourceNotFoundError, ValidationError
from backend.app.services.intelligence_service import IntelligenceService
from backend.app.services.news.news_service import NewsService
from backend.app.schemas.intelligence import SourceRegistryResponse, SourceToggleRequest, IntelligenceSourceSchema
from backend.app.schemas.news import (
    NewsArticleSchema,
    NewsArticleListResponse,
    MarketEventSchema,
    EventListResponse,
    MarketSentimentSummaryResponse,
    NewsSyncResponse,
    NewsSystemStatusResponse,
    EntityIntelligenceResponse,
    ImpactAnalysisResponse,
    NewsDigestResponse,
    SyncLogsResponse,
)

router = APIRouter(prefix="/news", tags=["News Intelligence & Sentiment Analysis"])


@router.get(
    "/status",
    response_model=NewsSystemStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="News Intelligence System Status",
    description="Returns detailed health, connectivity verification, HTTP status codes, and licensing classification across all 20 sources.",
)
def get_news_system_status(
    db: Session = Depends(get_db),
) -> NewsSystemStatusResponse:
    return NewsService.get_news_status(db=db)


@router.get(
    "/sources",
    response_model=SourceRegistryResponse,
    status_code=status.HTTP_200_OK,
    summary="List Registered Intelligence Sources",
    description="Returns all Indian, International, Global, and Official financial news sources with operational status.",
)
def list_news_sources(
    category: Optional[str] = Query(None, description="Filter by category (Indian financial news, International financial news, etc.)"),
    db: Session = Depends(get_db),
) -> SourceRegistryResponse:
    return IntelligenceService.get_sources(db=db, category=category)


@router.post(
    "/sources/{source_id}/toggle",
    response_model=IntelligenceSourceSchema,
    status_code=status.HTTP_200_OK,
    summary="Toggle News Source State",
    description="Enables or disables an intelligence source.",
)
def toggle_news_source(
    source_id: int = Path(..., description="ID of source to toggle"),
    request: SourceToggleRequest = ...,
    db: Session = Depends(get_db),
) -> IntelligenceSourceSchema:
    updated = IntelligenceService.toggle_source(db=db, source_id=source_id, is_enabled=request.is_enabled)
    if not updated:
        raise ResourceNotFoundError(f"Intelligence source with ID {source_id} not found.")
    return updated


@router.post(
    "/sync",
    response_model=NewsSyncResponse,
    status_code=status.HTTP_200_OK,
    summary="Trigger News Feed Ingestion Sync",
    description="Polls enabled RSS and official sources, deduplicating articles and calculating sentiment scores.",
)
def sync_news_feeds(
    source_id: Optional[int] = Query(None, description="Optional specific source ID to sync; omit to sync all enabled"),
    db: Session = Depends(get_db),
) -> NewsSyncResponse:
    if source_id:
        count, err = NewsService.sync_source(db=db, source_id=source_id)
        total = NewsService.get_articles(db=db, page_size=1).total_articles
        return NewsSyncResponse(
            status="SUCCESS" if not err else "PARTIAL",
            sources_synced=1,
            new_articles_ingested=count,
            total_articles_in_db=total,
            errors=[err] if err else [],
            timestamp=datetime.now(timezone.utc),
        )
    return NewsService.sync_all_enabled_sources(db=db)


@router.get(
    "/articles",
    response_model=NewsArticleListResponse,
    status_code=status.HTTP_200_OK,
    summary="Query News Articles",
    description="Returns paginated financial news articles with sentiment labels, impact ratings, and ticker tags.",
)
def get_news_articles(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    source_name: Optional[str] = Query(None, description="Filter by publisher/source name"),
    category: Optional[str] = Query(None, description="Filter by news category"),
    ticker: Optional[str] = Query(None, description="Filter by stock symbol / entity (e.g. NIFTY, RELIANCE, TCS)"),
    sentiment_label: Optional[str] = Query(None, description="BULLISH, BEARISH, or NEUTRAL"),
    impact_rating: Optional[str] = Query(None, description="HIGH, MEDIUM, or LOW"),
    min_sentiment: Optional[float] = Query(None, ge=-1.0, le=1.0, description="Minimum sentiment score threshold"),
    db: Session = Depends(get_db),
) -> NewsArticleListResponse:
    return NewsService.get_articles(
        db=db,
        page=page,
        page_size=page_size,
        source_name=source_name,
        category=category,
        ticker=ticker,
        sentiment_label=sentiment_label,
        impact_rating=impact_rating,
        min_sentiment=min_sentiment,
    )


@router.get(
    "/entities",
    response_model=EntityIntelligenceResponse,
    status_code=status.HTTP_200_OK,
    summary="Entity Intelligence and Sentiment Aggregation",
    description="Returns aggregated sentiment, mention counts, and latest headlines for all detected market symbols and indices.",
)
def get_entities_intelligence(
    db: Session = Depends(get_db),
) -> EntityIntelligenceResponse:
    return NewsService.get_entities(db=db)


@router.get(
    "/impact",
    response_model=ImpactAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="News Impact Horizon Analysis",
    description="Segments news articles by transmission duration: Immediate Intraday, Short-Term Days, and Structural Weeks.",
)
def get_impact_analysis(
    time_window_hours: int = Query(48, ge=1, le=168, description="Analysis window in hours"),
    db: Session = Depends(get_db),
) -> ImpactAnalysisResponse:
    return NewsService.get_impact_analysis(db=db, time_window_hours=time_window_hours)


@router.get(
    "/digest",
    response_model=NewsDigestResponse,
    status_code=status.HTTP_200_OK,
    summary="Executive News Digest",
    description="Generates executive briefing with sentiment index, breaking stories, cross-publisher event groups, and AI synthesis.",
)
def get_news_digest(
    time_window_hours: int = Query(24, ge=1, le=168, description="Digest window in hours"),
    db: Session = Depends(get_db),
) -> NewsDigestResponse:
    return NewsService.get_news_digest(db=db, time_window_hours=time_window_hours)


@router.get(
    "/sync-logs",
    response_model=SyncLogsResponse,
    status_code=status.HTTP_200_OK,
    summary="Feed Synchronization Audit Logs",
    description="Returns paginated audit trail of intelligence feed sync runs including latency and HTTP status codes.",
)
def get_sync_logs(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: Session = Depends(get_db),
) -> SyncLogsResponse:
    return NewsService.get_sync_logs(db=db, page=page, page_size=page_size)


@router.get(
    "/articles/{article_id}",
    response_model=NewsArticleSchema,
    status_code=status.HTTP_200_OK,
    summary="Get Article Details",
    description="Retrieves a single news article by its canonical hash ID.",
)
def get_article_details(
    article_id: str = Path(..., description="Canonical article hash identifier"),
    db: Session = Depends(get_db),
) -> NewsArticleSchema:
    article = NewsService.get_article_by_id(db=db, article_id=article_id)
    if not article:
        raise ResourceNotFoundError(f"Article with ID '{article_id}' not found.")
    return article


@router.get(
    "/sentiment/summary",
    response_model=MarketSentimentSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Market News Sentiment Index",
    description="Aggregates sentiment across recent news into a composite Market Sentiment Index (-100 to +100).",
)
def get_market_sentiment_summary(
    time_window_hours: int = Query(24, ge=1, le=168, description="Analysis window in hours"),
    db: Session = Depends(get_db),
) -> MarketSentimentSummaryResponse:
    return NewsService.get_market_sentiment_summary(db=db, time_window_hours=time_window_hours)


@router.get(
    "/events",
    response_model=EventListResponse,
    status_code=status.HTTP_200_OK,
    summary="Detected Financial & Macro Events",
    description="Returns high-conviction corporate earnings, regulatory, and macroeconomic events.",
)
def get_market_events(
    limit: int = Query(20, ge=1, le=100, description="Maximum number of events"),
    db: Session = Depends(get_db),
) -> EventListResponse:
    return NewsService.get_events(db=db, limit=limit)
