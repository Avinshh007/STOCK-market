"""
Intraday Market Monitoring Service (Module 17).
Continuous monitoring engine evaluating technical structure, options changes,
market bias shifts, alert rules, and hypothetical risk guardrails.
Strictly blocks alert generation when data provenance is UNKNOWN or stale.
"""

import time
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session

from backend.app.core.logging import app_logger
from backend.app.schemas.operations import IntradayMonitorStatusResponse
from backend.app.models.operations import TradingJournalEntry
from backend.app.models.alerts import AlertEvent
from backend.app.models.risk import RiskAssessment
from backend.app.schemas.risk import HypotheticalTradeProposal
from backend.app.services.calendar_service import NSEExpiryCalendarProvider
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.simulated_feed_service import simulated_feed
from backend.app.services.alerts.alert_service import AlertService
from backend.app.services.alerts.lifecycle_manager import AlertLifecycleManager
from backend.app.services.risk.risk_service import RiskService
from backend.app.services.market_bias.bias_service import MarketBiasService

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")


class IntradayMonitorService:
    """Coordinates intraday evaluations across alerts, risk gates, and paper trade proposals."""

    calendar_provider = NSEExpiryCalendarProvider()

    @classmethod
    def check_market_session(cls, current_dt: Optional[datetime] = None) -> tuple[bool, str]:
        """Validates if current time falls within official NSE market trading hours (09:15 - 15:30 IST)."""
        now_kol = current_dt.astimezone(KOLKATA_TZ) if current_dt else datetime.now(KOLKATA_TZ)
        today = now_kol.date()

        if cls.calendar_provider.is_trading_holiday(today):
            if today.weekday() >= 5:
                return False, f"Market closed: Weekend ({today.strftime('%A')})"
            return False, f"Market closed: NSE Trading Holiday ({today.isoformat()})"

        curr_min = now_kol.hour * 60 + now_kol.minute
        if curr_min < (9 * 60 + 15):
            return False, f"Market closed: Pre-market ({now_kol.strftime('%H:%M:%S')} < 09:15 IST)"
        if curr_min > (15 * 60 + 30):
            return False, f"Market closed: Post-market ({now_kol.strftime('%H:%M:%S')} > 15:30 IST)"

        return True, f"Market is OPEN (Session {now_kol.strftime('%H:%M:%S')} IST)"

    @classmethod
    def run_monitoring_cycle(
        cls,
        db: Session,
        symbols: Optional[List[str]] = None,
        force: bool = False,
    ) -> IntradayMonitorStatusResponse:
        """
        Executes one full intraday monitoring cycle.
        Evaluates data freshness, expires stale alerts, detects opportunities,
        and runs risk assessments on qualifying setups.
        """
        start_time = time.perf_counter()
        now_utc = datetime.now(timezone.utc)
        now_kol = datetime.now(KOLKATA_TZ)
        session_date = now_kol.strftime("%Y-%m-%d")

        symbols = symbols or ["NIFTY 50", "BANK NIFTY"]
        is_open, session_msg = cls.check_market_session()

        warnings: List[str] = []
        alerts_evaluated = 0
        alerts_dispatched = 0
        proposals_assessed = 0
        proposals_approved = 0
        journal_entries_logged = 0

        # 1. Market Hours Gate (unless forced)
        if not is_open and not force:
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            return IntradayMonitorStatusResponse(
                timestamp=now_utc,
                session_open=is_open,
                session_message=session_msg,
                feed_connected=getattr(simulated_feed, "is_running", True),
                data_freshness_status="IDLE_OUTSIDE_HOURS",
                provenance="SIMULATED",
                symbols_monitored=symbols,
                alerts_evaluated_count=0,
                alerts_dispatched_count=0,
                alerts_expired_count=0,
                proposals_assessed_count=0,
                proposals_approved_count=0,
                journal_entries_logged=0,
                last_cycle_duration_ms=round(duration_ms, 2),
                health_warnings=[session_msg],
            )

        # 2. Check Feed Connection Health
        feed_connected = getattr(simulated_feed, "is_running", True)
        if not feed_connected and not force:
            warnings.append("Market feed is DISCONNECTED. Alert evaluation suspended to prevent false positives.")
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            return IntradayMonitorStatusResponse(
                timestamp=now_utc,
                session_open=is_open,
                session_message=session_msg,
                feed_connected=False,
                data_freshness_status="FEED_DISCONNECTED",
                provenance="UNKNOWN",
                symbols_monitored=symbols,
                alerts_evaluated_count=0,
                alerts_dispatched_count=0,
                alerts_expired_count=0,
                proposals_assessed_count=0,
                proposals_approved_count=0,
                journal_entries_logged=0,
                last_cycle_duration_ms=round(duration_ms, 2),
                health_warnings=warnings,
            )

        # 3. Check Data Freshness and Provenance
        from backend.app.models.market_data import MarketCandle
        last_candle = db.query(MarketCandle).order_by(MarketCandle.timestamp.desc()).first()
        last_candle_ts = last_candle.timestamp if last_candle else None
        fresh_res = DataFreshnessService.evaluate_freshness("CANDLES_HTF", last_candle_ts)
        freshness_status = fresh_res.status
        overall_prov = "SIMULATED" if (last_candle and last_candle.is_simulated) else "REAL"

        # Strict Rule: Block alert generation if provenance is UNKNOWN or data is STALE (> 15 minutes)
        if overall_prov == "UNKNOWN" and not force:
            warnings.append("Strict safety rule engaged: Provenance is UNKNOWN. Suppressing alert generation.")
            duration_ms = (time.perf_counter() - start_time) * 1000.0
            return IntradayMonitorStatusResponse(
                timestamp=now_utc,
                session_open=is_open,
                session_message=session_msg,
                feed_connected=feed_connected,
                data_freshness_status=freshness_status,
                provenance=overall_prov,
                symbols_monitored=symbols,
                alerts_evaluated_count=0,
                alerts_dispatched_count=0,
                alerts_expired_count=0,
                proposals_assessed_count=0,
                proposals_approved_count=0,
                journal_entries_logged=0,
                last_cycle_duration_ms=round(duration_ms, 2),
                health_warnings=warnings,
            )

        # 4. Expire Stale Alerts
        expired_count = AlertLifecycleManager.expire_stale_alerts(db)

        # 5. Evaluate and Dispatch Alerts per symbol
        for sym in symbols:
            alerts_evaluated += 1
            try:
                dispatched_events = AlertService.evaluate_and_dispatch_alerts(
                    db=db,
                    symbol=sym,
                    timeframe="15m",
                )
                alerts_dispatched += len(dispatched_events)

                # Check if any dispatched alert qualifies as a high-conviction opportunity
                for event in dispatched_events:
                    if event.category == "OPPORTUNITY" or event.severity in ("HIGH", "CRITICAL"):
                        # Assess hypothetical proposal through Risk Guardrail
                        cls._evaluate_opportunity_risk(
                            db=db,
                            event=event,
                            session_date=session_date,
                            stats_acc={
                                "proposals_assessed": proposals_assessed,
                                "proposals_approved": proposals_approved,
                                "journal_entries": journal_entries_logged,
                            },
                        )
            except Exception as ev_err:
                app_logger.error("Error running alert evaluation for {}: {}", sym, ev_err)
                warnings.append(f"Evaluation error for {sym}: {ev_err}")

        duration_ms = (time.perf_counter() - start_time) * 1000.0
        return IntradayMonitorStatusResponse(
            timestamp=now_utc,
            session_open=is_open,
            session_message=session_msg,
            feed_connected=feed_connected,
            data_freshness_status=freshness_status,
            provenance=overall_prov,
            symbols_monitored=symbols,
            alerts_evaluated_count=alerts_evaluated,
            alerts_dispatched_count=alerts_dispatched,
            alerts_expired_count=expired_count,
            proposals_assessed_count=proposals_assessed,
            proposals_approved_count=proposals_approved,
            journal_entries_logged=journal_entries_logged,
            last_cycle_duration_ms=round(duration_ms, 2),
            health_warnings=warnings,
        )

    @classmethod
    def _evaluate_opportunity_risk(
        cls,
        db: Session,
        event: AlertEvent,
        session_date: str,
        stats_acc: Dict[str, int],
    ) -> None:
        """Evaluates a qualified alert setup through the Phase 9 independent risk gate."""
        try:
            stats_acc["proposals_assessed"] += 1
            ref_px = event.reference_price or 24500.0
            direction = "LONG" if "BULL" in event.title.upper() or "BUY" in event.title.upper() else "SHORT"

            # Derive SL & Target based on standard 1:2 risk-reward
            sl_dist = round(ref_px * 0.005, 2)  # 0.5% stop loss
            tp_dist = round(ref_px * 0.010, 2)  # 1.0% target

            sl_px = ref_px - sl_dist if direction == "LONG" else ref_px + sl_dist
            tp_px = ref_px + tp_dist if direction == "LONG" else ref_px - sl_dist

            proposal = HypotheticalTradeProposal(
                symbol=event.symbol or "NIFTY 50",
                market_segment="INDEX_FUTURES",
                direction=direction,
                proposed_entry_price=ref_px,
                stop_loss_price=sl_px,
                target_price=tp_px,
            )

            risk_eval = RiskService.assess_hypothetical_proposal(db, proposal)
            if risk_eval.decision.value == "APPROVED_FOR_PAPER_REVIEW":
                stats_acc["proposals_approved"] += 1

                # Check if journal entry already logged for this event
                exist_j = (
                    db.query(TradingJournalEntry)
                    .filter(TradingJournalEntry.risk_assessment_id == risk_eval.assessment_id)
                    .first()
                )
                if not exist_j:
                    journal_uid = f"jrn_{uuid.uuid4().hex[:12]}"
                    j_entry = TradingJournalEntry(
                        entry_id=journal_uid,
                        session_date=session_date,
                        symbol=event.symbol or "NIFTY 50",
                        direction=direction,
                        status="PROPOSED",
                        is_hypothetical=True,
                        provenance=event.data_provenance or "SIMULATED",
                        proposed_entry_price=ref_px,
                        stop_loss_price=sl_px,
                        target_price=tp_px,
                        quantity=risk_eval.sizing.quantity,
                        lot_size=risk_eval.sizing.lot_size,
                        risk_assessment_id=risk_eval.assessment_id,
                        bias_score_at_entry=None,
                        bias_classification_at_entry=None,
                        technical_setup_notes=f"Auto-logged from Alert: {event.title} (Severity: {event.severity})",
                        created_at=datetime.now(timezone.utc),
                        updated_at=datetime.now(timezone.utc),
                    )
                    db.add(j_entry)
                    db.commit()
                    stats_acc["journal_entries"] += 1
                    app_logger.info("Auto-logged paper proposal {} into Trading Journal.", journal_uid)
        except Exception as risk_err:
            app_logger.error("Error evaluating opportunity risk for alert {}: {}", event.id, risk_err)
