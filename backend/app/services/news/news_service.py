"""
Master News Intelligence Orchestrator Service.
Coordinates RSS and official API ingestion, deduplication, sentiment analysis,
persistence, Market Sentiment Index generation, and Module 9 telemetry updates.
"""

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import func, desc

from backend.app.models.intelligence import IntelligenceSource
from backend.app.models.news import NewsArticle, MarketEvent
from backend.app.models.system import ModuleStatus
from backend.app.services.news.provider_base import NewsItem
from backend.app.services.news.rss_provider import RSSNewsProvider
from backend.app.services.news.fixtures import SAMPLE_NEWS_FIXTURES
from backend.app.services.news.sentiment_service import SentimentService
from backend.app.schemas.news import (
    NewsArticleSchema,
    NewsArticleListResponse,
    MarketEventSchema,
    EventListResponse,
    TickerSentimentItem,
    CategorySentimentItem,
    MarketSentimentSummaryResponse,
    NewsSyncResponse,
)
from backend.app.core.logging import app_logger


def compute_article_id(item: NewsItem) -> str:
    """Generates a stable, canonical SHA256 identifier for duplicate detection."""
    seed = (item.url or item.guid or f"{item.title}:{item.published_at.date()}").strip()
    return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:24]


class NewsService:
    """Orchestrates news ingestion, sentiment aggregation, and market events."""

    @classmethod
    def _update_module_status(cls, db: Session, details: str = "Active news intelligence") -> None:
        """Sets Module 9 (News intelligence) status to operational."""
        mod9 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 9).first()
        if mod9:
            mod9.status = "operational"
            mod9.last_heartbeat = datetime.now(timezone.utc)
            mod9.details = details
            db.commit()

    @classmethod
    def ingest_news_items(cls, db: Session, items: List[NewsItem]) -> int:
        """
        Processes and persists a list of NewsItems with sentiment scoring,
        entity extraction, and duplicate rejection.
        """
        ingested_count = 0
        for item in items:
            article_id = compute_article_id(item)
            exists = db.query(NewsArticle).filter(NewsArticle.article_id == article_id).first()
            if exists:
                continue

            # Analyze sentiment and tag entities
            analysis = SentimentService.analyze_text(item.title, item.summary)

            article = NewsArticle(
                article_id=article_id,
                title=item.title,
                source_name=item.source_name,
                source_category=item.source_category,
                url=item.url,
                published_at=item.published_at,
                summary=item.summary,
                content=item.content,
                author=item.author,
                sentiment_score=analysis["sentiment_score"],
                sentiment_label=analysis["sentiment_label"],
                confidence=analysis["confidence"],
                impact_rating=analysis["impact_rating"],
                primary_entity=analysis["primary_entity"],
                tagged_entities=json.dumps(analysis["tagged_entities"]),
                event_category=analysis["event_category"],
                is_simulated=item.is_simulated,
                raw_metadata=json.dumps(item.raw_data or {}),
            )
            db.add(article)
            ingested_count += 1

            # If high impact or notable event, record in market_events
            if analysis["impact_rating"] == "HIGH" or analysis["event_category"] in ("MACRO", "REGULATORY"):
                evt_id = f"EVT_{article_id[:16]}"
                evt_exists = db.query(MarketEvent).filter(MarketEvent.event_id == evt_id).first()
                if not evt_exists:
                    market_evt = MarketEvent(
                        event_id=evt_id,
                        event_type=f"{analysis['event_category']}_EVENT",
                        headline=item.title,
                        description=item.summary,
                        impact_level="HIGH" if analysis["impact_rating"] == "HIGH" else "MODERATE",
                        sentiment=analysis["sentiment_label"],
                        affected_tickers=json.dumps(analysis["tagged_entities"]),
                        event_timestamp=item.published_at,
                        source=item.source_name,
                        is_simulated=item.is_simulated,
                    )
                    db.add(market_evt)

        db.commit()
        if ingested_count > 0:
            cls._update_module_status(db, f"Ingested {ingested_count} articles across feeds")
        return ingested_count

    @classmethod
    def seed_sample_news_if_empty(cls, db: Session) -> None:
        """Seeds curated financial news fixtures if news database is empty."""
        try:
            count = db.query(NewsArticle).count()
            if count == 0:
                app_logger.info("Seeding realistic sample news fixtures into database...")
                ingested = cls.ingest_news_items(db, SAMPLE_NEWS_FIXTURES)
                app_logger.info("Successfully seeded {} sample news articles.", ingested)
        except Exception as exc:
            app_logger.error("Error seeding news fixtures: {}", exc)
            db.rollback()

    @classmethod
    def sync_source(cls, db: Session, source_id: int) -> Tuple[int, Optional[str]]:
        """Syncs an individual intelligence source by ID."""
        src = db.query(IntelligenceSource).filter(IntelligenceSource.id == source_id).first()
        if not src:
            return 0, f"Source ID {source_id} not found"

        if not src.is_enabled:
            return 0, f"Source '{src.source_name}' is disabled"

        if src.access_method != "RSS" or not src.endpoint_or_feed_url:
            # Non-RSS sources (e.g. licensed feeds) record heartbeat without external request
            src.last_sync_attempt = datetime.now(timezone.utc)
            src.last_successful_sync = datetime.now(timezone.utc)
            src.health_status = "IDLE" if src.operational_status != "OPERATIONAL" else "HEALTHY"
            db.commit()
            return 0, None

        provider = RSSNewsProvider(
            source_name=src.source_name,
            category=src.category,
            feed_url=src.endpoint_or_feed_url,
        )

        src.last_sync_attempt = datetime.now(timezone.utc)
        items = provider.fetch_news(limit=25)

        if items:
            new_count = cls.ingest_news_items(db, items)
            src.articles_count = (src.articles_count or 0) + new_count
            src.last_successful_sync = datetime.now(timezone.utc)
            src.health_status = "HEALTHY"
            src.last_error_message = None
            db.commit()
            return new_count, None
        else:
            # Check health
            health = provider.health_check()
            src.health_status = health["status"]
            src.last_error_message = health["error"]
            if health["status"] == "ERROR":
                src.error_count = (src.error_count or 0) + 1
            db.commit()
            return 0, health["error"]

    @classmethod
    def sync_all_enabled_sources(cls, db: Session, fallback_to_fixtures_if_offline: bool = True) -> NewsSyncResponse:
        """
        Polls all enabled RSS intelligence feeds.
        If environment is offline/sandboxed, populates sample fixtures to maintain testability.
        """
        sources = db.query(IntelligenceSource).filter(IntelligenceSource.is_enabled == True).all()
        total_new = 0
        errors = []
        synced_count = 0

        for src in sources:
            if src.access_method == "RSS" and src.endpoint_or_feed_url:
                synced_count += 1
                new_items, err = cls.sync_source(db, src.id)
                total_new += new_items
                if err:
                    errors.append(f"{src.source_name}: {err}")

        # If zero articles were ingested (e.g. offline sandbox), seed fixtures as fallback
        if total_new == 0 and fallback_to_fixtures_if_offline:
            seeded = cls.ingest_news_items(db, SAMPLE_NEWS_FIXTURES)
            total_new += seeded

        total_in_db = db.query(NewsArticle).count()
        cls._update_module_status(db, f"Active news intelligence | Total articles: {total_in_db}")

        return NewsSyncResponse(
            status="SUCCESS" if not errors or total_new > 0 else "PARTIAL",
            sources_synced=synced_count,
            new_articles_ingested=total_new,
            total_articles_in_db=total_in_db,
            errors=errors,
            timestamp=datetime.now(timezone.utc),
        )

    @classmethod
    def get_articles(
        cls,
        db: Session,
        page: int = 1,
        page_size: int = 20,
        source_name: Optional[str] = None,
        category: Optional[str] = None,
        ticker: Optional[str] = None,
        sentiment_label: Optional[str] = None,
        impact_rating: Optional[str] = None,
        min_sentiment: Optional[float] = None,
        start_date: Optional[datetime] = None,
        end_date: Optional[datetime] = None,
    ) -> NewsArticleListResponse:
        """Retrieves paginated news articles matching filter criteria."""
        query = db.query(NewsArticle)

        if source_name:
            query = query.filter(NewsArticle.source_name == source_name)
        if category:
            query = query.filter(NewsArticle.source_category == category)
        if ticker:
            ticker_upper = ticker.upper()
            query = query.filter(
                (NewsArticle.primary_entity == ticker_upper) | (NewsArticle.tagged_entities.like(f"%{ticker_upper}%"))
            )
        if sentiment_label:
            query = query.filter(NewsArticle.sentiment_label == sentiment_label.upper())
        if impact_rating:
            query = query.filter(NewsArticle.impact_rating == impact_rating.upper())
        if min_sentiment is not None:
            query = query.filter(NewsArticle.sentiment_score >= min_sentiment)
        if start_date:
            query = query.filter(NewsArticle.published_at >= start_date)
        if end_date:
            query = query.filter(NewsArticle.published_at <= end_date)

        total = query.count()
        articles = (
            query.order_by(desc(NewsArticle.published_at))
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        has_simulated = any(a.is_simulated for a in articles)

        cls._update_module_status(db, f"Query returned {len(articles)} articles")

        return NewsArticleListResponse(
            total_articles=total,
            page=page,
            page_size=page_size,
            articles=[NewsArticleSchema.model_validate(a) for a in articles],
            is_simulated=has_simulated,
            label="SIMULATED TEST FIXTURE — NOT LIVE PUBLISHER FEED" if has_simulated else "REAL PUBLISHED FINANCIAL NEWS",
            timestamp=datetime.now(timezone.utc),
        )

    @classmethod
    def get_article_by_id(cls, db: Session, article_id: str) -> Optional[NewsArticleSchema]:
        """Finds article by its canonical hash ID."""
        art = db.query(NewsArticle).filter(NewsArticle.article_id == article_id).first()
        return NewsArticleSchema.model_validate(art) if art else None

    @classmethod
    def get_market_sentiment_summary(
        cls, db: Session, time_window_hours: int = 24
    ) -> MarketSentimentSummaryResponse:
        """
        Calculates composite Market Sentiment Index (-100 to +100),
        breakdown by ticker and source category, and AI executive synthesis.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(hours=time_window_hours)
        articles = db.query(NewsArticle).filter(NewsArticle.published_at >= cutoff).all()

        if not articles:
            # Fall back to all articles if none within strict cutoff
            articles = db.query(NewsArticle).order_by(desc(NewsArticle.published_at)).limit(50).all()

        total = len(articles)
        if total == 0:
            return MarketSentimentSummaryResponse(
                time_window_hours=time_window_hours,
                total_articles_analyzed=0,
                market_sentiment_index=0.0,
                sentiment_verdict="NEUTRAL",
                bullish_pct=0.0,
                bearish_pct=0.0,
                neutral_pct=100.0,
                high_impact_news_count=0,
                top_bullish_tickers=[],
                top_bearish_tickers=[],
                category_breakdown=[],
                recent_events_count=0,
                timestamp=datetime.now(timezone.utc),
            )

        bullish_cnt = sum(1 for a in articles if a.sentiment_label == "BULLISH")
        bearish_cnt = sum(1 for a in articles if a.sentiment_label == "BEARISH")
        neutral_cnt = sum(1 for a in articles if a.sentiment_label == "NEUTRAL")
        high_impact_cnt = sum(1 for a in articles if a.impact_rating == "HIGH")

        bull_pct = round((bullish_cnt / total) * 100.0, 1)
        bear_pct = round((bearish_cnt / total) * 100.0, 1)
        neut_pct = round((neutral_cnt / total) * 100.0, 1)

        # Composite Market Sentiment Index (-100.0 to +100.0)
        # Weighted by sentiment score and confidence
        weighted_sum = sum(a.sentiment_score * a.confidence for a in articles)
        confidence_sum = sum(a.confidence for a in articles) or 1.0
        avg_score = weighted_sum / confidence_sum
        sentiment_index = round(avg_score * 100.0, 1)

        if sentiment_index >= 15.0:
            verdict = "BULLISH"
        elif sentiment_index <= -15.0:
            verdict = "BEARISH"
        else:
            verdict = "NEUTRAL"

        # Ticker Sentiment Aggregation
        ticker_map: Dict[str, List[NewsArticle]] = {}
        for a in articles:
            if a.tagged_entities:
                try:
                    ents = json.loads(a.tagged_entities)
                    for e in ents:
                        ticker_map.setdefault(e, []).append(a)
                except Exception:
                    pass

        ticker_items: List[TickerSentimentItem] = []
        for sym, t_arts in ticker_map.items():
            t_total = len(t_arts)
            t_bull = sum(1 for x in t_arts if x.sentiment_label == "BULLISH")
            t_bear = sum(1 for x in t_arts if x.sentiment_label == "BEARISH")
            t_neut = sum(1 for x in t_arts if x.sentiment_label == "NEUTRAL")
            t_avg = round(sum(x.sentiment_score for x in t_arts) / t_total, 2)
            t_label = "BULLISH" if t_avg >= 0.15 else ("BEARISH" if t_avg <= -0.15 else "NEUTRAL")
            ticker_items.append(
                TickerSentimentItem(
                    ticker=sym,
                    mention_count=t_total,
                    avg_sentiment_score=t_avg,
                    sentiment_label=t_label,
                    bullish_articles=t_bull,
                    bearish_articles=t_bear,
                    neutral_articles=t_neut,
                )
            )

        # Sort tickers
        top_bullish = sorted([t for t in ticker_items if t.avg_sentiment_score > 0], key=lambda x: -x.avg_sentiment_score)[:5]
        top_bearish = sorted([t for t in ticker_items if t.avg_sentiment_score < 0], key=lambda x: x.avg_sentiment_score)[:5]

        # Category Breakdown
        cat_map: Dict[str, List[NewsArticle]] = {}
        for a in articles:
            cat_map.setdefault(a.source_category, []).append(a)

        cat_items: List[CategorySentimentItem] = []
        for cat, c_arts in cat_map.items():
            c_tot = len(c_arts)
            c_bull = round(sum(1 for x in c_arts if x.sentiment_label == "BULLISH") / c_tot * 100.0, 1)
            c_bear = round(sum(1 for x in c_arts if x.sentiment_label == "BEARISH") / c_tot * 100.0, 1)
            c_neut = round(sum(1 for x in c_arts if x.sentiment_label == "NEUTRAL") / c_tot * 100.0, 1)
            c_avg = round(sum(x.sentiment_score for x in c_arts) / c_tot, 2)
            cat_items.append(
                CategorySentimentItem(
                    category=cat,
                    article_count=c_tot,
                    avg_sentiment_score=c_avg,
                    bullish_pct=c_bull,
                    bearish_pct=c_bear,
                    neutral_pct=c_neut,
                )
            )

        events_count = db.query(MarketEvent).count()

        # Claude AI synthesis if configured
        headlines = [a.title for a in articles[:10]]
        ai_summary = SentimentService.synthesize_with_claude_ai(headlines)

        cls._update_module_status(db, f"Sentiment Index: {sentiment_index:+.1f} ({verdict})")

        return MarketSentimentSummaryResponse(
            time_window_hours=time_window_hours,
            total_articles_analyzed=total,
            market_sentiment_index=sentiment_index,
            sentiment_verdict=verdict,
            bullish_pct=bull_pct,
            bearish_pct=bear_pct,
            neutral_pct=neut_pct,
            high_impact_news_count=high_impact_cnt,
            top_bullish_tickers=top_bullish,
            top_bearish_tickers=top_bearish,
            category_breakdown=cat_items,
            recent_events_count=events_count,
            ai_summary=ai_summary,
            is_simulated=any(a.is_simulated for a in articles),
            timestamp=datetime.now(timezone.utc),
        )

    @classmethod
    def get_events(cls, db: Session, limit: int = 20) -> EventListResponse:
        """Retrieves high-conviction corporate and macroeconomic events."""
        events = db.query(MarketEvent).order_by(desc(MarketEvent.event_timestamp)).limit(limit).all()
        cls._update_module_status(db, f"Retrieved {len(events)} market events")
        return EventListResponse(
            total_events=len(events),
            events=[MarketEventSchema.model_validate(e) for e in events],
            timestamp=datetime.now(timezone.utc),
        )
