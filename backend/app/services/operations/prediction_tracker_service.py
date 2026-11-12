"""
Daily Prediction Tracking and Multi-Horizon Accuracy Evaluation Service (Module 18).
Integrates with Phase 8 PredictionEvaluator to audit directional market bias forecasts
against subsequent candle outcomes across 5m, 15m, 30m, 1h, and 1d horizons.
Strictly excludes insufficient data from failure counts.
"""

from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from backend.app.core.logging import app_logger
from backend.app.services.backtest.prediction_evaluator import PredictionEvaluator
from backend.app.schemas.backtest import PredictionEvaluationSummaryResponse
from backend.app.models.market_bias import MarketBiasSnapshot


class PredictionTrackerService:
    """Evaluates multi-horizon prediction accuracy and scenario triggers."""

    @classmethod
    def run_daily_prediction_evaluation(
        cls,
        db: Session,
        symbols: Optional[List[str]] = None,
        horizons: Optional[List[str]] = None,
        persist: bool = True,
    ) -> Dict[str, Any]:
        """
        Runs empirical multi-horizon accuracy evaluation across configured instruments.
        Returns accuracy breakdown, sample sizes, and insufficient data counts.
        """
        symbols = symbols or ["NIFTY 50", "BANK NIFTY"]
        horizons = horizons or ["5m", "15m", "30m", "1h", "1d"]

        results: Dict[str, Any] = {}
        total_evaluations = 0
        total_evaluable = 0
        total_correct = 0
        total_insufficient = 0

        for sym in symbols:
            try:
                eval_summary: PredictionEvaluationSummaryResponse = PredictionEvaluator.evaluate_snapshots(
                    db=db,
                    symbol=sym,
                    horizons=horizons,
                    persist=persist,
                )

                sym_data = {
                    "symbol": sym,
                    "unique_snapshots": eval_summary.unique_snapshots_evaluated,
                    "total_observations": eval_summary.total_evaluated,
                    "evaluable_observations": eval_summary.evaluable_observations_count,
                    "insufficient_data_observations": eval_summary.insufficient_data_count,
                    "overall_accuracy_rate": eval_summary.overall_directional_accuracy_pct,
                    "sample_size_flag": eval_summary.sample_verdict,
                    "horizon_summaries": [h.model_dump() for h in eval_summary.accuracy_by_horizon],
                    "regime_accuracy": eval_summary.accuracy_by_regime,
                    "conviction_accuracy": eval_summary.accuracy_by_conviction,
                }

                results[sym] = sym_data
                total_evaluations += eval_summary.total_evaluated
                total_evaluable += eval_summary.evaluable_observations_count
                total_insufficient += eval_summary.insufficient_data_count

                # Approximate correct count from overall accuracy rate
                if eval_summary.evaluable_observations_count > 0:
                    dir_evaluable = round((eval_summary.overall_directional_accuracy_pct / 100.0) * eval_summary.evaluable_observations_count)
                    total_correct += dir_evaluable

            except Exception as exc:
                app_logger.error("Error evaluating predictions for {}: {}", sym, exc)
                results[sym] = {"error": str(exc), "symbol": sym}

        overall_acc = round((total_correct / total_evaluable) * 100.0, 1) if total_evaluable > 0 else 0.0

        return {
            "evaluation_timestamp": datetime.now(timezone.utc).isoformat(),
            "symbols_evaluated": symbols,
            "horizons": horizons,
            "total_observations": total_evaluations,
            "evaluable_observations": total_evaluable,
            "insufficient_data_observations": total_insufficient,
            "combined_directional_accuracy_pct": overall_acc,
            "per_symbol_results": results,
            "guardrail_verification": {
                "insufficient_data_classified_as_incorrect": False,
                "insufficient_data_status": "EXCLUDED_FROM_DENOMINATOR",
                "directional_evaluation_rule": "CORRECT_IF_SIGN_MATCHES_AFTER_MIN_THRESHOLD",
            },
        }
