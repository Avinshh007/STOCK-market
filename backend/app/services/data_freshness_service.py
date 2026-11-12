"""
Data Freshness & Source-Specific Stale Tolerance Service.
Defines category-specific freshness limits and validates whether contributing data
sources are within their respective maximum permissible latency bounds.
"""

from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple
from dataclasses import dataclass

from backend.app.core.logging import app_logger


@dataclass
class FreshnessResult:
    """Result of source freshness check."""
    category: str
    is_fresh: bool
    age_seconds: float
    max_allowed_seconds: float
    status: str  # FRESH, STALE, UNKNOWN, NEVER_UPDATED
    last_updated_at: Optional[datetime]


class DataFreshnessService:
    """Manages source-specific freshness thresholds and evaluates data recency."""

    # Configurable category-specific freshness thresholds (in seconds)
    DEFAULT_THRESHOLDS: Dict[str, int] = {
        "MARKET_QUOTES": 15,          # Live price ticker / quote ticks: 15s
        "CANDLES_1M": 90,             # 1-minute OHLCV candles: 90s
        "CANDLES_HTF": 960,           # Higher timeframe (15m+): 16 mins
        "OPTIONS_CHAIN": 60,          # Options chain & Greeks: 60s
        "GLOBAL_CUES": 300,           # Global indices / commodities: 5 mins
        "NEWS": 3600,                 # Financial news stream: 1 hour
        "FII_DII_FLOWS": 86400,       # Institutional daily flow summary: 24 hours
    }

    _thresholds: Dict[str, int] = DEFAULT_THRESHOLDS.copy()

    @classmethod
    def get_threshold(cls, category: str) -> int:
        """Returns maximum allowable latency in seconds for a specific category."""
        return cls._thresholds.get(category.upper(), 120)

    @classmethod
    def set_threshold(cls, category: str, max_seconds: int) -> None:
        """Configures maximum allowable latency in seconds for a specific category."""
        if max_seconds <= 0:
            raise ValueError("Freshness threshold must be strictly positive.")
        cls._thresholds[category.upper()] = max_seconds
        app_logger.info("Updated freshness threshold for {}: {}s", category.upper(), max_seconds)

    @classmethod
    def reset_thresholds(cls) -> None:
        """Resets all thresholds to system defaults."""
        cls._thresholds = cls.DEFAULT_THRESHOLDS.copy()

    @classmethod
    def evaluate_freshness(
        cls,
        category: str,
        last_updated_at: Optional[datetime],
        current_time: Optional[datetime] = None,
    ) -> FreshnessResult:
        """
        Evaluates whether a single data source is within its allowed freshness window.
        """
        now = current_time or datetime.now(timezone.utc)
        cat_key = category.upper()
        max_allowed = float(cls.get_threshold(cat_key))

        if last_updated_at is None:
            return FreshnessResult(
                category=cat_key,
                is_fresh=False,
                age_seconds=float("inf"),
                max_allowed_seconds=max_allowed,
                status="NEVER_UPDATED",
                last_updated_at=None,
            )

        # Normalize timezone
        ts = last_updated_at
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)

        age = max(0.0, (now - ts).total_seconds())
        is_fresh = age <= max_allowed
        status = "FRESH" if is_fresh else "STALE"

        return FreshnessResult(
            category=cat_key,
            is_fresh=is_fresh,
            age_seconds=round(age, 2),
            max_allowed_seconds=max_allowed,
            status=status,
            last_updated_at=ts,
        )

    @classmethod
    def evaluate_multi_source_freshness(
        cls,
        sources: Dict[str, Optional[datetime]],
        current_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        """
        Evaluates multiple data sources and returns an aggregate freshness diagnosis.
        """
        now = current_time or datetime.now(timezone.utc)
        results: Dict[str, Dict[str, Any]] = {}
        all_fresh = True
        stale_categories = []

        for category, timestamp in sources.items():
            res = cls.evaluate_freshness(category, timestamp, current_time=now)
            results[res.category] = {
                "is_fresh": res.is_fresh,
                "age_seconds": res.age_seconds,
                "max_allowed_seconds": res.max_allowed_seconds,
                "status": res.status,
                "last_updated_at": res.last_updated_at.isoformat() if res.last_updated_at else None,
            }
            if not res.is_fresh:
                all_fresh = False
                stale_categories.append(res.category)

        return {
            "all_fresh": all_fresh,
            "overall_status": "FRESH" if all_fresh else "DEGRADED_STALE",
            "stale_categories": stale_categories,
            "categories": results,
            "evaluated_at": now.isoformat(),
        }
