"""
Market Bias Service.
Provides high-level orchestration, database querying, snapshot history retrieval,
configuration management, and Module 12 system telemetry.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.app.models.market_bias import MarketBiasSnapshot, BiasEngineConfig
from backend.app.models.system import ModuleStatus
from backend.app.schemas.market_bias import (
    MarketBiasEvaluationResponse,
    MarketBiasHistoryItem,
    MarketBiasHistoryResponse,
    BiasConfigSchema,
    BiasSystemStatusResponse,
    TimeframeBiasSchema,
    MarketScenarioSchema,
    FactorResultSchema,
)
from backend.app.services.market_bias.bias_engine import MarketBiasEngine
from backend.app.services.market_bias.scoring_framework import (
    DEFAULT_WEIGHTS,
    DEFAULT_THRESHOLDS,
    MIN_COVERAGE_PCT,
    MIN_REQUIRED_FACTORS,
    CONFIG_VERSION,
)
from backend.app.core.logging import app_logger


class MarketBiasService:
    """Business logic and persistence layer for Module 12 (Market Bias Engine)."""

    @classmethod
    def seed_bias_if_empty(cls, db: Session) -> None:
        """Seeds initial default configuration, evaluates baseline benchmarks, and marks Module 12 operational."""
        try:
            # 1. Seed Active Configuration
            config_count = db.query(BiasEngineConfig).count()
            if config_count == 0:
                app_logger.info("Seeding initial Market Bias Engine configuration (v{})...", CONFIG_VERSION)
                cfg = BiasEngineConfig(
                    config_version=CONFIG_VERSION,
                    name="Default Multi-Factor Indian Equity Profile",
                    description="Conservative multi-factor model balancing technicals, structure, options, news, global cues, and institutional flows.",
                    is_active=True,
                    weight_technical=DEFAULT_WEIGHTS["technical"],
                    weight_market_structure=DEFAULT_WEIGHTS["market_structure"],
                    weight_options=DEFAULT_WEIGHTS["options"],
                    weight_regime=DEFAULT_WEIGHTS["regime"],
                    weight_news=DEFAULT_WEIGHTS["news"],
                    weight_global_cues=DEFAULT_WEIGHTS["global_cues"],
                    weight_flows=DEFAULT_WEIGHTS["flows"],
                    threshold_strong_bullish=DEFAULT_THRESHOLDS["strong_bullish"],
                    threshold_bullish=DEFAULT_THRESHOLDS["bullish"],
                    threshold_bearish=DEFAULT_THRESHOLDS["bearish"],
                    threshold_strong_bearish=DEFAULT_THRESHOLDS["strong_bearish"],
                    min_coverage_pct=MIN_COVERAGE_PCT,
                    min_required_factors=MIN_REQUIRED_FACTORS,
                )
                db.add(cfg)
                db.commit()

            # 2. Seed Baseline Snapshot Evaluations for NIFTY 50 and BANK NIFTY
            snap_count = db.query(MarketBiasSnapshot).count()
            if snap_count == 0:
                app_logger.info("Evaluating baseline directional bias snapshots...")
                MarketBiasEngine.evaluate_instrument(db, symbol="NIFTY 50", persist=True)
                MarketBiasEngine.evaluate_instrument(db, symbol="BANK NIFTY", persist=True)
                MarketBiasEngine.evaluate_instrument(db, symbol="FINNIFTY", persist=True)
                app_logger.info("Successfully evaluated and persisted baseline market bias snapshots.")

            # 3. Update Module 12 in ModuleStatus
            now = datetime.now(timezone.utc)
            mod12 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 12).first()
            if mod12:
                mod12.status = "operational"
                mod12.last_heartbeat = now
                mod12.details = "Multi-factor directional bias engine active with dynamic factor renormalization and multi-timeframe synthesis."
                db.commit()
                app_logger.info("Module 12 (Market bias engine) verified OPERATIONAL.")
        except Exception as exc:
            app_logger.error("Error during Market Bias seeding: {}", exc)
            db.rollback()

    @classmethod
    def get_latest_bias(
        cls, db: Session, symbol: str = "NIFTY 50", force_refresh: bool = False
    ) -> MarketBiasEvaluationResponse:
        """Retrieves the latest evaluated directional bias or performs a fresh evaluation."""
        if not force_refresh:
            canonical = "BANK NIFTY" if "BANK" in symbol.upper() else ("FINNIFTY" if "FIN" in symbol.upper() else "NIFTY 50")
            latest_snap = (
                db.query(MarketBiasSnapshot)
                .filter(MarketBiasSnapshot.symbol == canonical)
                .order_by(desc(MarketBiasSnapshot.evaluation_timestamp))
                .first()
            )
            if latest_snap:
                # Check age; if fresher than 15 minutes, return parsed response
                age_mins = (datetime.now(timezone.utc) - latest_snap.evaluation_timestamp.replace(tzinfo=timezone.utc)).total_seconds() / 60.0
                if age_mins < 15.0:
                    return cls.evaluate_instrument(db=db, symbol=symbol, persist=False)

        return MarketBiasEngine.evaluate_instrument(db=db, symbol=symbol, persist=True)

    @classmethod
    def evaluate_instrument(
        cls, db: Session, symbol: str = "NIFTY 50", timeframe: str = "COMPOSITE", persist: bool = True
    ) -> MarketBiasEvaluationResponse:
        """Executes a fresh multi-factor evaluation."""
        return MarketBiasEngine.evaluate_instrument(db=db, symbol=symbol, timeframe=timeframe, persist=persist)

    @classmethod
    def get_timeframes_bias(cls, db: Session, symbol: str = "NIFTY 50") -> List[TimeframeBiasSchema]:
        """Returns separate directional assessments across 5m, 15m, 30m, 1h, and 1d timeframes."""
        eval_resp = cls.get_latest_bias(db=db, symbol=symbol)
        return eval_resp.multi_timeframe_analysis

    @classmethod
    def get_scenarios(cls, db: Session, symbol: str = "NIFTY 50") -> Dict[str, MarketScenarioSchema]:
        """Returns conditional Bullish, Bearish, and Neutral market scenarios."""
        eval_resp = cls.get_latest_bias(db=db, symbol=symbol)
        return eval_resp.scenarios

    @classmethod
    def get_factors(cls, db: Session, symbol: str = "NIFTY 50") -> List[FactorResultSchema]:
        """Returns factor breakdown and individual factor contributions."""
        eval_resp = cls.get_latest_bias(db=db, symbol=symbol)
        return eval_resp.factors

    @classmethod
    def get_history(
        cls,
        db: Session,
        symbol: Optional[str] = None,
        page: int = 1,
        page_size: int = 20,
    ) -> MarketBiasHistoryResponse:
        """Retrieves paginated historical bias evaluation records."""
        query = db.query(MarketBiasSnapshot)
        if symbol:
            canonical = "BANK NIFTY" if "BANK" in symbol.upper() else ("FINNIFTY" if "FIN" in symbol.upper() else "NIFTY 50")
            query = query.filter(MarketBiasSnapshot.symbol == canonical)

        total = query.count()
        records = (
            query.order_by(desc(MarketBiasSnapshot.evaluation_timestamp))
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        return MarketBiasHistoryResponse(
            total_records=total,
            page=page,
            page_size=page_size,
            snapshots=[MarketBiasHistoryItem.model_validate(r) for r in records],
            timestamp=datetime.now(timezone.utc),
        )

    @classmethod
    def get_config(cls, db: Session) -> BiasConfigSchema:
        """Returns active scoring framework configuration profile."""
        cfg = db.query(BiasEngineConfig).filter(BiasEngineConfig.is_active == True).first()
        if not cfg:
            return BiasConfigSchema(
                config_version=CONFIG_VERSION,
                name="Default Scoring Profile",
                description="Default configuration",
                weights=DEFAULT_WEIGHTS,
                thresholds=DEFAULT_THRESHOLDS,
                min_coverage_pct=MIN_COVERAGE_PCT,
                min_required_factors=MIN_REQUIRED_FACTORS,
            )

        return BiasConfigSchema(
            config_version=cfg.config_version,
            name=cfg.name,
            description=cfg.description,
            weights={
                "technical": cfg.weight_technical,
                "market_structure": cfg.weight_market_structure,
                "options": cfg.weight_options,
                "regime": cfg.weight_regime,
                "news": cfg.weight_news,
                "global_cues": cfg.weight_global_cues,
                "flows": cfg.weight_flows,
            },
            thresholds={
                "strong_bullish": cfg.threshold_strong_bullish,
                "bullish": cfg.threshold_bullish,
                "bearish": cfg.threshold_bearish,
                "strong_bearish": cfg.threshold_strong_bearish,
            },
            min_coverage_pct=cfg.min_coverage_pct,
            min_required_factors=cfg.min_required_factors,
        )

    @classmethod
    def get_system_status(cls, db: Session) -> BiasSystemStatusResponse:
        """Telemetry status for Module 12."""
        mod12 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 12).first()
        total_evals = db.query(MarketBiasSnapshot).count()
        latest = db.query(MarketBiasSnapshot).order_by(desc(MarketBiasSnapshot.evaluation_timestamp)).first()

        freshness_verdict = "FRESH"
        if latest and latest.evaluation_timestamp:
            ts = latest.evaluation_timestamp
            if ts.tzinfo is None:
                ts = ts.replace(tzinfo=timezone.utc)
            age_hours = (datetime.now(timezone.utc) - ts).total_seconds() / 3600.0
            if age_hours > 24.0:
                freshness_verdict = "STALE"
            elif age_hours > 6.0:
                freshness_verdict = "DEGRADED"

        return BiasSystemStatusResponse(
            module_12_status=mod12.status if mod12 else "ready",
            supported_instruments=["NIFTY 50", "BANK NIFTY", "FINNIFTY"],
            active_config_version=CONFIG_VERSION,
            total_evaluations=total_evals,
            last_evaluation_timestamp=latest.evaluation_timestamp if latest else None,
            freshness_verdict=freshness_verdict,
            timestamp=datetime.now(timezone.utc),
        )
