"""
Module 10: Global Market Cues Factor Evaluator.
Translates US equity momentum, crude oil import transmission, USD/INR pressure,
and India VIX hedging climate into a directional score.
"""

from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.services.global_market.cue_engine import GlobalCueEngine
from backend.app.services.market_bias.scoring_framework import FactorEvaluation


class GlobalFactorEvaluator:
    """Evaluates multi-asset international macro cues and external handover."""

    @classmethod
    def evaluate(cls, db: Session) -> FactorEvaluation:
        try:
            cue_resp = GlobalCueEngine.evaluate_cues(db=db)

            risk_env = cue_resp.risk_environment
            ext_bias = cue_resp.external_bias
            conf = cue_resp.confidence_score

            if ext_bias == "INSUFFICIENT_DATA":
                return FactorEvaluation(
                    factor_name="global_cues",
                    display_name="Global Cues",
                    score=0.0,
                    confidence=conf,
                    freshness="MISSING",
                    is_available=False,
                    missing_reason="Insufficient international benchmark snapshots available.",
                )

            # Map bias to directional score (-100 to +100)
            if ext_bias == "POSITIVE":
                base_score = 60.0 if risk_env == "RISK_ON" else 40.0
            elif ext_bias == "NEGATIVE":
                base_score = -60.0 if risk_env == "RISK_OFF" else -40.0
            else:
                base_score = 0.0

            # Scale slightly with conviction score
            score = round(base_score * conf, 1)

            metrics: Dict[str, Any] = {
                "risk_environment": risk_env,
                "external_bias": ext_bias,
                "conviction_score": conf,
                "asset_biases": cue_resp.asset_biases,
            }

            is_sim_val = getattr(cue_resp, "is_simulated", None)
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
                factor_name="global_cues",
                display_name="Global Cues",
                score=score,
                confidence=conf,
                freshness="FRESH",
                is_available=True,
                supporting_observations=cue_resp.supporting_observations,
                conflicting_observations=cue_resp.conflicting_observations,
                metrics=metrics,
                is_simulated=is_sim,
                provenance=provenance,
                correlation_cluster="MACRO_FLOWS",
                overlap_notes="Evaluates overnight US equity markets, commodities (Crude), and USD/INR; closely correlated with FII risk appetite.",
            )
        except Exception as exc:
            return FactorEvaluation(
                factor_name="global_cues",
                display_name="Global Cues",
                score=0.0,
                confidence=0.0,
                freshness="MISSING",
                is_available=False,
                missing_reason=f"Failed to evaluate global cues: {exc}",
            )
