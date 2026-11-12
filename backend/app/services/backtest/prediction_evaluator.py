"""
Historical Prediction Evaluation Engine.
Evaluates MarketBiasSnapshot predictions against subsequent realized market prices
across configurable horizons (5m, 15m, 30m, 1h, 1d, 5d).
"""

from typing import List, Dict, Optional, Tuple, Any
from datetime import datetime, timezone, timedelta
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.app.models.market_bias import MarketBiasSnapshot
from backend.app.models.backtest import PredictionEvaluation
from backend.app.models.market_data import MarketCandle
from backend.app.schemas.backtest import (
    PredictionEvaluationItem,
    HorizonAccuracySummary,
    PredictionEvaluationSummaryResponse,
)


HORIZON_DELTAS = {
    "5m": timedelta(minutes=5),
    "15m": timedelta(minutes=15),
    "30m": timedelta(minutes=30),
    "1h": timedelta(hours=1),
    "1d": timedelta(days=1),
    "5d": timedelta(days=7),  # 5 trading days approx 7 calendar days
}


class PredictionEvaluator:
    """Evaluates whether directional market bias predictions materialized in future price action."""

    @classmethod
    def evaluate_snapshots(
        cls,
        db: Session,
        symbol: str = "NIFTY 50",
        horizons: Optional[List[str]] = None,
        persist: bool = True,
    ) -> PredictionEvaluationSummaryResponse:
        """
        Loads all past MarketBiasSnapshot records for the symbol and evaluates realized outcomes.
        """
        horizons = horizons or ["5m", "15m", "30m", "1h", "1d", "5d"]
        canonical = "BANK NIFTY" if "BANK" in symbol.upper() else ("FINNIFTY" if "FIN" in symbol.upper() else "NIFTY 50")
        inst_key = "NSE_INDEX|Nifty Bank" if "BANK" in canonical else ("NSE_INDEX|Nifty Fin Service" if "FIN" in canonical else "NSE_INDEX|Nifty 50")

        snapshots = (
            db.query(MarketBiasSnapshot)
            .filter(MarketBiasSnapshot.symbol == canonical)
            .order_by(MarketBiasSnapshot.evaluation_timestamp.asc())
            .all()
        )

        # Load candle history for reference
        candles = (
            db.query(MarketCandle)
            .filter(MarketCandle.instrument_key == inst_key)
            .order_by(MarketCandle.timestamp.asc())
            .all()
        )
        candle_map = {c.timestamp.replace(tzinfo=timezone.utc): c.close for c in candles}
        candle_times = sorted(candle_map.keys())

        evaluation_items: List[PredictionEvaluationItem] = []
        now = datetime.now(timezone.utc)

        for snap in snapshots:
            snap_time = snap.evaluation_timestamp.replace(tzinfo=timezone.utc)
            ref_price = snap.reference_price
            bias_score = snap.combined_score
            conviction = snap.heuristic_conviction
            is_directional = abs(bias_score) >= 15.0

            conv_bucket = "HIGH" if conviction >= 0.75 else ("MEDIUM" if conviction >= 0.50 else "LOW")
            regime = "TRENDING" if abs(bias_score) >= 30.0 else "RANGING"

            for h in horizons:
                target_time = cls._compute_target_session_time(snap_time, h)
                future_price, has_data = cls._find_closest_future_price(target_time, candle_map, candle_times)

                if has_data and future_price is not None and ref_price > 0:
                    realized_chg = round(future_price - ref_price, 2)
                    realized_pct = round((realized_chg / ref_price) * 100.0, 3)

                    # Assess verdict
                    if bias_score >= 15.0:
                        verdict = "CORRECT" if future_price > ref_price else "INCORRECT"
                    elif bias_score <= -15.0:
                        verdict = "CORRECT" if future_price < ref_price else "INCORRECT"
                    else:
                        # Neutral rangebound containment (threshold: 0.5% for intraday, 1.5% for multi-day)
                        max_neutral_chg = 1.5 if "d" in h else 0.5
                        verdict = "NEUTRAL_CONTAINED" if abs(realized_pct) <= max_neutral_chg else "INCORRECT"
                else:
                    future_price = None
                    realized_chg = None
                    realized_pct = None
                    verdict = "INSUFFICIENT_DATA"
                    has_data = False

                item = PredictionEvaluationItem(
                    snapshot_id=snap.id,
                    symbol=canonical,
                    timeframe=snap.timeframe,
                    prediction_timestamp=snap_time,
                    bias_score=bias_score,
                    bias_classification=snap.bias_classification,
                    conviction_score=conviction,
                    is_directional=is_directional,
                    horizon=h,
                    target_timestamp=target_time,
                    reference_price=ref_price,
                    actual_future_price=future_price,
                    realized_change=realized_chg,
                    realized_change_pct=realized_pct,
                    accuracy_verdict=verdict,
                    market_regime=regime,
                    conviction_bucket=conv_bucket,
                    has_sufficient_data=has_data,
                    data_provenance=snap.data_provenance,
                    is_simulated=snap.is_simulated,
                )
                evaluation_items.append(item)

                if persist and has_data:
                    record = PredictionEvaluation(
                        snapshot_id=snap.id,
                        symbol=canonical,
                        timeframe=snap.timeframe,
                        prediction_timestamp=snap_time,
                        bias_score=bias_score,
                        bias_classification=snap.bias_classification,
                        conviction_score=conviction,
                        is_directional=is_directional,
                        horizon=h,
                        target_timestamp=target_time,
                        reference_price=ref_price,
                        actual_future_price=future_price,
                        realized_change=realized_chg,
                        realized_change_pct=realized_pct,
                        accuracy_verdict=verdict,
                        market_regime=regime,
                        conviction_bucket=conv_bucket,
                        has_sufficient_data=has_data,
                        data_provenance=snap.data_provenance,
                        is_simulated=snap.is_simulated,
                    )
                    db.add(record)

            if persist:
                snap.is_evaluated = True
                snap.evaluated_at = now

        if persist:
            try:
                db.commit()
            except Exception:
                db.rollback()

        # Compute aggregate statistics
        horizon_summaries = cls._compute_horizon_summaries(evaluation_items, horizons)
        regime_acc = cls._compute_grouped_accuracy(evaluation_items, "market_regime")
        conv_acc = cls._compute_grouped_accuracy(evaluation_items, "conviction_bucket")

        # Overall directional accuracy
        dir_items = [e for e in evaluation_items if e.is_directional and e.has_sufficient_data]
        correct_cnt = sum(1 for e in dir_items if e.accuracy_verdict == "CORRECT")
        overall_acc = round((correct_cnt / len(dir_items)) * 100.0, 1) if dir_items else 0.0

        provenance_flags = {e.data_provenance for e in evaluation_items}
        agg_prov = "SIMULATED" if "SIMULATED" in provenance_flags or not provenance_flags else "REAL"

        return PredictionEvaluationSummaryResponse(
            symbol=canonical,
            total_evaluated=len(evaluation_items),
            overall_directional_accuracy_pct=overall_acc,
            directional_sample_count=len(dir_items),
            accuracy_by_horizon=horizon_summaries,
            accuracy_by_regime=regime_acc,
            accuracy_by_conviction=conv_acc,
            evaluations=evaluation_items[:50],  # Sample of evaluations
            data_provenance=agg_prov,
            is_simulated=True,
            timestamp=now,
        )

    @classmethod
    def _compute_target_session_time(cls, start_time: datetime, horizon: str) -> datetime:
        """Calculates future target timestamp honoring NSE trading session (09:15-15:30 IST)."""
        delta = HORIZON_DELTAS.get(horizon, timedelta(minutes=15))
        target = start_time + delta

        # If beyond session close (15:30 IST / 10:00 UTC), advance to next trading day
        # Session in UTC: 03:45 UTC (09:15 IST) to 10:00 UTC (15:30 IST)
        if target.hour >= 10:
            excess_mins = (target.hour - 10) * 60 + target.minute
            next_day = target + timedelta(days=1)
            # Skip weekends
            while next_day.weekday() >= 5:
                next_day += timedelta(days=1)
            base_open = next_day.replace(hour=3, minute=45, second=0, microsecond=0)
            target = base_open + timedelta(minutes=min(excess_mins, 300))

        return target

    @classmethod
    def _find_closest_future_price(
        cls,
        target_time: datetime,
        candle_map: Dict[datetime, float],
        candle_times: List[datetime],
    ) -> Tuple[Optional[float], bool]:
        """Finds closest candle matching or immediately following target timestamp within 30 mins."""
        if not candle_times:
            return None, False

        # Look for exact or next available candle
        for ts in candle_times:
            if ts >= target_time and (ts - target_time) <= timedelta(minutes=45):
                return candle_map[ts], True

        # Check if closest candle within 15 mins before target
        for ts in reversed(candle_times):
            if ts <= target_time and (target_time - ts) <= timedelta(minutes=15):
                return candle_map[ts], True

        return None, False

    @classmethod
    def _compute_horizon_summaries(
        cls,
        evaluations: List[PredictionEvaluationItem],
        horizons: List[str],
    ) -> List[HorizonAccuracySummary]:
        summaries = []
        for h in horizons:
            items = [e for e in evaluations if e.horizon == h]
            dir_items = [e for e in items if e.is_directional and e.has_sufficient_data]
            dir_correct = sum(1 for e in dir_items if e.accuracy_verdict == "CORRECT")
            dir_acc = round((dir_correct / len(dir_items)) * 100.0, 1) if dir_items else 0.0

            neu_items = [e for e in items if not e.is_directional and e.has_sufficient_data]
            neu_correct = sum(1 for e in neu_items if e.accuracy_verdict == "NEUTRAL_CONTAINED")
            neu_acc = round((neu_correct / len(neu_items)) * 100.0, 1) if neu_items else 0.0

            verdict = "STATISTICALLY_RELIABLE" if len(dir_items) >= 15 else "INSUFFICIENT_SAMPLE"

            summaries.append(
                HorizonAccuracySummary(
                    horizon=h,
                    total_predictions=len(items),
                    directional_predictions=len(dir_items),
                    correct_directional=dir_correct,
                    directional_accuracy_pct=dir_acc,
                    neutral_predictions=len(neu_items),
                    neutral_contained=neu_correct,
                    neutral_accuracy_pct=neu_acc,
                    sample_verdict=verdict,
                )
            )
        return summaries

    @classmethod
    def _compute_grouped_accuracy(
        cls,
        evaluations: List[PredictionEvaluationItem],
        group_field: str,
    ) -> Dict[str, float]:
        groups: Dict[str, List[PredictionEvaluationItem]] = {}
        for e in evaluations:
            if e.has_sufficient_data and e.is_directional:
                val = getattr(e, group_field, "UNKNOWN") or "UNKNOWN"
                groups.setdefault(val, []).append(e)

        results = {}
        for k, items in groups.items():
            correct = sum(1 for e in items if e.accuracy_verdict == "CORRECT")
            acc = round((correct / len(items)) * 100.0, 1) if items else 0.0
            results[k] = acc
        return results
