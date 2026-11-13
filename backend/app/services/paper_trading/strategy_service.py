"""
Strategy Management Service (Phase 11: Strategy Builder).
Provides full CRUD, versioning, duplication, archiving, and configuration validation
for configurable trading strategies.
Pre-seeds baseline reference strategies for Indian indices (NIFTY 50, BANK NIFTY).
"""

import json
import uuid
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.app.core.logging import app_logger
from backend.app.core.exceptions import ResourceNotFoundError, BadRequestError
from backend.app.models.paper_trading import Strategy, StrategyVersion
from backend.app.schemas.paper_trading import (
    StrategyCreate,
    StrategyUpdate,
    StrategyDuplicateRequest,
    StrategyResponse,
    StrategyVersionResponse,
    StrategyParametersSchema,
)

BASELINE_STRATEGIES = [
    {
        "strategy_id": "MOMENTUM_CPR_BREAKOUT",
        "name": "Momentum CPR Breakout",
        "description": "Trades high-momentum breakouts outside Central Pivot Range (CPR) with RSI confirmation and directional bias.",
        "applicable_instruments": ["NIFTY 50", "BANK NIFTY"],
        "timeframe": "15m",
        "market_segment": "NSE_EQUITY_INTRADAY",
        "parameters": {
            "indicator_conditions": {
                "rsi_period": 14,
                "rsi_bullish_min": 54.0,
                "rsi_bearish_max": 46.0,
                "ema_fast": 9,
                "ema_slow": 21,
                "vwap_confirmation": True,
            },
            "market_structure": {
                "cpr_breakout": True,
                "pivot_confluence": True,
                "require_candle_pattern": False,
            },
            "options_analytics": {
                "min_pcr_bullish": 0.9,
                "max_pcr_bearish": 0.8,
                "fade_oi_walls": False,
            },
            "market_bias_threshold": 15.0,
            "min_conviction_threshold": 60.0,
            "stop_loss_type": "PIVOT_LEVEL",
            "stop_loss_value": 30.0,
            "target_type": "RISK_REWARD_RATIO",
            "target_value": 2.0,
            "trailing_stop_enabled": True,
            "trailing_stop_activation": 30.0,
            "trailing_stop_distance": 15.0,
            "partial_exit_enabled": False,
            "partial_exit_ratio": 0.5,
            "max_holding_bars": 16,
            "session_start_time": "09:20",
            "session_end_time": "15:15",
            "max_daily_trades": 3,
            "max_risk_per_trade_inr": 5000.0,
            "max_position_size_lots": 2,
            "freeze_quantity": 1800,
        },
    },
    {
        "strategy_id": "MEAN_REVERSION_WALL_FADE",
        "name": "Mean Reversion Wall Fade",
        "description": "Fades extreme boundary tests near maximum call and put open interest walls in neutral or rangebound regimes.",
        "applicable_instruments": ["NIFTY 50"],
        "timeframe": "15m",
        "market_segment": "NSE_EQUITY_INTRADAY",
        "parameters": {
            "indicator_conditions": {
                "rsi_period": 14,
                "rsi_overbought": 70.0,
                "rsi_oversold": 30.0,
                "ema_fast": 9,
                "ema_slow": 21,
                "vwap_confirmation": False,
            },
            "market_structure": {
                "cpr_breakout": False,
                "range_fade": True,
                "require_candle_pattern": True,
            },
            "options_analytics": {
                "fade_oi_walls": True,
                "wall_buffer_pct": 0.003,
            },
            "market_bias_threshold": 0.0,
            "min_conviction_threshold": 55.0,
            "stop_loss_type": "FIXED_POINTS",
            "stop_loss_value": 25.0,
            "target_type": "RISK_REWARD_RATIO",
            "target_value": 1.5,
            "trailing_stop_enabled": False,
            "trailing_stop_activation": 0.0,
            "trailing_stop_distance": 0.0,
            "partial_exit_enabled": False,
            "partial_exit_ratio": 0.5,
            "max_holding_bars": 12,
            "session_start_time": "09:30",
            "session_end_time": "15:00",
            "max_daily_trades": 2,
            "max_risk_per_trade_inr": 4000.0,
            "max_position_size_lots": 1,
            "freeze_quantity": 1800,
        },
    },
    {
        "strategy_id": "VWAP_TREND_PULLBACK",
        "name": "VWAP Trend Pullback",
        "description": "Captures high-probability trend retests into VWAP and short EMAs in strong directional regimes.",
        "applicable_instruments": ["BANK NIFTY", "NIFTY 50"],
        "timeframe": "5m",
        "market_segment": "NSE_EQUITY_INTRADAY",
        "parameters": {
            "indicator_conditions": {
                "rsi_period": 14,
                "rsi_bullish_min": 50.0,
                "rsi_bearish_max": 50.0,
                "ema_fast": 9,
                "ema_slow": 21,
                "vwap_confirmation": True,
                "vwap_pullback": True,
            },
            "market_structure": {
                "cpr_breakout": False,
                "higher_highs_higher_lows": True,
                "require_candle_pattern": False,
            },
            "options_analytics": {
                "min_pcr_bullish": 1.0,
                "max_pcr_bearish": 0.75,
                "fade_oi_walls": False,
            },
            "market_bias_threshold": 25.0,
            "min_conviction_threshold": 65.0,
            "stop_loss_type": "ATR_MULTIPLE",
            "stop_loss_value": 1.5,
            "target_type": "RISK_REWARD_RATIO",
            "target_value": 2.5,
            "trailing_stop_enabled": True,
            "trailing_stop_activation": 40.0,
            "trailing_stop_distance": 20.0,
            "partial_exit_enabled": True,
            "partial_exit_ratio": 0.5,
            "max_holding_bars": 24,
            "session_start_time": "09:20",
            "session_end_time": "15:10",
            "max_daily_trades": 4,
            "max_risk_per_trade_inr": 6000.0,
            "max_position_size_lots": 2,
            "freeze_quantity": 900,
        },
    },
]


