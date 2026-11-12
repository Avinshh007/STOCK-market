"""
Master Multi-Factor Market Bias Engine (Module 12).
Synthesizes Technical Analysis (M5), Options Analytics (M6), Market Structure (M7),
Market Regime (M8), News Intelligence (M9), Global Cues (M10), and Institutional Flows (M11)
into a unified explainable directional assessment, multi-timeframe alignment, and conditional scenarios.
"""

import json
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import desc
import pandas as pd

from backend.app.models.market_bias import MarketBiasSnapshot, BiasEngineConfig
from backend.app.schemas.market_bias import (
    MarketBiasEvaluationResponse,
    TimeframeBiasSchema,
    MarketScenarioSchema,
    FactorResultSchema,
)
from backend.app.services.historical_data_service import HistoricalDataService
from backend.app.services.market_bias.scoring_framework import (
    ScoringFramework,
    FactorEvaluation,
    DEFAULT_WEIGHTS,
    DEFAULT_THRESHOLDS,
    CONFIG_VERSION,
)
from backend.app.services.market_bias.factors.technical_factor import TechnicalFactorEvaluator
from backend.app.services.market_bias.factors.structure_factor import StructureFactorEvaluator
from backend.app.services.market_bias.factors.options_factor import OptionsFactorEvaluator
from backend.app.services.market_bias.factors.regime_factor import RegimeFactorEvaluator
from backend.app.services.market_bias.factors.news_factor import NewsFactorEvaluator
from backend.app.services.market_bias.factors.global_factor import GlobalFactorEvaluator
from backend.app.services.market_bias.factors.flows_factor import FlowsFactorEvaluator
from backend.app.core.logging import app_logger


SYMBOL_MAP = {
    "NIFTY 50": "NSE_INDEX|Nifty 50",
    "NIFTY": "NSE_INDEX|Nifty 50",
    "BANK NIFTY": "NSE_INDEX|Nifty Bank",
    "BANKNIFTY": "NSE_INDEX|Nifty Bank",
    "FINNIFTY": "NSE_INDEX|Nifty Fin Service",
    "FIN NIFTY": "NSE_INDEX|Nifty Fin Service",
}


