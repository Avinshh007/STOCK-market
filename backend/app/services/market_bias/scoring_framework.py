"""
Multi-Factor Scoring Framework & Renormalization Core.
Manages factor weighting, dynamic renormalization on missing/stale data,
classification boundaries, and heuristic conviction calculations.
"""

from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field
from backend.app.schemas.market_bias import FactorResultSchema


DEFAULT_WEIGHTS: Dict[str, float] = {
    "technical": 0.20,
    "market_structure": 0.20,
    "options": 0.15,
    "regime": 0.10,
    "news": 0.10,
    "global_cues": 0.10,
    "flows": 0.15,
}

DEFAULT_THRESHOLDS: Dict[str, float] = {
    "strong_bullish": 50.0,
    "bullish": 15.0,
    "bearish": -15.0,
    "strong_bearish": -50.0,
}

MIN_COVERAGE_PCT: float = 50.0
MIN_REQUIRED_FACTORS: int = 4
CONFIG_VERSION: str = "1.0.0"


@dataclass
class FactorEvaluation:
    """Internal evaluation bundle produced by a factor extractor."""

    factor_name: str
    display_name: str
    score: float  # -100.0 to +100.0
    confidence: float  # 0.0 to 1.0
    freshness: str = "FRESH"  # FRESH, STALE, DELAYED, MISSING
    is_available: bool = True
    supporting_observations: List[str] = field(default_factory=list)
    conflicting_observations: List[str] = field(default_factory=list)
    missing_reason: Optional[str] = None
    metrics: Dict[str, Any] = field(default_factory=dict)
    is_simulated: bool = False
    provenance: str = "SIMULATED"  # REAL, SIMULATED, MIXED, UNKNOWN
    correlation_cluster: str = "INDEPENDENT"
    overlap_notes: Optional[str] = None