class StrategyService:
    """Provides strategy management, versioning, duplication and baseline seeding."""

    @classmethod
    def seed_strategies_if_empty(cls, db: Session) -> None:
        """Seeds initial baseline strategies if database is empty."""
        existing = db.query(Strategy).first()
        if existing:
            return

        app_logger.info("Seeding Phase 11 baseline strategies...")
        now = datetime.now(timezone.utc)
        for base in BASELINE_STRATEGIES:
            strat = Strategy(
                strategy_id=base["strategy_id"],
                name=base["name"],
                description=base["description"],
                applicable_instruments=json.dumps(base["applicable_instruments"]),
                timeframe=base["timeframe"],
                market_segment=base["market_segment"],
                is_active=True,
                is_archived=False,
                active_version=1,
                created_at=now,
                updated_at=now,
            )
            db.add(strat)

            version = StrategyVersion(
                strategy_id=base["strategy_id"],
                version_number=1,
                parameters_json=json.dumps(base["parameters"]),
                changelog="Baseline seed",
                created_at=now,
            )
            db.add(version)

        db.commit()
        app_logger.info("Phase 11 baseline strategies seeded successfully.")

    @classmethod
    def create_strategy(cls, db: Session, payload: StrategyCreate) -> StrategyResponse:
        """Creates a new user-defined strategy with version 1."""
        strategy_id = payload.strategy_id or f"strat_{uuid.uuid4().hex[:8]}"

        existing = db.query(Strategy).filter(Strategy.strategy_id == strategy_id).first()
        if existing:
            raise BadRequestError(f"Strategy ID '{strategy_id}' already exists.")

        now = datetime.now(timezone.utc)
        params_dict = payload.parameters.model_dump()

        strat = Strategy(
            strategy_id=strategy_id,
            name=payload.name,
            description=payload.description,
            applicable_instruments=json.dumps(payload.applicable_instruments),
            timeframe=payload.timeframe,
            market_segment=payload.market_segment,
            is_active=payload.is_active,
            is_archived=False,
            active_version=1,
            created_at=now,
            updated_at=now,
        )
        db.add(strat)

        version = StrategyVersion(
            strategy_id=strategy_id,
            version_number=1,
            parameters_json=json.dumps(params_dict),
            changelog="Initial creation",
            created_at=now,
        )
        db.add(version)
        db.commit()
        db.refresh(strat)

        return cls._to_response(strat, params_dict)

    @classmethod
    def update_strategy(cls, db: Session, strategy_id: str, payload: StrategyUpdate) -> StrategyResponse:
        """Updates strategy configuration; bumps version number if parameters are modified."""
        strat = db.query(Strategy).filter(Strategy.strategy_id == strategy_id).first()
        if not strat:
            raise ResourceNotFoundError(f"Strategy '{strategy_id}' not found.")

        now = datetime.now(timezone.utc)
        if payload.name is not None:
            strat.name = payload.name
        if payload.description is not None:
            strat.description = payload.description
        if payload.applicable_instruments is not None:
            strat.applicable_instruments = json.dumps(payload.applicable_instruments)
        if payload.timeframe is not None:
            strat.timeframe = payload.timeframe
        if payload.market_segment is not None:
            strat.market_segment = payload.market_segment
        if payload.is_active is not None:
            strat.is_active = payload.is_active
        if payload.is_archived is not None:
            strat.is_archived = payload.is_archived

        # If parameters changed, create new version snapshot
        active_params: Dict[str, Any] = {}
        if payload.parameters is not None:
            new_params = payload.parameters.model_dump()
            strat.active_version += 1
            new_version = StrategyVersion(
                strategy_id=strategy_id,
                version_number=strat.active_version,
                parameters_json=json.dumps(new_params),
                changelog=payload.changelog or f"Updated to version {strat.active_version}",
                created_at=now,
            )
            db.add(new_version)
            active_params = new_params
        else:
            latest_v = (
                db.query(StrategyVersion)
                .filter(StrategyVersion.strategy_id == strategy_id, StrategyVersion.version_number == strat.active_version)
                .first()
            )
            active_params = json.loads(latest_v.parameters_json) if latest_v else {}

        strat.updated_at = now
        db.commit()
        db.refresh(strat)
        return cls._to_response(strat, active_params)

    @classmethod
    def duplicate_strategy(cls, db: Session, strategy_id: str, payload: StrategyDuplicateRequest) -> StrategyResponse:
        """Duplicates an existing strategy with a new ID and name."""
        source = db.query(Strategy).filter(Strategy.strategy_id == strategy_id).first()
        if not source:
            raise ResourceNotFoundError(f"Source strategy '{strategy_id}' not found.")

        new_strat_id = payload.new_strategy_id or f"strat_{uuid.uuid4().hex[:8]}"
        existing = db.query(Strategy).filter(Strategy.strategy_id == new_strat_id).first()
        if existing:
            raise BadRequestError(f"Target Strategy ID '{new_strat_id}' already exists.")

        latest_v = (
            db.query(StrategyVersion)
            .filter(StrategyVersion.strategy_id == strategy_id, StrategyVersion.version_number == source.active_version)
            .first()
        )
        params_json = latest_v.parameters_json if latest_v else "{}"

        now = datetime.now(timezone.utc)
        new_strat = Strategy(
            strategy_id=new_strat_id,
            name=payload.new_name,
            description=payload.description or f"Copy of {source.name}",
            applicable_instruments=source.applicable_instruments,
            timeframe=source.timeframe,
            market_segment=source.market_segment,
            is_active=True,
            is_archived=False,
            active_version=1,
            created_at=now,
            updated_at=now,
        )
        db.add(new_strat)

        new_v = StrategyVersion(
            strategy_id=new_strat_id,
            version_number=1,
            parameters_json=params_json,
            changelog=f"Duplicated from {strategy_id} v{source.active_version}",
            created_at=now,
        )
        db.add(new_v)
        db.commit()
        db.refresh(new_strat)

        return cls._to_response(new_strat, json.loads(params_json))

    @classmethod
    def archive_strategy(cls, db: Session, strategy_id: str) -> StrategyResponse:
        """Archives a strategy (soft-delete)."""
        strat = db.query(Strategy).filter(Strategy.strategy_id == strategy_id).first()
        if not strat:
            raise ResourceNotFoundError(f"Strategy '{strategy_id}' not found.")
        strat.is_archived = True
        strat.is_active = False
        strat.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(strat)
        return cls.get_strategy(db, strategy_id)

    @classmethod
    def get_strategy(cls, db: Session, strategy_id: str) -> StrategyResponse:
        """Fetches a single strategy with active version parameters."""
        strat = db.query(Strategy).filter(Strategy.strategy_id == strategy_id).first()
        if not strat:
            raise ResourceNotFoundError(f"Strategy '{strategy_id}' not found.")

        v = (
            db.query(StrategyVersion)
            .filter(StrategyVersion.strategy_id == strategy_id, StrategyVersion.version_number == strat.active_version)
            .first()
        )
        params = json.loads(v.parameters_json) if v else {}
        return cls._to_response(strat, params)

    @classmethod
    def list_strategies(cls, db: Session, include_archived: bool = False) -> List[StrategyResponse]:
        """Lists configured strategies."""
        query = db.query(Strategy)
        if not include_archived:
            query = query.filter(Strategy.is_archived == False)
        strats = query.order_by(Strategy.name).all()

        results: List[StrategyResponse] = []
        for s in strats:
            v = (
                db.query(StrategyVersion)
                .filter(StrategyVersion.strategy_id == s.strategy_id, StrategyVersion.version_number == s.active_version)
                .first()
            )
            params = json.loads(v.parameters_json) if v else {}
            results.append(cls._to_response(s, params))
        return results

    @classmethod
    def get_strategy_versions(cls, db: Session, strategy_id: str) -> List[StrategyVersionResponse]:
        """Returns all historical version records for a strategy."""
        versions = (
            db.query(StrategyVersion)
            .filter(StrategyVersion.strategy_id == strategy_id)
            .order_by(desc(StrategyVersion.version_number))
            .all()
        )
        return [
            StrategyVersionResponse(
                id=v.id,
                strategy_id=v.strategy_id,
                version_number=v.version_number,
                parameters=json.loads(v.parameters_json),
                changelog=v.changelog,
                created_at=v.created_at,
            )
            for v in versions
        ]

    @classmethod
    def _to_response(cls, strat: Strategy, params: Dict[str, Any]) -> StrategyResponse:
        instruments = []
        try:
            instruments = json.loads(strat.applicable_instruments)
        except Exception:
            instruments = ["NIFTY 50"]
        return StrategyResponse(
            id=strat.id,
            strategy_id=strat.strategy_id,
            name=strat.name,
            description=strat.description,
            applicable_instruments=instruments,
            timeframe=strat.timeframe,
            market_segment=strat.market_segment,
            is_active=strat.is_active,
            is_archived=strat.is_archived,
            active_version=strat.active_version,
            parameters=params,
            created_at=strat.created_at,
            updated_at=strat.updated_at,
        )
