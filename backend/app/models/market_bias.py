"""
ORM models for Multi-Factor Market Bias Engine (Module 12).
Stores point-in-time multi-factor evaluations, factor contributions,
heuristic convictions, multi-timeframe assessments, conditional scenarios,
and evaluation telemetry for prediction-versus-actual audits.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Float,
    Text,
    Index,
)
from backend.app.core.database import Base


class MarketBiasSnapshot(Base):
    """
    Immutable historical record of a multi-factor directional bias evaluation.
    Captures factor scores, weights, heuristic conviction, scenarios, and reference prices.
    Prepared for subsequent prediction-versus-realized-price performance evaluation.
    """

    __tablename__ = "market_bias_snapshots"

    id = Column(Integer, primary_key=True, index=True)
    symbol = Column(String(50), nullable=False, index=True)  # e.g., NIFTY 50, BANK NIFTY, FINNIFTY
    instrument_key = Column(String(100), nullable=False, index=True)
    timeframe = Column(String(20), default="COMPOSITE", nullable=False, index=True)  # 5m, 15m, 30m, 1h, 1d, COMPOSITE
    market_session = Column(String(30), default="REGULAR", nullable=False)  # PRE_MARKET, REGULAR, POST_MARKET, CLOSED
    
    # Combined Scoring & Verdict
    combined_score = Column(Float, nullable=False)  # -100.0 to +100.0
    bias_classification = Column(String(50), nullable=False, index=True)  # STRONG_BULLISH, BULLISH, NEUTRAL, BEARISH, STRONG_BEARISH, INSUFFICIENT_DATA
    heuristic_conviction = Column(Float, nullable=False)  # 0.0 to 1.0 (conviction score, not empirical probability)
    coverage_pct = Column(Float, nullable=False)  # 0.0 to 100.0% of factor weights available
    
    # Detailed Factor Decompositions (JSON strings)
    factor_scores_json = Column(Text, nullable=False)  # Dict of {factor_name: score}
    factor_weights_json = Column(Text, nullable=False)  # Dict of {factor_name: normalized_weight}
    factor_details_json = Column(Text, nullable=True)  # Detailed metrics per factor
    config_version = Column(String(20), default="1.0.0", nullable=False)
    
    # Market Reference & Price Context
    reference_price = Column(Float, nullable=False)
    timeframe_breakdown_json = Column(Text, nullable=True)  # Multi-timeframe verdicts (5m, 15m, 30m, 1h, 1d)
    
    # Explainable Evidence Collections (JSON arrays)
    bullish_evidence_json = Column(Text, nullable=True)
    bearish_evidence_json = Column(Text, nullable=True)
    conflicting_evidence_json = Column(Text, nullable=True)
    stale_warnings_json = Column(Text, nullable=True)
    
    # Conditional Market Scenarios (Bullish, Bearish, Neutral)
    scenarios_json = Column(Text, nullable=True)
    
    # Provenance
    is_simulated = Column(Boolean, default=False, nullable=False)
    data_provenance = Column(String(32), default="SIMULATED", nullable=False)  # REAL, SIMULATED, MIXED, UNKNOWN
    data_sources_json = Column(Text, nullable=True)
    
    # Timestamps
    evaluation_timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)

    # Subsequent Actual Realization Fields (For Out-of-Sample Performance Tracking)
    actual_price_next_period = Column(Float, nullable=True)
    price_change_realized = Column(Float, nullable=True)
    prediction_accuracy_verdict = Column(String(50), nullable=True)  # ACCURATE, INACCURATE, NEUTRAL, PENDING
    is_evaluated = Column(Boolean, default=False, nullable=False)
    evaluated_at = Column(DateTime, nullable=True)

    __table_args__ = (
        Index("ix_bias_sym_time_eval", "symbol", "timeframe", "evaluation_timestamp"),
        Index("ix_bias_sym_verdict", "symbol", "bias_classification"),
    )


class BiasEngineConfig(Base):
    """Stores configurable factor weight profiles, threshold boundaries, and coverage policies."""

    __tablename__ = "bias_engine_configs"

    id = Column(Integer, primary_key=True, index=True)
    config_version = Column(String(20), unique=True, nullable=False, index=True)
    name = Column(String(100), nullable=False)
    description = Column(String(255), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    
    # Factor Weights (normalized to sum to 1.0)
    weight_technical = Column(Float, default=0.20, nullable=False)
    weight_market_structure = Column(Float, default=0.20, nullable=False)
    weight_options = Column(Float, default=0.15, nullable=False)
    weight_regime = Column(Float, default=0.10, nullable=False)
    weight_news = Column(Float, default=0.10, nullable=False)
    weight_global_cues = Column(Float, default=0.10, nullable=False)
    weight_flows = Column(Float, default=0.15, nullable=False)
    
    # Classification Thresholds
    threshold_strong_bullish = Column(Float, default=50.0, nullable=False)
    threshold_bullish = Column(Float, default=15.0, nullable=False)
    threshold_bearish = Column(Float, default=-15.0, nullable=False)
    threshold_strong_bearish = Column(Float, default=-50.0, nullable=False)
    min_coverage_pct = Column(Float, default=50.0, nullable=False)
    min_required_factors = Column(Integer, default=3, nullable=False)
    
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
