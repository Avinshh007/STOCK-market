"""
Module 9: News Intelligence & Financial Sentiment Factor Evaluator.
Translates Market News Sentiment Index, event groupings, and impact horizon analysis
into a directional score for Indian equity benchmarks.
"""

from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.services.news.news_service import NewsService
from backend.app.services.market_bias.scoring_framework import FactorEvaluation


class NewsFactorEvaluator:
    """Evaluates macro and index-specific financial news sentiment."""

    @classmethod
    def evaluate(cls, db: Session, symbol: str) -> FactorEvaluation:
        try:
            sentiment_summary = NewsService.get_market_sentiment_summary(db=db, time_window_hours=24)
            events_resp = NewsService.get_events(db=db, limit=10)

            sentiment_index = sentiment_summary.market_sentiment_index  # -100 to +100
            total_articles = sentiment_summary.total_articles_analyzed

            if total_articles == 0:
                return FactorEvaluation(
                    factor_name="news",
                    display_name="News Intelligence",
                    score=0.0,
                    confidence=0.30,
                    freshness="MISSING",
                    is_available=False,
                    missing_reason="No news articles recorded within the 24-hour analysis window.",
                )

            supporting: List[str] = []
            conflicting: List[str] = []
            metrics: Dict[str, Any] = {
                "sentiment_index": sentiment_index,
                "sentiment_verdict": sentiment_summary.sentiment_verdict,
                "total_articles": total_articles,
                "bullish_pct": sentiment_summary.bullish_pct,
                "bearish_pct": sentiment_summary.bearish_pct,
            }

            sub_scores: List[float] = [sentiment_index]

            if sentiment_index >= 25.0:
                supporting.append(f"Financial news sentiment is BULLISH ({sentiment_index:+.1f} index across {total_articles} stories)")
            elif sentiment_index <= -25.0:
                conflicting.append(f"Financial news sentiment is BEARISH ({sentiment_index:+.1f} index across {total_articles} stories)")
            else:
                supporting.append(f"News sentiment is rangebound / neutral ({sentiment_index:+.1f} index)")

            # Check breaking scheduled or unexpected corporate/macro events
            events = events_resp.events if events_resp else []
            for ev in events[:3]:
                title = getattr(ev, "headline", getattr(ev, "title", "Corporate/Macro Event"))
                sent = str(getattr(ev, "sentiment", getattr(ev, "sentiment_label", "NEUTRAL"))).upper()
                if sent == "BULLISH":
                    sub_scores.append(20.0)
                    supporting.append(f"High-impact event tailwind: {title}")
                elif sent == "BEARISH":
                    sub_scores.append(-20.0)
                    conflicting.append(f"High-impact event headwind: {title}")

            avg_score = sum(sub_scores) / len(sub_scores)
            score = round(max(-100.0, min(100.0, avg_score)), 1)

            # Confidence increases with article sample volume
            confidence = round(min(0.85, max(0.40, 0.40 + (total_articles / 100.0))), 2)

            # Determine provenance from sentiment summary
            is_sim_val = getattr(sentiment_summary, "is_simulated", None)
            if is_sim_val is None:
                provenance = "UNKNOWN"
                is_sim = True
            elif is_sim_val is True:
                provenance = "SIMULATED"
                is_sim = True
            elif is_sim_val is False:
                provenance = "REAL"
                is_sim = False
            else:
                provenance = "UNKNOWN"
                is_sim = True

            metrics["provenance"] = provenance
            metrics["is_simulated"] = is_sim

            return FactorEvaluation(
                factor_name="news",
                display_name="News Intelligence",
                score=score,
                confidence=confidence,
                freshness="FRESH",
                is_available=True,
                supporting_observations=supporting,
                conflicting_observations=conflicting,
                metrics=metrics,
                is_simulated=is_sim,
                provenance=provenance,
                correlation_cluster="SENTIMENT",
                overlap_notes="Aggregates multi-source media sentiment and corporate/macro event detection; provides qualitative background to technical signals.",
            )
        except Exception as exc:
            return FactorEvaluation(
                factor_name="news",
                display_name="News Intelligence",
                score=0.0,
                confidence=0.0,
                freshness="MISSING",
                is_available=False,
                missing_reason=f"Failed to query news sentiment service: {exc}",
            )
