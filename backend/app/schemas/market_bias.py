"""
Pydantic schemas for Multi-Factor Market Bias Engine (Module 12).
Defines request and response structures for directional scoring,
factor contributions, multi-timeframe synthesis, conditional scenarios,
and evaluation telemetry.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


class FactorResultSchema(BaseModel):
    """Normalized evaluation output for a single intelligence or analytics factor."""

    factor_name: str  # technical, market_structure, options, regime, news, global_cues, flows
    display_name: str
    score: float = Field(..., description="Directional score from -100.0 (bearish) to +100.0 (bullish)")
    raw_weight: float = Field(..., description="Configured static weight (0.0 to 1.0)")
    normalized_weight: float = Field(..., description="Dynamically renormalized weight across available factors")
    weighted_contribution: float = Field(..., description="Weighted contribution to the combined score")
    confidence: float = Field(..., description="Heuristic reliability indicator (0.0 to 1.0)")
    freshness: str = Field("FRESH", description="FRESH, STALE, DELAYED, MISSING")
    is_available: bool = True
    supporting_observations: List[str] = Field(default_factory=list)
    conflicting_observations: List[str] = Field(default_factory=list)
    missing_reason: Optional[str] = None
    metrics: Dict[str, Any] = Field(default_factory=dict)
    provenance: str = Field("SIMULATED", description="Data provenance: REAL, SIMULATED, MIXED, or UNKNOWN")
    correlation_cluster: str = Field("INDEPENDENT", description="Cluster category: PRICE_ACTION, DERIVATIVES_POSITIONING, MACRO_FLOWS, VOLATILITY_REGIME, SENTIMENT")
    overlap_notes: Optional[str] = Field(None, description="Explanation of potential correlation or overlap with other factors")


class TimeframeBiasSchema(BaseModel):
    """Directional bias analysis for a specific timeframe (5m, 15m, 30m, 1h, 1d)."""

    timeframe: str
    score: float
    bias: str  # STRONG_BULLISH, BULLISH, NEUTRAL, BEARISH, STRONG_BEARISH, INSUFFICIENT_DATA
    conviction: float
    summary: str
    trend_alignment: str  # CONFIRMING, CONFLICTING, NEUTRAL


class MarketScenarioSchema(BaseModel):
    """Conditional explainable market scenario (Bullish, Bearish, or Neutral)."""

    scenario_type: str  # BULLISH, BEARISH, NEUTRAL
    title: str
    trigger_conditions: List[str]
    confirmation_requirements: List[str]
    breakout_level: Optional[float] = None
    breakdown_level: Optional[float] = None
    range_bounds: Optional[Dict[str, float]] = None
    invalidating_conditions: List[str]


class MarketBiasEvaluationResponse(BaseModel):
    """Complete synthesized multi-factor market bias evaluation."""

    id: Optional[int] = None
    symbol: str
    instrument_key: str
    reference_price: float
    market_session: str
    combined_score: float = Field(..., description="Composite directional score from -100.0 to +100.0")
    bias_classification: str  # STRONG_BULLISH, BULLISH, NEUTRAL, BEARISH, STRONG_BEARISH, INSUFFICIENT_DATA
    heuristic_conviction: float = Field(..., description="Heuristic conviction score (0.0 to 1.0); not an empirical probability")
    coverage_pct: float = Field(..., description="Percentage of factor weight covered by available data")
    factors: List[FactorResultSchema]
    factor_breakdown: Dict[str, float]
    multi_timeframe_analysis: List[TimeframeBiasSchema]
    htf_ltf_alignment: str  # FULL_BULLISH, FULL_BEARISH, HTF_BULLISH_LTF_PULLBACK, HTF_BEARISH_LTF_BOUNCE, MIXED_CONFLICT
    trend_exhaustion_warning: Optional[str] = None
    support_resistance_proximity: Dict[str, Any] = Field(default_factory=dict)
    scenarios: Dict[str, MarketScenarioSchema]
    bullish_evidence: List[str]
    bearish_evidence: List[str]
    conflicting_evidence: List[str]
    stale_warnings: List[str]
    is_simulated: bool = False
    data_provenance: str = Field("SIMULATED", description="Aggregated data provenance: REAL, SIMULATED, MIXED, or UNKNOWN")
    correlation_summary: Optional[str] = Field(None, description="Summary of factor correlations and double-counting mitigations")
    config_version: str = "1.0.0"
    disclaimer: str = (
        "Multi-factor directional assessment derived from deterministic heuristic rules. "
        "It does not express empirical predictive accuracy and does not constitute trading advice or order execution."
    )
    evaluation_timestamp: datetime


class MarketBiasHistoryItem(BaseModel):
    """Compact historical bias evaluation record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    symbol: str
    instrument_key: str
    timeframe: str
    combined_score: float
    bias_classification: str
    heuristic_conviction: float
    coverage_pct: float
    reference_price: float
    is_simulated: bool
    data_provenance: str = "SIMULATED"
    evaluation_timestamp: datetime
    actual_price_next_period: Optional[float] = None
    prediction_accuracy_verdict: Optional[str] = None


class MarketBiasHistoryResponse(BaseModel):
    """Paginated list of past market bias evaluations."""

    total_records: int
    page: int
    page_size: int
    snapshots: List[MarketBiasHistoryItem]
    timestamp: datetime


class BiasConfigSchema(BaseModel):
    """Active configuration for weights, thresholds, and coverage requirements."""

    config_version: str
    name: str
    description: Optional[str] = None
    weights: Dict[str, float]
    thresholds: Dict[str, float]
    min_coverage_pct: float
    min_required_factors: int


class BiasSystemStatusResponse(BaseModel):
    """Operational status and telemetry for Module 12 (Market Bias Engine)."""

    module_12_status: str = "operational"
    supported_instruments: List[str]
    active_config_version: str
    total_evaluations: int
    last_evaluation_timestamp: Optional[datetime] = None
    freshness_verdict: str  # FRESH, DEGRADED, STALE
    timestamp: datetime


class BiasEvaluateRequest(BaseModel):
    """Payload to trigger an on-demand market bias evaluation."""

    symbol: str = Field("NIFTY 50", description="Symbol name: NIFTY 50, BANK NIFTY, FINNIFTY, etc.")
    timeframe: str = Field("COMPOSITE", description="Timeframe: 5m, 15m, 30m, 1h, 1d, COMPOSITE")
    force_refresh: bool = False
