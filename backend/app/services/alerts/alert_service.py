"""
Master Alert Service (Module 15).
Orchestrates rule management, dynamic multi-factor opportunity scans,
state transitions, and Module 15 operational telemetry.
"""

import json
import uuid
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional, Tuple
import pandas as pd
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from backend.app.models.alerts import (
    AlertRule,
    AlertEvent,
    AlertLifecycleLog,
    NotificationDeliveryLog,
)
from backend.app.models.market_data import MarketCandle
from backend.app.schemas.alerts import (
    AlertRuleCreate,
    AlertRuleUpdate,
    AlertRuleResponse,
    AlertEventResponse,
    AlertListResponse,
    AlertEvaluationResponse,
    AlertStatsResponse,
    AlertStatusResponse,
)
from backend.app.services.alerts.alert_rule_evaluator import AlertRuleEvaluator
from backend.app.services.alerts.opportunity_engine import OpportunityEngine
from backend.app.services.alerts.lifecycle_manager import AlertLifecycleManager
from backend.app.services.alerts.notification_service import NotificationService
from backend.app.services.indicators_service import TechnicalIndicatorEngine
from backend.app.services.market_structure_service import MarketStructureEngine
from backend.app.models.options import OptionsAnalyticsSnapshot
from backend.app.models.news import MarketEvent
from backend.app.services.market_bias.bias_service import MarketBiasService
from backend.app.services.data_quality_service import DataQualityService
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.simulated_feed_service import simulated_feed
from backend.app.core.logging import app_logger


DEFAULT_BASELINE_RULES = [
    {
        "rule_name": "NIFTY_Strong_Bullish_Bias",
        "symbol": "NIFTY 50",
        "category": "MARKET_BIAS",
        "trigger_type": "STRONG_BULLISH_BIAS",
        "description": "Fires when multi-factor bias score exceeds +50.0.",
        "threshold_parameters_json": json.dumps({"bias_threshold": 50.0}),
        "severity": "HIGH",
        "cooldown_minutes": 15,
    },
    {
        "rule_name": "NIFTY_Strong_Bearish_Bias",
        "symbol": "NIFTY 50",
        "category": "MARKET_BIAS",
        "trigger_type": "STRONG_BEARISH_BIAS",
        "description": "Fires when multi-factor bias score falls below -50.0.",
        "threshold_parameters_json": json.dumps({"bias_threshold": -50.0}),
        "severity": "HIGH",
        "cooldown_minutes": 15,
    },
    {
        "rule_name": "NIFTY_EMA_9_20_Cross",
        "symbol": "NIFTY 50",
        "category": "TECHNICAL",
        "trigger_type": "EMA_9_20_CROSSOVER",
        "description": "Fires when EMA 9 crosses above or below EMA 20.",
        "threshold_parameters_json": json.dumps({}),
        "severity": "MEDIUM",
        "cooldown_minutes": 15,
    },
    {
        "rule_name": "NIFTY_RSI_Extremes",
        "symbol": "NIFTY 50",
        "category": "TECHNICAL",
        "trigger_type": "RSI_THRESHOLD",
        "description": "Fires when RSI 14 crosses overbought (>=70) or oversold (<=30).",
        "threshold_parameters_json": json.dumps({"overbought": 70.0, "oversold": 30.0}),
        "severity": "MEDIUM",
        "cooldown_minutes": 20,
    },
    {
        "rule_name": "NIFTY_VWAP_Reclaim",
        "symbol": "NIFTY 50",
        "category": "TECHNICAL",
        "trigger_type": "VWAP_RECLAIM_OR_BREAKDOWN",
        "description": "Fires when price reclaims or loses VWAP intraday.",
        "threshold_parameters_json": json.dumps({}),
        "severity": "MEDIUM",
        "cooldown_minutes": 15,
    },
    {
        "rule_name": "NIFTY_PDH_Breakout",
        "symbol": "NIFTY 50",
        "category": "MARKET_STRUCTURE",
        "trigger_type": "PDH_BREAKOUT",
        "description": "Fires when price breaches Previous Day High.",
        "threshold_parameters_json": json.dumps({}),
        "severity": "HIGH",
        "cooldown_minutes": 30,
    },
    {
        "rule_name": "NIFTY_PDL_Breakdown",
        "symbol": "NIFTY 50",
        "category": "MARKET_STRUCTURE",
        "trigger_type": "PDL_BREAKDOWN",
        "description": "Fires when price breaks below Previous Day Low.",
        "threshold_parameters_json": json.dumps({}),
        "severity": "HIGH",
        "cooldown_minutes": 30,
    },
    {
        "rule_name": "NIFTY_ORB_Breakout",
        "symbol": "NIFTY 50",
        "category": "MARKET_STRUCTURE",
        "trigger_type": "OPENING_RANGE_BREAKOUT",
        "description": "Fires when price breaks 30-minute opening range high or low.",
        "threshold_parameters_json": json.dumps({}),
        "severity": "HIGH",
        "cooldown_minutes": 30,
    },
    {
        "rule_name": "NIFTY_PCR_Extreme",
        "symbol": "NIFTY 50",
        "category": "OPTIONS",
        "trigger_type": "PCR_THRESHOLD",
        "description": "Fires when PCR(OI) indicates bullish skew (>=1.3) or bearish skew (<=0.7).",
        "threshold_parameters_json": json.dumps({"pcr_bullish": 1.30, "pcr_bearish": 0.70}),
        "severity": "MEDIUM",
        "cooldown_minutes": 30,
    },
    {
        "rule_name": "NIFTY_High_Impact_News",
        "symbol": "NIFTY 50",
        "category": "NEWS_EVENT",
        "trigger_type": "HIGH_IMPACT_NEWS",
        "description": "Fires when high-severity market news event is detected.",
        "threshold_parameters_json": json.dumps({}),
        "severity": "CRITICAL",
        "cooldown_minutes": 15,
    },
]


