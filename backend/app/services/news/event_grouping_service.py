"""
Cross-Publisher Event Grouping & Deduplication Service.
Clusters related news stories across multiple independent publishers reporting
on the same underlying corporate or macroeconomic catalyst without losing attribution.
"""

import re
import hashlib
from typing import List, Dict, Any, Tuple, Optional, Set
from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from backend.app.models.news import NewsArticle
from backend.app.core.logging import app_logger

STOP_WORDS: Set[str] = {
    "a", "an", "the", "in", "on", "at", "for", "to", "of", "and", "or", "is",
    "are", "was", "were", "with", "by", "from", "as", "be", "this", "that",
    "it", "its", "has", "have", "had", "amid", "after", "over", "into", "upto"
}


def tokenize_headline(text: str) -> Set[str]:
    """Extracts informative normalized keyword tokens from a headline."""
    tokens = re.findall(r"\b[a-z0-9]+\b", text.lower())
    return {t for t in tokens if t not in STOP_WORDS and len(t) > 1}


def calculate_jaccard_similarity(tokens_a: Set[str], tokens_b: Set[str]) -> float:
    """Calculates Jaccard token overlap between two sets of tokens."""
    if not tokens_a or not tokens_b:
        return 0.0
    intersection = len(tokens_a & tokens_b)
    union = len(tokens_a | tokens_b)
    return round(intersection / union, 3) if union > 0 else 0.0


class EventGroupingService:
    """Clusters multi-publisher articles into structured event groups."""

    @classmethod
    def group_recent_articles(
        cls,
        db: Session,
        lookback_hours: int = 48,
        min_similarity_threshold: float = 0.35,
    ) -> int:
        """
        Scans articles from the last lookback_hours and clusters cross-publisher coverage.
        Retains original articles and publisher attribution while attaching event_group_id.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(hours=lookback_hours)
        articles = (
            db.query(NewsArticle)
            .filter(NewsArticle.published_at >= cutoff)
            .order_by(NewsArticle.published_at.asc())
            .all()
        )

        if len(articles) < 2:
            return 0

        grouped_pairs_count = 0
        n = len(articles)

        # Precompute tokens and entities
        art_meta = []
        for a in articles:
            tokens = tokenize_headline(a.title)
            art_meta.append({
                "article": a,
                "tokens": tokens,
                "entity": a.primary_entity,
                "category": a.event_category,
                "publisher": a.source_name,
                "time": a.published_at,
            })

        for i in range(n):
            meta_i = art_meta[i]
            art_i = meta_i["article"]

            for j in range(i + 1, n):
                meta_j = art_meta[j]
                art_j = meta_j["article"]

                # Only group stories across DIFFERENT publishers (or distinct articles)
                # Same publisher publishing the exact same title was already deduplicated on ingestion
                time_diff_hours = abs((meta_i["time"] - meta_j["time"]).total_seconds()) / 3600.0
                if time_diff_hours > 36.0:
                    continue

                jaccard = calculate_jaccard_similarity(meta_i["tokens"], meta_j["tokens"])

                # Guard against grouping distinct companies reporting independent events
                if meta_i["entity"] and meta_j["entity"] and meta_i["entity"] != meta_j["entity"]:
                    # Only group if both articles explicitly mention both entities (e.g., cross-entity merger or joint deal)
                    if not (meta_i["entity"].lower() in meta_j["tokens"] or meta_j["entity"].lower() in meta_i["tokens"]):
                        continue

                # Boost similarity if they share primary entity or specific event category
                has_shared_entity = (
                    meta_i["entity"] is not None
                    and meta_i["entity"] == meta_j["entity"]
                )
                same_event_cat = (
                    meta_i["category"] is not None
                    and meta_i["category"] == meta_j["category"]
                )

                # Composite grouping confidence
                conf = jaccard
                if has_shared_entity:
                    conf += 0.25
                if same_event_cat and meta_i["category"] != "GENERAL_MARKET":
                    conf += 0.15

                # Temporal decay (closer in time -> higher grouping confidence)
                conf = round(min(1.0, conf * max(0.6, 1.0 - (time_diff_hours / 72.0))), 2)

                # Qualifying grouping threshold
                if conf >= min_similarity_threshold and (jaccard >= 0.28 or (has_shared_entity and jaccard >= 0.20)):
                    # Assign or merge group ID
                    group_id = (
                        art_i.event_group_id
                        or art_j.event_group_id
                        or f"GRP_{meta_i['entity'] or 'MKT'}_{hashlib.sha256(f'{min(art_i.id, art_j.id)}'.encode()).hexdigest()[:12]}"
                    )

                    group_title = art_i.event_group_title or art_j.event_group_title or art_i.title

                    reasons = (
                        f"Cross-publisher coverage: '{meta_i['publisher']}' & '{meta_j['publisher']}' | "
                        f"Shared entity: {meta_i['entity'] or 'Market'} | "
                        f"Headline overlap: {jaccard:.0%} | Time diff: {time_diff_hours:.1f}h"
                    )

                    # Update both articles
                    art_i.event_group_id = group_id
                    art_i.event_group_title = group_title
                    art_i.group_confidence = conf
                    art_i.group_reasons = reasons

                    art_j.event_group_id = group_id
                    art_j.event_group_title = group_title
                    art_j.group_confidence = conf
                    art_j.group_reasons = reasons

                    grouped_pairs_count += 1

        db.commit()
        return grouped_pairs_count

    @classmethod
    def get_event_groups(cls, db: Session, limit: int = 15) -> List[Dict[str, Any]]:
        """Retrieves active cross-publisher event clusters."""
        articles = (
            db.query(NewsArticle)
            .filter(NewsArticle.event_group_id.isnot(None))
            .order_by(NewsArticle.published_at.desc())
            .all()
        )

        groups_map: Dict[str, Dict[str, Any]] = {}
        for a in articles:
            gid = a.event_group_id
            if gid not in groups_map:
                groups_map[gid] = {
                    "group_id": gid,
                    "group_title": a.event_group_title or a.title,
                    "articles": [],
                    "publishers": set(),
                    "primary_entity": a.primary_entity,
                    "group_confidence": a.group_confidence or 0.8,
                    "supporting_reasons": a.group_reasons or "Cross-publisher clustering",
                    "earliest_published_at": a.published_at,
                    "latest_published_at": a.published_at,
                }

            g = groups_map[gid]
            g["articles"].append(a)
            g["publishers"].add(a.source_name)
            if a.published_at < g["earliest_published_at"]:
                g["earliest_published_at"] = a.published_at
            if a.published_at > g["latest_published_at"]:
                g["latest_published_at"] = a.published_at

        # Format output items
        result = []
        for gid, g in list(groups_map.items())[:limit]:
            result.append({
                "group_id": gid,
                "group_title": g["group_title"],
                "article_count": len(g["articles"]),
                "publishers": sorted(list(g["publishers"])),
                "primary_entity": g["primary_entity"],
                "group_confidence": g["group_confidence"],
                "supporting_reasons": g["supporting_reasons"],
                "earliest_published_at": g["earliest_published_at"],
                "latest_published_at": g["latest_published_at"],
            })

        return result