class ScoringFramework:
    """Calculates dynamically renormalized multi-factor directional synthesis."""

    @classmethod
    def renormalize_and_combine(
        cls,
        evaluations: Dict[str, FactorEvaluation],
        configured_weights: Optional[Dict[str, float]] = None,
        thresholds: Optional[Dict[str, float]] = None,
        min_coverage: float = MIN_COVERAGE_PCT,
        min_factors: int = MIN_REQUIRED_FACTORS,
    ) -> Tuple[float, str, float, float, List[FactorResultSchema], Dict[str, float]]:
        """
        Dynamically renormalizes active factors and computes combined directional score.
        If a factor is missing or stale, it is NOT assigned 0.0; instead it is excluded
        from the denominator and remaining weights are renormalized to sum to 1.0.

        Returns:
            (combined_score, classification, heuristic_conviction, coverage_pct, factor_results, factor_breakdown)
        """
        weights = configured_weights or DEFAULT_WEIGHTS
        thresh = thresholds or DEFAULT_THRESHOLDS

        # 1. Determine available/eligible factors
        available_factors: Dict[str, FactorEvaluation] = {}
        active_weight_sum = 0.0

        for name, ev in evaluations.items():
            raw_w = weights.get(name, 0.0)
            if ev.is_available and ev.freshness != "MISSING":
                available_factors[name] = ev
                active_weight_sum += raw_w

        # Coverage percentage calculation
        total_possible_weight = sum(weights.values())
        coverage_pct = round((active_weight_sum / total_possible_weight) * 100.0, 1) if total_possible_weight > 0 else 0.0

        # Check coverage constraints
        if coverage_pct < min_coverage or len(available_factors) < min_factors:
            # Insufficient coverage
            factor_results: List[FactorResultSchema] = []
            for name, ev in evaluations.items():
                raw_w = weights.get(name, 0.0)
                factor_results.append(
                    FactorResultSchema(
                        factor_name=ev.factor_name,
                        display_name=ev.display_name,
                        score=ev.score if ev.is_available else 0.0,
                        raw_weight=raw_w,
                        normalized_weight=0.0,
                        weighted_contribution=0.0,
                        confidence=ev.confidence,
                        freshness=ev.freshness,
                        is_available=ev.is_available,
                        supporting_observations=ev.supporting_observations,
                        conflicting_observations=ev.conflicting_observations,
                        missing_reason=ev.missing_reason,
                        metrics=ev.metrics,
                        provenance=getattr(ev, "provenance", "UNKNOWN"),
                        correlation_cluster=getattr(ev, "correlation_cluster", "INDEPENDENT"),
                        overlap_notes=getattr(ev, "overlap_notes", None),
                    )
                )
            return 0.0, "INSUFFICIENT_DATA", 0.0, coverage_pct, factor_results, {}

        # 2. Renormalize weights across available factors
        factor_results: List[FactorResultSchema] = []
        factor_breakdown: Dict[str, float] = {}
        combined_score = 0.0

        for name, ev in evaluations.items():
            raw_w = weights.get(name, 0.0)
            if ev.is_available and active_weight_sum > 0:
                norm_w = raw_w / active_weight_sum
                raw_contribution = ev.score * norm_w
                combined_score += raw_contribution
                contribution = round(raw_contribution, 2)
                factor_breakdown[name] = contribution
            else:
                norm_w = 0.0
                contribution = 0.0
                factor_breakdown[name] = 0.0

            factor_results.append(
                FactorResultSchema(
                    factor_name=ev.factor_name,
                    display_name=ev.display_name,
                    score=ev.score,
                    raw_weight=raw_w,
                    normalized_weight=round(norm_w, 4),
                    weighted_contribution=contribution,
                    confidence=ev.confidence,
                    freshness=ev.freshness,
                    is_available=ev.is_available,
                    supporting_observations=ev.supporting_observations,
                    conflicting_observations=ev.conflicting_observations,
                    missing_reason=ev.missing_reason,
                    metrics=ev.metrics,
                    provenance=getattr(ev, "provenance", "SIMULATED"),
                    correlation_cluster=getattr(ev, "correlation_cluster", "INDEPENDENT"),
                    overlap_notes=getattr(ev, "overlap_notes", None),
                )
            )

        combined_score = round(max(-100.0, min(100.0, combined_score)), 2)

        # 3. Classify Directional Bias
        if combined_score >= thresh.get("strong_bullish", 50.0):
            classification = "STRONG_BULLISH"
        elif combined_score >= thresh.get("bullish", 15.0):
            classification = "BULLISH"
        elif combined_score <= thresh.get("strong_bearish", -50.0):
            classification = "STRONG_BEARISH"
        elif combined_score <= thresh.get("bearish", -15.0):
            classification = "BEARISH"
        else:
            classification = "NEUTRAL"

        # 4. Calculate Heuristic Conviction Score (0.0 to 1.0)
        heuristic_conviction = cls._calculate_heuristic_conviction(
            combined_score=combined_score,
            available_factors=available_factors,
            active_weight_sum=active_weight_sum,
            weights=weights,
            coverage_pct=coverage_pct,
        )

        return combined_score, classification, heuristic_conviction, coverage_pct, factor_results, factor_breakdown

    @classmethod
    def _calculate_heuristic_conviction(
        cls,
        combined_score: float,
        available_factors: Dict[str, FactorEvaluation],
        active_weight_sum: float,
        weights: Dict[str, float],
        coverage_pct: float,
    ) -> float:
        """
        Computes explainable conviction from cross-factor agreement ratio,
        individual factor confidences, and coverage alignment.
        Explicitly not an empirical probability.
        """
        if not available_factors or active_weight_sum <= 0:
            return 0.0

        # Sign agreement
        target_sign = 1 if combined_score > 5.0 else (-1 if combined_score < -5.0 else 0)
        agreeing_weight = 0.0
        confidence_weight_sum = 0.0

        for name, ev in available_factors.items():
            w = weights.get(name, 0.0)
            factor_sign = 1 if ev.score > 5.0 else (-1 if ev.score < -5.0 else 0)

            if target_sign == 0:
                # In neutral environment, agreement means factor is near zero
                if abs(ev.score) <= 25.0:
                    agreeing_weight += w
            elif factor_sign == target_sign:
                agreeing_weight += w

            confidence_weight_sum += ev.confidence * w

        agreement_ratio = agreeing_weight / active_weight_sum if active_weight_sum > 0 else 0.5
        avg_confidence = confidence_weight_sum / active_weight_sum if active_weight_sum > 0 else 0.5
        coverage_factor = min(1.0, coverage_pct / 100.0)

        # Baseline conviction curve: 0.35 to 0.92
        base = 0.38 + (0.42 * agreement_ratio) + (0.15 * avg_confidence)
        scaled_conviction = base * (0.80 + 0.20 * coverage_factor)

        return round(max(0.30, min(0.92, scaled_conviction)), 2)

    @classmethod
    def determine_aggregate_provenance(
        cls, evaluations: List[FactorEvaluation]
    ) -> Tuple[str, bool]:
        """
        Determines the aggregated data provenance and is_simulated flag:
        - REAL only when all active/available factors are verified REAL (is_simulated=False).
        - SIMULATED when all active/available factors are SIMULATED.
        - MIXED when both REAL and SIMULATED (or mixed within factors) are present.
        - UNKNOWN if any active factor provenance is UNKNOWN or missing.
        Never silently labels simulated or unknown data as real.
        Returns:
            (data_provenance: str, is_simulated: bool)
        """
        active = [ev for ev in evaluations if ev.is_available and ev.freshness != "MISSING"]
        if not active:
            return "UNKNOWN", True

        provenance_set = {str(getattr(ev, "provenance", "UNKNOWN")).upper() for ev in active}
        is_sim_flags = {bool(getattr(ev, "is_simulated", True)) for ev in active}

        # Any unknown provenance immediately marks the aggregate UNKNOWN
        if "UNKNOWN" in provenance_set:
            return "UNKNOWN", True

        # Strict Real-Only check
        if provenance_set == {"REAL"} and is_sim_flags == {False}:
            return "REAL", False

        # Strict Simulated-Only check
        if provenance_set == {"SIMULATED"} and is_sim_flags == {True}:
            return "SIMULATED", True

        # Mixed real and simulated
        if "REAL" in provenance_set and ("SIMULATED" in provenance_set or "MIXED" in provenance_set):
            return "MIXED", True

        return "SIMULATED", True

    @classmethod
    def generate_correlation_summary(cls, factor_results: List[FactorResultSchema]) -> str:
        """
        Generates an explainable summary of cross-factor correlations and mitigations:
        - PRICE_ACTION: Technical Analysis + Market Structure
        - DERIVATIVES_POSITIONING: Options Analytics
        - MACRO_FLOWS: Global Market Cues + Institutional Flows
        - VOLATILITY_REGIME: Market Regime
        - SENTIMENT: News Intelligence
        """
        clusters: Dict[str, List[str]] = {}
        for f in factor_results:
            if f.is_available:
                cluster = getattr(f, "correlation_cluster", "INDEPENDENT")
                clusters.setdefault(cluster, []).append(f.display_name)

        summary_parts = []
        if "PRICE_ACTION" in clusters:
            summary_parts.append(
                "PRICE_ACTION: Evaluates momentum oscillators (RSI/MACD) and structural pivot levels (swings/ORB) "
                "with confluence recognition to mitigate redundant double-counting."
            )
        if "DERIVATIVES_POSITIONING" in clusters:
            summary_parts.append(
                "DERIVATIVES_POSITIONING: Options PCR and OI walls provide hedger context; "
                "options positioning cannot confirm breakouts in isolation without underlying price and volume."
            )
        if "MACRO_FLOWS" in clusters:
            summary_parts.append(
                "MACRO_FLOWS: Global cues (US markets/crude) drive FII external risk sentiment; "
                "DII domestic cash flows are analyzed for domestic absorption and diversification."
            )

        return " | ".join(summary_parts) if summary_parts else "Factors independently evaluated across standard clusters."