class MarketBiasEngine:
    """Master analytical orchestrator for Module 12."""

    @classmethod
    def evaluate_instrument(
        cls,
        db: Session,
        symbol: str = "NIFTY 50",
        timeframe: str = "COMPOSITE",
        reference_price: Optional[float] = None,
        persist: bool = True,
    ) -> MarketBiasEvaluationResponse:
        """
        Executes complete multi-factor evaluation for the specified index.
        Renormalizes active factors, synthesizes multi-timeframe trends,
        generates conditional scenarios, and logs the immutable snapshot.
        """
        canonical_sym = symbol.upper()
        if "BANK" in canonical_sym:
            canonical_sym = "BANK NIFTY"
        elif "FIN" in canonical_sym:
            canonical_sym = "FINNIFTY"
        else:
            canonical_sym = "NIFTY 50"

        instrument_key = SYMBOL_MAP.get(canonical_sym, "NSE_INDEX|Nifty 50")
        now = datetime.now(timezone.utc)

        # 1. Fetch Candles Across Timeframes
        tf_candles = cls._fetch_timeframe_candles(db, instrument_key)

        # 2. Determine Reference Price
        ref_price = reference_price
        if not ref_price:
            primary_df = tf_candles.get("15m")
            if primary_df is None or primary_df.empty:
                primary_df = tf_candles.get("5m")
            if primary_df is not None and not primary_df.empty:
                ref_price = float(primary_df["close"].iloc[-1])
            else:
                ref_price = 51200.0 if "BANK" in canonical_sym else (23400.0 if "FIN" in canonical_sym else 24750.0)

        # 3. Evaluate the 7 Component Factors
        evaluations: Dict[str, FactorEvaluation] = {}

        # M5: Technical Analysis (using 15m candles as primary intraday anchor)
        evaluations["technical"] = TechnicalFactorEvaluator.evaluate(tf_candles.get("15m"))

        # M7: Market Structure
        evaluations["market_structure"] = StructureFactorEvaluator.evaluate(tf_candles.get("15m"))

        # M6: Options Analytics
        evaluations["options"] = OptionsFactorEvaluator.evaluate(canonical_sym, spot_price=ref_price)

        # M8: Market Regime
        evaluations["regime"] = RegimeFactorEvaluator.evaluate(tf_candles.get("15m"))

        # M9: News Intelligence
        evaluations["news"] = NewsFactorEvaluator.evaluate(db, canonical_sym)

        # M10: Global Market Cues
        evaluations["global_cues"] = GlobalFactorEvaluator.evaluate(db)

        # M11: Institutional Flows
        evaluations["flows"] = FlowsFactorEvaluator.evaluate(db)

        # 4. Load Active Configuration & Dynamic Renormalization
        active_weights = None
        active_thresholds = None
        min_cov = 50.0
        min_fac = 4
        cfg_ver = CONFIG_VERSION

        if db is not None:
            try:
                active_cfg = db.query(BiasEngineConfig).filter(BiasEngineConfig.is_active == True).first()
                if active_cfg:
                    active_weights = {
                        "technical": active_cfg.weight_technical,
                        "market_structure": active_cfg.weight_market_structure,
                        "options": active_cfg.weight_options,
                        "regime": active_cfg.weight_regime,
                        "news": active_cfg.weight_news,
                        "global_cues": active_cfg.weight_global_cues,
                        "flows": active_cfg.weight_flows,
                    }
                    active_thresholds = {
                        "strong_bullish": active_cfg.threshold_strong_bullish,
                        "bullish": active_cfg.threshold_bullish,
                        "bearish": active_cfg.threshold_bearish,
                        "strong_bearish": active_cfg.threshold_strong_bearish,
                    }
                    min_cov = active_cfg.min_coverage_pct
                    min_fac = active_cfg.min_required_factors
                    cfg_ver = active_cfg.config_version
            except Exception as e:
                app_logger.warning("Could not read active BiasEngineConfig: {}", e)

        (
            comb_score,
            classification,
            conviction,
            coverage_pct,
            factor_results,
            factor_breakdown,
        ) = ScoringFramework.renormalize_and_combine(
            evaluations=evaluations,
            configured_weights=active_weights,
            thresholds=active_thresholds,
            min_coverage=min_cov,
            min_factors=min_fac,
        )

        # Compute rigorous provenance and correlation summary
        data_provenance, has_simulated = ScoringFramework.determine_aggregate_provenance(list(evaluations.values()))
        correlation_summary = ScoringFramework.generate_correlation_summary(factor_results)

        # 5. Multi-Timeframe Analysis (5m, 15m, 30m, 1h, 1d)
        mtf_analysis, htf_ltf_alignment, exhaustion_warning = cls._evaluate_multi_timeframe(tf_candles)

        # 6. Generate Conditional Market Scenarios (Bullish, Bearish, Neutral)
        scenarios = cls._generate_scenarios(
            ref_price=ref_price,
            evaluations=evaluations,
            combined_score=comb_score,
        )

        # 7. Aggregate Evidence and Warnings
        bullish_ev: List[str] = []
        bearish_ev: List[str] = []
        conflicting_ev: List[str] = []
        stale_warn: List[str] = []

        for f in factor_results:
            if f.is_available:
                if f.score > 0:
                    bullish_ev.extend(f.supporting_observations[:2])
                elif f.score < 0:
                    bearish_ev.extend(f.conflicting_observations[:2])
                conflicting_ev.extend(f.conflicting_observations[2:4])
            else:
                stale_warn.append(f"Factor '{f.display_name}' unavailable: {f.missing_reason}")

        if exhaustion_warning:
            conflicting_ev.append(exhaustion_warning)

        # Market Session Awareness
        session = cls._determine_market_session(now)

        # Support & Resistance Proximity
        sr_proximity = cls._calculate_sr_proximity(ref_price, evaluations.get("market_structure"))

        # 8. Persist Immutable Historical Snapshot (with deduplication)
        snapshot_id = None
        if persist and db is not None:
            try:
                # Deduplication: reuse snapshot if identical evaluation occurred within last 30 seconds
                recent_cutoff = now - timedelta(seconds=30)
                existing = (
                    db.query(MarketBiasSnapshot)
                    .filter(
                        MarketBiasSnapshot.symbol == canonical_sym,
                        MarketBiasSnapshot.timeframe == timeframe,
                        MarketBiasSnapshot.evaluation_timestamp >= recent_cutoff,
                        MarketBiasSnapshot.reference_price == ref_price,
                        MarketBiasSnapshot.combined_score == comb_score,
                    )
                    .order_by(desc(MarketBiasSnapshot.evaluation_timestamp))
                    .first()
                )
                if existing:
                    snapshot_id = existing.id
                else:
                    scores_dict = {f.factor_name: f.score for f in factor_results}
                    weights_dict = {f.factor_name: f.normalized_weight for f in factor_results}
                    details_dict = {f.factor_name: f.metrics for f in factor_results}

                    snap = MarketBiasSnapshot(
                        symbol=canonical_sym,
                        instrument_key=instrument_key,
                        timeframe=timeframe,
                        market_session=session,
                        combined_score=comb_score,
                        bias_classification=classification,
                        heuristic_conviction=conviction,
                        coverage_pct=coverage_pct,
                        factor_scores_json=json.dumps(scores_dict),
                        factor_weights_json=json.dumps(weights_dict),
                        factor_details_json=json.dumps(details_dict),
                        config_version=cfg_ver,
                        reference_price=ref_price,
                        timeframe_breakdown_json=json.dumps([m.model_dump() for m in mtf_analysis]),
                        bullish_evidence_json=json.dumps(bullish_ev),
                        bearish_evidence_json=json.dumps(bearish_ev),
                        conflicting_evidence_json=json.dumps(conflicting_ev),
                        stale_warnings_json=json.dumps(stale_warn),
                        scenarios_json=json.dumps({k: v.model_dump() for k, v in scenarios.items()}),
                        is_simulated=has_simulated,
                        data_provenance=data_provenance,
                        evaluation_timestamp=now,
                    )
                    db.add(snap)
                    db.commit()
                    snapshot_id = snap.id
            except Exception as exc:
                app_logger.warning("Could not persist MarketBiasSnapshot: {}", exc)
                db.rollback()

        return MarketBiasEvaluationResponse(
            id=snapshot_id,
            symbol=canonical_sym,
            instrument_key=instrument_key,
            reference_price=ref_price,
            market_session=session,
            combined_score=comb_score,
            bias_classification=classification,
            heuristic_conviction=conviction,
            coverage_pct=coverage_pct,
            factors=factor_results,
            factor_breakdown=factor_breakdown,
            multi_timeframe_analysis=mtf_analysis,
            htf_ltf_alignment=htf_ltf_alignment,
            trend_exhaustion_warning=exhaustion_warning,
            support_resistance_proximity=sr_proximity,
            scenarios=scenarios,
            bullish_evidence=bullish_ev,
            bearish_evidence=bearish_ev,
            conflicting_evidence=conflicting_ev,
            stale_warnings=stale_warn,
            is_simulated=has_simulated,
            data_provenance=data_provenance,
            correlation_summary=correlation_summary,
            config_version=cfg_ver,
            evaluation_timestamp=now,
        )

    @classmethod
    def _fetch_timeframe_candles(cls, db: Session, instrument_key: str) -> Dict[str, pd.DataFrame]:
        """Loads historical candles across all 5 standard timeframes."""
        timeframes = ["5m", "15m", "30m", "1h", "1d"]
        results: Dict[str, pd.DataFrame] = {}

        for tf in timeframes:
            resp = HistoricalDataService.get_candles(
                db=db,
                instrument_key=instrument_key,
                timeframe=tf,
                page_size=100,
            )
            if resp and resp.candles:
                results[tf] = pd.DataFrame([c.model_dump() for c in resp.candles])
            else:
                # If database has no candles for this timeframe, fall back to 1m
                resp_1m = HistoricalDataService.get_candles(
                    db=db,
                    instrument_key=instrument_key,
                    timeframe="1m",
                    page_size=100,
                )
                if resp_1m and resp_1m.candles:
                    results[tf] = pd.DataFrame([c.model_dump() for c in resp_1m.candles])
                else:
                    results[tf] = pd.DataFrame()

        return results

    @classmethod
    def _evaluate_multi_timeframe(
        cls, tf_candles: Dict[str, pd.DataFrame]
    ) -> Tuple[List[TimeframeBiasSchema], str, Optional[str]]:
        """Evaluates trend and momentum across 5m, 15m, 30m, 1h, and 1d timeframes."""
        timeframes = ["5m", "15m", "30m", "1h", "1d"]
        mtf_results: List[TimeframeBiasSchema] = []
        timeframe_scores: Dict[str, float] = {}

        for tf in timeframes:
            df = tf_candles.get(tf)
            if df is not None and not df.empty and len(df) >= 10:
                tech_eval = TechnicalFactorEvaluator.evaluate(df)
                struct_eval = StructureFactorEvaluator.evaluate(df)
                tf_score = round((tech_eval.score * 0.6) + (struct_eval.score * 0.4), 1)
            else:
                tf_score = 0.0

            timeframe_scores[tf] = tf_score

            if tf_score >= 25.0:
                tf_bias = "BULLISH"
                summary = "Uptrend supported by moving average stack & positive structure"
            elif tf_score <= -25.0:
                tf_bias = "BEARISH"
                summary = "Downtrend confirmed below key moving averages & resistance"
            else:
                tf_bias = "NEUTRAL"
                summary = "Consolidating within horizontal range without directional breakout"

            mtf_results.append(
                TimeframeBiasSchema(
                    timeframe=tf,
                    score=tf_score,
                    bias=tf_bias,
                    conviction=round(abs(tf_score) / 100.0, 2),
                    summary=summary,
                    trend_alignment="CONFIRMING",
                )
            )

        # Higher Timeframe (1d, 1h) vs Lower Timeframe (5m, 15m) alignment
        htf_score = (timeframe_scores.get("1d", 0.0) + timeframe_scores.get("1h", 0.0)) / 2.0
        ltf_score = (timeframe_scores.get("5m", 0.0) + timeframe_scores.get("15m", 0.0)) / 2.0

        if htf_score >= 20.0 and ltf_score >= 20.0:
            alignment = "FULL_BULLISH"
        elif htf_score <= -20.0 and ltf_score <= -20.0:
            alignment = "FULL_BEARISH"
        elif htf_score >= 20.0 and ltf_score <= -15.0:
            alignment = "HTF_BULLISH_LTF_PULLBACK"
        elif htf_score <= -20.0 and ltf_score >= 15.0:
            alignment = "HTF_BEARISH_LTF_BOUNCE"
        else:
            alignment = "MIXED_CONFLICT"

        # Trend exhaustion detection (explicitly labeled caution, NOT a predictive reversal call)
        exhaustion_warning = None
        if htf_score >= 50.0 and ltf_score < 0.0:
            exhaustion_warning = "CAUTION: Higher timeframe bullish momentum shows micro-exhaustion on lower timeframes (caution only: not a predictive reversal call)"
        elif htf_score <= -50.0 and ltf_score > 0.0:
            exhaustion_warning = "CAUTION: Higher timeframe bearish momentum shows oversold bounce on lower timeframes (caution only: not a predictive reversal call)"

        return mtf_results, alignment, exhaustion_warning

    @classmethod
    def _generate_scenarios(
        cls,
        ref_price: float,
        evaluations: Dict[str, FactorEvaluation],
        combined_score: float,
    ) -> Dict[str, MarketScenarioSchema]:
        """Generates conditional Bullish, Bearish, and Neutral market scenarios."""
        struct = evaluations.get("market_structure")
        options = evaluations.get("options")

        # Determine key levels
        pdh = struct.metrics.get("pdh") if struct else None
        pdl = struct.metrics.get("pdl") if struct else None
        r1 = struct.metrics.get("r1") if struct else None
        s1 = struct.metrics.get("s1") if struct else None
        call_wall = options.metrics.get("call_wall") if options else None
        put_wall = options.metrics.get("put_wall") if options else None

        breakout_lvl = round(min(filter(None, [pdh, r1, call_wall, ref_price * 1.008])), 1)
        breakdown_lvl = round(max(filter(None, [pdl, s1, put_wall, ref_price * 0.992])), 1)

        bullish = MarketScenarioSchema(
            scenario_type="BULLISH",
            title="Upside Breakout & Continuation Path",
            trigger_conditions=[
                f"Sustained 15-min price close above resistance level at {breakout_lvl:,.1f}",
                "Volume expansion exceeding 1.25x 20-period moving average",
            ],
            confirmation_requirements=[
                "Fast 9 EMA holding above 20 EMA on 15-minute timeframe",
                "Option Put writing expanding with PCR(OI) remaining >= 1.05 (Note: Heuristic rule — Options positioning provides derivative context only and cannot alone confirm an underlying breakout without sustained price acceptance above resistance and volume confirmation)",
            ],
            breakout_level=breakout_lvl,
            invalidating_conditions=[
                f"Drop back and acceptance below intraday VWAP or {ref_price:,.1f}",
                "Surge in India VIX > 17.5 signaling sudden hedging spike",
                "Immediate volume collapse on breakout attempt",
            ],
        )

        bearish = MarketScenarioSchema(
            scenario_type="BEARISH",
            title="Downside Breakdown & Distribution Path",
            trigger_conditions=[
                f"Decisive break and 15-min price close below support at {breakdown_lvl:,.1f}",
                "Failure to reclaim opening range low with volume >= 1.20x 20-period average",
            ],
            confirmation_requirements=[
                "Price sustained below 50 EMA on 30-minute timeframe",
                "Call Wall shifting lower with PCR(OI) <= 0.85 (Note: Heuristic rule — Options positioning provides derivative context only and cannot alone confirm an underlying breakdown without sustained price breakdown and volume confirmation)",
            ],
            breakdown_level=breakdown_lvl,
            invalidating_conditions=[
                f"Sharp reversal and reclaim above {ref_price:,.1f} with institutional absorption",
                "FII net cash flows turning positive intraday",
                "Quick reclaim of breakdown level within 2 subsequent candles",
            ],
        )

        neutral = MarketScenarioSchema(
            scenario_type="NEUTRAL",
            title="Rangebound Mean-Reversion & Theta Decay Path",
            trigger_conditions=[
                f"Price oscillating between support ({breakdown_lvl:,.1f}) and resistance ({breakout_lvl:,.1f})",
                "ADX < 20 indicating absence of strong directional trending impulse",
            ],
            confirmation_requirements=[
                "PCR(OI) holding steady in neutral zone (0.90 to 1.10)",
                "Bollinger Bandwidth contracting into consolidation squeeze",
            ],
            range_bounds={"lower_bound": breakdown_lvl, "upper_bound": breakout_lvl},
            invalidating_conditions=[
                f"High-volume breakout outside the {breakdown_lvl:,.1f} - {breakout_lvl:,.1f} boundaries",
                "Sudden expansion in ATR > 1.5x 14-period average",
            ],
        )

        return {"BULLISH": bullish, "BEARISH": bearish, "NEUTRAL": neutral}

    @classmethod
    def _calculate_sr_proximity(
        cls, ref_price: float, struct_eval: Optional[FactorEvaluation]
    ) -> Dict[str, Any]:
        """Calculates percentage distances to nearest key horizontal levels."""
        if not struct_eval or not struct_eval.metrics:
            return {"nearest_support_pct": None, "nearest_resistance_pct": None}

        m = struct_eval.metrics
        pdh = m.get("pdh")
        pdl = m.get("pdl")
        r1 = m.get("r1")
        s1 = m.get("s1")

        resistances = [r for r in [pdh, r1] if r and r > ref_price]
        supports = [s for s in [pdl, s1] if s and s < ref_price]

        nearest_res = min(resistances) if resistances else None
        nearest_sup = max(supports) if supports else None

        return {
            "nearest_resistance": nearest_res,
            "dist_resistance_pct": round((nearest_res - ref_price) / ref_price * 100.0, 2) if nearest_res else None,
            "nearest_support": nearest_sup,
            "dist_support_pct": round((ref_price - nearest_sup) / ref_price * 100.0, 2) if nearest_sup else None,
        }

    @classmethod
    def _determine_market_session(cls, dt: datetime) -> str:
        """Categorizes Indian standard market hours (IST = UTC + 5:30)."""
        # UTC + 5:30
        ist_hour = (dt.hour + 5 + ((dt.minute + 30) // 60)) % 24
        ist_minute = (dt.minute + 30) % 60

        time_val = ist_hour * 100 + ist_minute

        if 900 <= time_val < 915:
            return "PRE_MARKET"
        elif 915 <= time_val <= 1530:
            return "REGULAR"
        elif 1530 < time_val <= 1600:
            return "POST_MARKET"
        else:
            return "CLOSED"