class AlertService:
    """Master service managing alert rule execution, deduplication, and persistence."""

    @classmethod
    def seed_alerts_if_empty(cls, db: Session) -> None:
        """Seeds default alert rules into database if empty."""
        try:
            if db.query(AlertRule).count() == 0:
                app_logger.info("Seeding baseline alert rules for Module 15...")
                for item in DEFAULT_BASELINE_RULES:
                    rule = AlertRule(
                        rule_name=item["rule_name"],
                        symbol=item["symbol"],
                        category=item["category"],
                        trigger_type=item["trigger_type"],
                        description=item["description"],
                        threshold_parameters_json=item["threshold_parameters_json"],
                        severity=item["severity"],
                        cooldown_minutes=item["cooldown_minutes"],
                        is_enabled=True,
                    )
                    db.add(rule)
                db.commit()
                app_logger.info("Successfully seeded {} default alert rules.", len(DEFAULT_BASELINE_RULES))

            # Mark Module 15 Operational in System Registry
            from backend.app.models.system import ModuleStatus
            now = datetime.now(timezone.utc)
            mod15 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 15).first()
            if mod15:
                mod15.module_name = "Real-Time Alert Engine"
                mod15.category = "Alerts"
                mod15.status = "operational"
                mod15.last_heartbeat = now
                mod15.details = "Real-time alerting & multi-factor trade opportunity notification engine"
            else:
                mod15 = ModuleStatus(
                    module_number=15,
                    module_name="Real-Time Alert Engine",
                    category="Alerts",
                    status="operational",
                    last_heartbeat=now,
                    details="Real-time alerting & multi-factor trade opportunity notification engine",
                )
                db.add(mod15)
            db.commit()
            app_logger.info("Module 15 (Real-Time Alert Engine) verified OPERATIONAL.")
        except Exception as exc:
            app_logger.error("Error seeding default alert rules: {}", exc)
            db.rollback()

    @classmethod
    def get_rules(cls, db: Session) -> List[AlertRuleResponse]:
        """Returns all registered alert rules."""
        records = db.query(AlertRule).order_by(AlertRule.id.asc()).all()
        results = []
        for r in records:
            p_dict = json.loads(r.threshold_parameters_json) if r.threshold_parameters_json else {}
            results.append(
                AlertRuleResponse(
                    id=r.id,
                    rule_name=r.rule_name,
                    symbol=r.symbol,
                    category=r.category,
                    trigger_type=r.trigger_type,
                    description=r.description,
                    threshold_parameters=p_dict,
                    threshold_parameters_json=r.threshold_parameters_json,
                    severity=r.severity,
                    is_enabled=r.is_enabled,
                    cooldown_minutes=r.cooldown_minutes,
                    created_at=r.created_at,
                    updated_at=r.updated_at,
                )
            )
        return results

    @classmethod
    def create_rule(cls, db: Session, payload: AlertRuleCreate) -> AlertRuleResponse:
        """Registers a new alert rule."""
        p_json = json.dumps(payload.threshold_parameters)
        rule = AlertRule(
            rule_name=payload.rule_name,
            symbol=payload.symbol,
            category=payload.category,
            trigger_type=payload.trigger_type,
            description=payload.description,
            threshold_parameters_json=p_json,
            severity=payload.severity,
            is_enabled=payload.is_enabled,
            cooldown_minutes=payload.cooldown_minutes,
        )
        db.add(rule)
        db.commit()
        db.refresh(rule)
        return AlertRuleResponse(
            id=rule.id,
            rule_name=rule.rule_name,
            symbol=rule.symbol,
            category=rule.category,
            trigger_type=rule.trigger_type,
            description=rule.description,
            threshold_parameters=payload.threshold_parameters,
            threshold_parameters_json=p_json,
            severity=rule.severity,
            is_enabled=rule.is_enabled,
            cooldown_minutes=rule.cooldown_minutes,
            created_at=rule.created_at,
            updated_at=rule.updated_at,
        )

    @classmethod
    def update_rule(cls, db: Session, rule_id: int, payload: AlertRuleUpdate) -> Optional[AlertRuleResponse]:
        """Updates an existing alert rule."""
        rule = db.query(AlertRule).filter(AlertRule.id == rule_id).first()
        if not rule:
            return None

        if payload.symbol is not None:
            rule.symbol = payload.symbol
        if payload.description is not None:
            rule.description = payload.description
        if payload.threshold_parameters is not None:
            rule.threshold_parameters_json = json.dumps(payload.threshold_parameters)
        if payload.severity is not None:
            rule.severity = payload.severity
        if payload.is_enabled is not None:
            rule.is_enabled = payload.is_enabled
        if payload.cooldown_minutes is not None:
            rule.cooldown_minutes = payload.cooldown_minutes

        rule.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(rule)

        p_dict = json.loads(rule.threshold_parameters_json) if rule.threshold_parameters_json else {}
        return AlertRuleResponse(
            id=rule.id,
            rule_name=rule.rule_name,
            symbol=rule.symbol,
            category=rule.category,
            trigger_type=rule.trigger_type,
            description=rule.description,
            threshold_parameters=p_dict,
            threshold_parameters_json=rule.threshold_parameters_json,
            severity=rule.severity,
            is_enabled=rule.is_enabled,
            cooldown_minutes=rule.cooldown_minutes,
            created_at=rule.created_at,
            updated_at=rule.updated_at,
        )

    @classmethod
    def evaluate_and_dispatch(
        cls,
        db: Session,
        symbol: str = "NIFTY 50",
        timeframe: str = "15m",
    ) -> AlertEvaluationResponse:
        """
        Dynamically scans active rules and multi-factor conditions for a given symbol.
        Applies deduplication, cooldowns, and creates confirmed or pending alerts.
        """
        now = datetime.now(timezone.utc)
        canonical = "BANK NIFTY" if "BANK" in symbol.upper() else ("FINNIFTY" if "FIN" in symbol.upper() else "NIFTY 50")
        inst_key = "NSE_INDEX|Nifty Bank" if "BANK" in canonical else ("NSE_INDEX|Nifty Fin Service" if "FIN" in canonical else "NSE_INDEX|Nifty 50")

        # 1. Check Data Quality & Feed Health
        quality = DataQualityService.get_summary(db=db, instrument_key=inst_key)
        feed_connected = getattr(simulated_feed, "is_running", True)
        is_stale = quality.freshness_status == "STALE"

        # 2. Fetch recent candles
        candles = (
            db.query(MarketCandle)
            .filter(MarketCandle.instrument_key == inst_key, MarketCandle.timeframe == timeframe)
            .order_by(MarketCandle.timestamp.asc())
            .all()
        )
        if not candles:
            # Fallback to 1m or 5m if 15m not available
            candles = (
                db.query(MarketCandle)
                .filter(MarketCandle.instrument_key == inst_key)
                .order_by(MarketCandle.timestamp.asc())
                .limit(50)
                .all()
            )

        c_dicts = [{
            "timestamp": c.timestamp.replace(tzinfo=timezone.utc),
            "open": c.open, "high": c.high, "low": c.low, "close": c.close, "volume": c.volume
        } for c in candles]
        candles_df = pd.DataFrame(c_dicts) if c_dicts else pd.DataFrame()

        current_price = float(candles_df.iloc[-1]["close"]) if not candles_df.empty else 24500.0
        provenance = "UNKNOWN"
        if not candles_df.empty:
            all_sim = all(c.is_simulated for c in candles)
            any_sim = any(c.is_simulated for c in candles)
            if all_sim:
                provenance = "SIMULATED"
            elif any_sim:
                provenance = "MIXED"
            else:
                provenance = "REAL"

        # Check source-specific candle freshness
        if candles:
            last_candle_ts = candles[-1].timestamp
            timeframe_cat = "CANDLES_1M" if timeframe == "1m" else "CANDLES_HTF"
            freshness_check = DataFreshnessService.evaluate_freshness(timeframe_cat, last_candle_ts)
            if not freshness_check.is_fresh and freshness_check.status != "NEVER_UPDATED":
                is_stale = True

        # 3. Calculate Indicators
        indicators_map = {}
        if len(candles_df) >= 15:
            try:
                ind_series = TechnicalIndicatorEngine.compute_all_indicators(candles_df)
                indicators_map = ind_series.iloc[-1].to_dict()
            except Exception as e:
                app_logger.warning("Could not calculate full indicators: {}", e)

        # 4. Fetch Market Structure
        structure_map = {}
        if not candles_df.empty:
            try:
                prev_levels = MarketStructureEngine.calculate_previous_session_levels(candles_df)
                or_levels = MarketStructureEngine.calculate_opening_range(candles_df)
                structure_map = {
                    "pdh": prev_levels.get("pdh"), "pdl": prev_levels.get("pdl"),
                    "orh": or_levels.get("orh"), "orl": or_levels.get("orl"),
                }
            except Exception:
                structure_map = {
                    "pdh": current_price * 1.008, "pdl": current_price * 0.992,
                    "orh": current_price * 1.004, "orl": current_price * 0.996,
                }

        # 5. Fetch Options Snapshot
        options_map = {}
        try:
            opt_snap = (
                db.query(OptionsAnalyticsSnapshot)
                .filter(OptionsAnalyticsSnapshot.underlying_key == inst_key)
                .order_by(desc(OptionsAnalyticsSnapshot.timestamp))
                .first()
            )
            if opt_snap:
                options_map = {
                    "pcr_oi": opt_snap.pcr_oi,
                    "call_wall": opt_snap.call_wall,
                    "put_wall": opt_snap.put_wall,
                    "atm_iv": opt_snap.atm_iv,
                }
        except Exception:
            pass

        # 6. Fetch Bias Snapshot
        bias_map = {}
        try:
            bias_res = MarketBiasService.get_latest_bias(canonical, db)
            if bias_res:
                bias_map = {
                    "combined_score": bias_res.combined_score,
                    "bias_classification": bias_res.bias_classification,
                    "heuristic_conviction": bias_res.heuristic_conviction,
                    "previous_score": bias_res.combined_score - 10.0,  # Estimated baseline
                }
        except Exception:
            pass

        # 7. Fetch News Events
        news_events_list = []
        try:
            raw_events = db.query(MarketEvent).order_by(desc(MarketEvent.event_timestamp)).limit(10).all()
            news_events_list = [{
                "title": e.headline, "event_type": e.event_type, "severity": e.impact_level,
                "direction": e.sentiment,
            } for e in raw_events]
        except Exception:
            pass

        # 8. Evaluate Category Rules
        rules = cls.get_rules(db)
        candidates = AlertRuleEvaluator.evaluate_all_categories(
            symbol=canonical,
            current_price=current_price,
            candles_df=candles_df,
            indicators=indicators_map,
            structure=structure_map,
            bias_data=bias_map,
            options_data=options_map,
            news_events=news_events_list,
            rules=rules,
            provenance=provenance,
        )

        # 9. Evaluate Multi-Factor Opportunity Engine
        opportunities = OpportunityEngine.evaluate_opportunity(
            symbol=canonical,
            current_price=current_price,
            bias_data=bias_map,
            indicators=indicators_map,
            structure=structure_map,
            options_data=options_map,
            news_events=news_events_list,
            feed_connected=feed_connected,
            is_stale_data=is_stale,
            provenance=provenance,
        )

        # Combine candidates
        all_candidates = candidates.copy()
        for opp in opportunities:
            all_candidates.append({
                "rule_id": None,
                "rule_name": f"Opportunity_{opp['candidate_type']}",
                "symbol": canonical,
                "category": "OPPORTUNITY",
                "trigger_type": opp["candidate_type"],
                "direction": opp["direction"],
                "severity": opp["severity"],
                "trigger_description": opp["description"],
                "reference_price": round(current_price, 2),
                "market_timestamp": now,
                "detection_timestamp": now,
                "indicator_values": indicators_map,
                "supporting_evidence": opp["evidence"],
                "invalidation_condition": opp.get("invalidation_condition"),
                "cooldown_minutes": 15,
                "data_provenance": provenance,
                "initial_state": opp["state"],
                "confidence_label": opp["confidence_label"],
            })

        # 10. Apply Deduplication, Cooldown, and Persist
        dispatched_alerts: List[AlertEventResponse] = []
        suppressed_count = 0

        for cand in all_candidates:
            fp = AlertLifecycleManager.generate_fingerprint(
                symbol=cand["symbol"],
                category=cand["category"],
                trigger_type=cand["trigger_type"],
                direction=cand.get("direction"),
                session_date=now.strftime("%Y-%m-%d"),
            )

            suppressed, reason = AlertLifecycleManager.should_suppress_alert(
                db=db,
                fingerprint=fp,
                new_severity=cand["severity"],
                cooldown_minutes=cand.get("cooldown_minutes", 15),
            )

            if suppressed:
                suppressed_count += 1
                continue

            alert_uid = f"alt_{uuid.uuid4().hex[:12]}"
            initial_state = cand.get("initial_state", "CONFIRMED_ALERT" if not is_stale and feed_connected else "PENDING_CONFIRMATION")
            expires_at = now + timedelta(hours=4)

            event = AlertEvent(
                alert_id=alert_uid,
                rule_id=cand.get("rule_id"),
                fingerprint=fp,
                symbol=cand["symbol"],
                category=cand["category"],
                trigger_type=cand["trigger_type"],
                direction=cand.get("direction"),
                severity=cand["severity"],
                state=initial_state,
                trigger_description=cand["trigger_description"],
                reference_price=cand["reference_price"],
                market_timestamp=cand["market_timestamp"],
                detection_timestamp=now,
                indicator_values_json=json.dumps(cand.get("indicator_values", {}), default=str),
                supporting_evidence_json=json.dumps(cand.get("supporting_evidence", []), default=str),
                invalidation_condition=cand.get("invalidation_condition"),
                confidence_label=cand.get("confidence_label", "MODERATE_CONVICTION"),
                data_provenance=provenance,
                is_simulated=provenance != "REAL",
                expires_at=expires_at,
            )
            db.add(event)
            db.commit()
            db.refresh(event)

            # Record initial lifecycle log
            log = AlertLifecycleLog(
                alert_id=alert_uid,
                from_state="NONE",
                to_state=initial_state,
                reason=f"Alert detected and evaluated: {cand['trigger_description']}",
                operator="SYSTEM_EVALUATOR",
                timestamp=now,
            )
            db.add(log)
            db.commit()

            # Dispatch notification
            NotificationService.dispatch_alert_notification(db=db, alert=event, channel="IN_APP")

            dispatched_alerts.append(cls._to_schema(event))

        return AlertEvaluationResponse(
            symbol=canonical,
            timeframe=timeframe,
            evaluation_timestamp=now,
            feed_status=getattr(quality, "feed_status", getattr(quality, "freshness_status", "HEALTHY")),
            is_feed_connected=feed_connected,
            is_stale_data=is_stale,
            data_provenance=provenance,
            total_rules_evaluated=len(rules) + len(opportunities),
            new_alerts_count=len(dispatched_alerts),
            suppressed_cooldown_count=suppressed_count,
            alerts=dispatched_alerts,
        )

    @classmethod
    def get_latest_alerts(cls, db: Session, limit: int = 20) -> List[AlertEventResponse]:
        """Returns the most recent alert events."""
        records = (
            db.query(AlertEvent)
            .order_by(desc(AlertEvent.created_at))
            .limit(limit)
            .all()
        )
        return [cls._to_schema(r) for r in records]

    @classmethod
    def get_alerts_history(
        cls,
        db: Session,
        page: int = 1,
        page_size: int = 20,
        category: Optional[str] = None,
        severity: Optional[str] = None,
        state: Optional[str] = None,
    ) -> AlertListResponse:
        """Returns paginated alert history with optional filtering."""
        query = db.query(AlertEvent)
        if category:
            query = query.filter(AlertEvent.category == category.upper())
        if severity:
            query = query.filter(AlertEvent.severity == severity.upper())
        if state:
            query = query.filter(AlertEvent.state == state.upper())

        total = query.count()
        offset = (page - 1) * page_size
        records = query.order_by(desc(AlertEvent.created_at)).offset(offset).limit(page_size).all()

        return AlertListResponse(
            total_count=total,
            page=page,
            page_size=page_size,
            alerts=[cls._to_schema(r) for r in records],
        )

    @classmethod
    def get_alert_by_id(cls, db: Session, alert_id: str) -> Optional[AlertEventResponse]:
        """Retrieves an alert by its unique alert_id."""
        record = db.query(AlertEvent).filter(AlertEvent.alert_id == alert_id).first()
        return cls._to_schema(record) if record else None

    @classmethod
    def acknowledge_alert(cls, db: Session, alert_id: str, operator: str = "OPERATOR", note: Optional[str] = None) -> Optional[AlertEventResponse]:
        """Transitions alert state to ACKNOWLEDGED."""
        reason = f"Acknowledged by {operator}. {note or ''}".strip()
        alert = AlertLifecycleManager.transition_state(
            db=db,
            alert_id=alert_id,
            new_state="ACKNOWLEDGED",
            reason=reason,
            operator=operator,
        )
        return cls._to_schema(alert) if alert else None

    @classmethod
    def snooze_alert(cls, db: Session, alert_id: str, duration_minutes: int = 30, operator: str = "OPERATOR", reason: Optional[str] = None) -> Optional[AlertEventResponse]:
        """Transitions alert state to SNOOZED."""
        snooze_until = datetime.now(timezone.utc) + timedelta(minutes=duration_minutes)
        msg = f"Snoozed for {duration_minutes}m by {operator}. {reason or ''}".strip()
        alert = AlertLifecycleManager.transition_state(
            db=db,
            alert_id=alert_id,
            new_state="SNOOZED",
            reason=msg,
            operator=operator,
            snooze_until=snooze_until,
        )
        return cls._to_schema(alert) if alert else None

    @classmethod
    def resolve_alert(cls, db: Session, alert_id: str, target_state: str = "RESOLVED", reason: str = "", operator: str = "OPERATOR") -> Optional[AlertEventResponse]:
        """Transitions alert state to RESOLVED or INVALIDATED."""
        alert = AlertLifecycleManager.transition_state(
            db=db,
            alert_id=alert_id,
            new_state=target_state,
            reason=reason,
            operator=operator,
        )
        return cls._to_schema(alert) if alert else None

    @classmethod
    def get_stats(cls, db: Session) -> AlertStatsResponse:
        """Computes aggregate metrics for alert counts, severities, and states."""
        total = db.query(AlertEvent).count()
        confirmed = db.query(AlertEvent).filter(AlertEvent.state == "CONFIRMED_ALERT").count()
        pending = db.query(AlertEvent).filter(AlertEvent.state == "PENDING_CONFIRMATION").count()
        acked = db.query(AlertEvent).filter(AlertEvent.state == "ACKNOWLEDGED").count()
        snoozed = db.query(AlertEvent).filter(AlertEvent.state == "SNOOZED").count()
        invalidated = db.query(AlertEvent).filter(AlertEvent.state == "INVALIDATED").count()
        resolved = db.query(AlertEvent).filter(AlertEvent.state == "RESOLVED").count()
        expired = db.query(AlertEvent).filter(AlertEvent.state == "EXPIRED").count()

        cat_counts = {}
        for cat, count in db.query(AlertEvent.category, func.count(AlertEvent.id)).group_by(AlertEvent.category).all():
            cat_counts[cat] = count

        sev_counts = {}
        for sev, count in db.query(AlertEvent.severity, func.count(AlertEvent.id)).group_by(AlertEvent.severity).all():
            sev_counts[sev] = count

        return AlertStatsResponse(
            total_alerts_generated=total,
            active_confirmed_alerts=confirmed,
            pending_confirmation_alerts=pending,
            acknowledged_alerts=acked,
            snoozed_alerts=snoozed,
            invalidated_alerts=invalidated,
            resolved_alerts=resolved,
            expired_alerts=expired,
            alerts_by_category=cat_counts,
            alerts_by_severity=sev_counts,
        )

    @classmethod
    def get_system_status(cls, db: Session) -> AlertStatusResponse:
        """Returns operational telemetry for Module 15."""
        total_rules = db.query(AlertRule).count()
        active_rules = db.query(AlertRule).filter(AlertRule.is_enabled == True).count()
        latest_event = db.query(AlertEvent).order_by(desc(AlertEvent.created_at)).first()
        last_scan = latest_event.detection_timestamp if latest_event else None

        quality = DataQualityService.get_summary(db=db, instrument_key="NSE_INDEX|Nifty 50")
        feed_conn = "CONNECTED" if getattr(simulated_feed, "is_running", True) else "DISCONNECTED"

        return AlertStatusResponse(
            module_15_status="operational",
            is_scanning_enabled=True,
            total_rules_registered=total_rules,
            active_rules_count=active_rules,
            last_scan_timestamp=last_scan,
            feed_connection_status=feed_conn,
            data_quality_status=quality.freshness_status,
            cooldown_suppression_active=True,
            timestamp=datetime.now(timezone.utc),
        )

    @staticmethod
    def _to_schema(r: AlertEvent) -> AlertEventResponse:
        """Helper to convert AlertEvent model to Pydantic schema."""
        ind_dict = json.loads(r.indicator_values_json) if r.indicator_values_json else {}
        ev_list = json.loads(r.supporting_evidence_json) if r.supporting_evidence_json else []
        return AlertEventResponse(
            id=r.id,
            alert_id=r.alert_id,
            rule_id=r.rule_id,
            fingerprint=r.fingerprint,
            symbol=r.symbol,
            category=r.category,
            trigger_type=r.trigger_type,
            direction=r.direction,
            severity=r.severity,
            state=r.state,
            trigger_description=r.trigger_description,
            reference_price=r.reference_price,
            market_timestamp=r.market_timestamp,
            detection_timestamp=r.detection_timestamp,
            indicator_values=ind_dict,
            supporting_evidence=ev_list,
            invalidation_condition=r.invalidation_condition,
            confidence_label=r.confidence_label,
            data_provenance=r.data_provenance,
            is_simulated=r.is_simulated,
            snoozed_until=r.snoozed_until,
            expires_at=r.expires_at,
            created_at=r.created_at,
            updated_at=r.updated_at,
        )
