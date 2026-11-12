"""
Module 11: Institutional Flows Factor Evaluator.
Translates official EOD FII and DII cash market turnover, 5d/10d/20d cumulative flows,
and institutional absorption dynamics into a directional score.
"""

from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from backend.app.services.global_market.flow_service import FlowService
from backend.app.services.market_bias.scoring_framework import FactorEvaluation


class FlowsFactorEvaluator:
    """Evaluates institutional liquidity, foreign flows, and domestic absorption."""

    @classmethod
    def evaluate(cls, db: Session) -> FactorEvaluation:
        try:
            flow_summary = FlowService.get_flow_summary(db=db, market_segment="CASH")

            if not flow_summary.latest_trading_date:
                return FactorEvaluation(
                    factor_name="flows",
                    display_name="FII/DII Flows",
                    score=0.0,
                    confidence=0.0,
                    freshness="MISSING",
                    is_available=False,
                    missing_reason="No institutional flow records found in database.",
                )

            cum_5d_fii = flow_summary.cum_5d_fii_net
            cum_5d_dii = flow_summary.cum_5d_dii_net
            cum_5d_comb = flow_summary.cum_5d_combined_net
            fii_trend = flow_summary.fii_trend
            dii_trend = flow_summary.dii_trend
            divergence = flow_summary.flow_divergence

            sub_scores: List[float] = []
            supporting: List[str] = []
            conflicting: List[str] = []
            metrics: Dict[str, Any] = {
                "latest_fii_net": flow_summary.latest_fii_net,
                "latest_dii_net": flow_summary.latest_dii_net,
                "cum_5d_fii_net": cum_5d_fii,
                "cum_5d_dii_net": cum_5d_dii,
                "cum_5d_combined_net": cum_5d_comb,
                "fii_trend": fii_trend,
                "dii_trend": dii_trend,
                "divergence": divergence,
            }

            # 1. 5-Day Cumulative FII Direction
            if cum_5d_fii >= 5000.0:
                sub_scores.append(50.0)
                supporting.append(f"Heavy foreign institutional accumulation (FII 5d Net: ₹{cum_5d_fii:+,.0f} Cr)")
            elif cum_5d_fii >= 1500.0:
                sub_scores.append(25.0)
                supporting.append(f"Positive FII cash inflows (5d Net: ₹{cum_5d_fii:+,.0f} Cr)")
            elif cum_5d_fii <= -5000.0:
                sub_scores.append(-50.0)
                conflicting.append(f"Heavy foreign institutional selling (FII 5d Net: ₹{cum_5d_fii:+,.0f} Cr)")
            elif cum_5d_fii <= -1500.0:
                sub_scores.append(-25.0)
                conflicting.append(f"Net foreign institutional distribution (FII 5d Net: ₹{cum_5d_fii:+,.0f} Cr)")
            else:
                sub_scores.append(0.0)

            # 2. Domestic Institutional (DII) Absorption Offset
            if cum_5d_dii >= 3000.0:
                sub_scores.append(25.0)
                supporting.append(f"Robust domestic institutional liquidity support (DII 5d Net: ₹{cum_5d_dii:+,.0f} Cr)")
            elif cum_5d_dii <= -3000.0:
                sub_scores.append(-25.0)
                conflicting.append(f"Domestic institutional profit booking (DII 5d Net: ₹{cum_5d_dii:+,.0f} Cr)")

            # 3. Absorption Check
            if cum_5d_fii < -1000.0 and cum_5d_dii > abs(cum_5d_fii):
                supporting.append("Domestic mutual funds and institutions fully absorbing foreign supply")

            total_raw = sum(sub_scores)
            score = round(max(-100.0, min(100.0, total_raw)), 1)
            confidence = 0.80

            is_sim_val = getattr(flow_summary, "is_simulated", None)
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
                factor_name="flows",
                display_name="FII/DII Flows",
                score=score,
                confidence=confidence,
                freshness="FRESH",
                is_available=True,
                supporting_observations=supporting,
                conflicting_observations=conflicting,
                metrics=metrics,
                is_simulated=is_sim,
                provenance=provenance,
                correlation_cluster="MACRO_FLOWS",
                overlap_notes="Measures daily FII/DII cash transactions; foreign institutional flows correlate with global risk cues, while DII flows reflect domestic liquidity.",
            )
        except Exception as exc:
            return FactorEvaluation(
                factor_name="flows",
                display_name="FII/DII Flows",
                score=0.0,
                confidence=0.0,
                freshness="MISSING",
                is_available=False,
                missing_reason=f"Failed to query institutional flow service: {exc}",
            )
