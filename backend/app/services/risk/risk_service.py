"""
Master Risk Management & Safety Guardrails Service (Module 16).
Coordinates independent pre-trade risk evaluation, position sizing,
kill-switch controls, and Module 16 telemetry.
"""

import json
import uuid
import threading
from zoneinfo import ZoneInfo
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc, update, func

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")

from backend.app.models.risk import (
    RiskProfile,
    RiskAssessment,
    RiskLimitUsage,
    SafetyControlState,
    KillSwitchEvent,
)
from backend.app.schemas.risk import (
    RiskProfileUpdate,
    RiskProfileResponse,
    HypotheticalTradeProposal,
    RiskAssessmentResponse,
    RiskLimitUsageResponse,
    SafetyControlStatusResponse,
    SafetyControlUpdateRequest,
    KillSwitchRequest,
    ResumeRequest,
    RiskStatusResponse,
)
from backend.app.services.risk.position_sizer import PositionSizer
from backend.app.services.risk.safety_controller import SafetyController
from backend.app.services.risk.risk_gate import IndependentRiskGate
from backend.app.services.data_quality_service import DataQualityService
from backend.app.services.simulated_feed_service import simulated_feed
from backend.app.core.logging import app_logger


class RiskService:
    """Master service for independent risk checks, position limits, and safety switches."""

    @classmethod
    def seed_risk_if_empty(cls, db: Session) -> None:
        """Seeds default conservative risk profile and safety control state if empty."""
        try:
            if db.query(RiskProfile).count() == 0:
                app_logger.info("Seeding baseline risk profile for Module 16...")
                default_profile = RiskProfile(
                    profile_name="DEFAULT_CONSERVATIVE",
                    simulated_capital=100000.0,
                    risk_per_trade_pct=0.5,
                    max_daily_loss_pct=2.0,
                    max_open_positions=3,
                    min_reward_to_risk=1.50,
                    max_consecutive_losses=3,
                    loss_cooldown_minutes=60,
                    max_position_exposure_pct=25.0,
                    max_total_exposure_pct=75.0,
                    max_spread_bps=10.0,
                    min_daily_volume=50000,
                    permitted_hours_start_utc="03:45",
                    permitted_hours_end_utc="09:45",
                    event_blackout_minutes=15,
                    is_active=True,
                )
                db.add(default_profile)
                db.commit()

            SafetyController.get_or_create_state(db)
            cls.get_or_create_daily_usage(db)

            # Mark Module 16 Operational in System Registry
            from backend.app.models.system import ModuleStatus
            now = datetime.now(timezone.utc)
            mod16 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 16).first()
            if mod16:
                mod16.module_name = "Risk Management & Safety Guardrails"
                mod16.category = "Risk Gate"
                mod16.status = "operational"
                mod16.last_heartbeat = now
                mod16.details = "Independent pre-trade risk management gates, safety guardrails and emergency kill switch"
            else:
                mod16 = ModuleStatus(
                    module_number=16,
                    module_name="Risk Management & Safety Guardrails",
                    category="Risk Gate",
                    status="operational",
                    last_heartbeat=now,
                    details="Independent pre-trade risk management gates, safety guardrails and emergency kill switch",
                )
                db.add(mod16)
            db.commit()
            app_logger.info("Module 16 (Risk Management & Safety Guardrails) verified OPERATIONAL.")
        except Exception as exc:
            app_logger.error("Error seeding default risk controls: {}", exc)
            db.rollback()

    _risk_lock = threading.RLock()

    @classmethod
    def get_or_create_daily_usage(cls, db: Session, session_date: Optional[str] = None) -> RiskLimitUsage:
        """Retrieves or initializes daily limit usage tracking row for Asia/Kolkata session date."""
        s_date = session_date or datetime.now(KOLKATA_TZ).strftime("%Y-%m-%d")
        usage = db.query(RiskLimitUsage).filter(RiskLimitUsage.session_date == s_date).first()
        if not usage:
            usage = RiskLimitUsage(
                session_date=s_date,
                simulated_realized_pnl=0.0,
                simulated_unrealized_pnl=0.0,
                total_trades_count=0,
                losing_trades_count=0,
                consecutive_losses=0,
                current_open_positions_count=0,
                current_total_exposure=0.0,
                is_loss_limit_reached=False,
                is_lockout_active=False,
            )
            db.add(usage)
            db.commit()
            db.refresh(usage)
        else:
            # Check if active lockout has expired
            now_utc = datetime.now(timezone.utc)
            if usage.is_lockout_active and usage.lockout_until:
                l_until = usage.lockout_until if usage.lockout_until.tzinfo else usage.lockout_until.replace(tzinfo=timezone.utc)
                if l_until <= now_utc:
                    usage.is_lockout_active = False
                    usage.consecutive_losses = 0
                    db.commit()
                    db.refresh(usage)
        return usage

    @classmethod
    def record_trade_outcome(
        cls,
        db: Session,
        pnl: float,
        session_date: Optional[str] = None,
        exposure_released: Optional[float] = None,
        release_position: bool = True,
    ) -> RiskLimitUsage:
        """Records simulated trade outcome, updates consecutive loss tracking and lockouts, and releases position reservations atomically at database engine level."""
        with cls._risk_lock:
            usage = cls.get_or_create_daily_usage(db, session_date=session_date)
            profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()
            if not profile:
                cls.seed_risk_if_empty(db)
                profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()

            now_utc = datetime.now(timezone.utc)
            update_vals: Dict[str, Any] = {
                "simulated_realized_pnl": RiskLimitUsage.simulated_realized_pnl + pnl,
                "total_trades_count": RiskLimitUsage.total_trades_count + 1,
                "updated_at": now_utc,
            }
            if release_position:
                update_vals["current_open_positions_count"] = func.max(0, RiskLimitUsage.current_open_positions_count - 1)

            if exposure_released is not None and exposure_released > 0:
                update_vals["current_total_exposure"] = func.max(0.0, RiskLimitUsage.current_total_exposure - exposure_released)

            if pnl < 0:
                update_vals["losing_trades_count"] = RiskLimitUsage.losing_trades_count + 1
                update_vals["consecutive_losses"] = RiskLimitUsage.consecutive_losses + 1
            else:
                update_vals["consecutive_losses"] = 0

            stmt = (
                update(RiskLimitUsage)
                .where(RiskLimitUsage.id == usage.id)
                .values(**update_vals)
            )
            db.execute(stmt)
            db.commit()
            db.refresh(usage)

            # Evaluate lockout and daily loss thresholds on fresh database state
            if pnl < 0 and usage.consecutive_losses >= profile.max_consecutive_losses:
                usage.is_lockout_active = True
                usage.lockout_until = now_utc + timedelta(minutes=profile.loss_cooldown_minutes)
                app_logger.warning(
                    "Consecutive loss safety lockout engaged! ({} losses, cooldown: {}m)",
                    usage.consecutive_losses, profile.loss_cooldown_minutes
                )
                db.commit()
                db.refresh(usage)

            max_loss = profile.simulated_capital * (profile.max_daily_loss_pct / 100.0)
            accum_loss = abs(min(0.0, usage.simulated_realized_pnl + usage.simulated_unrealized_pnl))
            if accum_loss >= max_loss and not usage.is_loss_limit_reached:
                usage.is_loss_limit_reached = True
                app_logger.warning("Daily loss budget exhausted! Accumulated loss: ₹{:.2f}", accum_loss)
                db.commit()
                db.refresh(usage)

            return usage

    @classmethod
    def get_active_profile(cls, db: Session) -> RiskProfileResponse:
        """Returns the currently active risk profile."""
        profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()
        if not profile:
            cls.seed_risk_if_empty(db)
            profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()
        return RiskProfileResponse.model_validate(profile)

    @classmethod
    def update_profile(cls, db: Session, payload: RiskProfileUpdate) -> RiskProfileResponse:
        """Updates risk profile parameters."""
        profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()
        if not profile:
            cls.seed_risk_if_empty(db)
            profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()

        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(profile, field, value)

        profile.updated_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(profile)
        return RiskProfileResponse.model_validate(profile)

    @classmethod
    def assess_hypothetical_proposal(
        cls,
        db: Session,
        proposal: HypotheticalTradeProposal,
    ) -> RiskAssessmentResponse:
        """
        Executes independent pre-trade evaluation of a hypothetical trade proposal.
        Strictly simulated; no broker order execution.
        Thread-safe under concurrent requests via _risk_lock.
        """
        with cls._risk_lock:
            profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()
            if not profile:
                cls.seed_risk_if_empty(db)
                profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()

            usage = cls.get_or_create_daily_usage(db)
            safety_state = SafetyController.get_or_create_state(db)

            # Query feed status & freshness
            quality = DataQualityService.get_summary(db=db, instrument_key="NSE_INDEX|Nifty 50")
            feed_connected = getattr(simulated_feed, "is_running", False) or (quality.freshness_status != "STALE")
            is_stale = quality.freshness_status == "STALE"

            now = datetime.now(timezone.utc)
            capital = proposal.capital_override or profile.simulated_capital
            max_daily_loss = capital * (profile.max_daily_loss_pct / 100.0)
            accum_loss = abs(min(0.0, usage.simulated_realized_pnl + usage.simulated_unrealized_pnl))
            rem_daily_budget = max(0.0, max_daily_loss - accum_loss)

            provenance = getattr(proposal, "data_provenance", "SIMULATED") or "SIMULATED"
            req_inst_master = getattr(proposal, "require_instrument_master", False) or False

            decision, reasons, sizing = IndependentRiskGate.evaluate_proposal(
                proposal=proposal,
                profile=profile,
                usage=usage,
                safety_state=safety_state,
                feed_connected=feed_connected,
                is_stale_data=is_stale,
                provenance=provenance,
                current_time_utc=now,
                db=db,
                require_instrument_master=req_inst_master,
            )

            assessment_uid = f"rsk_{uuid.uuid4().hex[:12]}"
            is_appr = (decision == "APPROVED_FOR_PAPER_REVIEW")

            # Concurrency & Multi-Process Exposure Reservation:
            # Atomically conditional SQL UPDATE at database engine level.
            if is_appr:
                max_total_exposure = capital * (profile.max_total_exposure_pct / 100.0)
                stmt = (
                    update(RiskLimitUsage)
                    .where(
                        RiskLimitUsage.id == usage.id,
                        RiskLimitUsage.current_open_positions_count < profile.max_open_positions,
                        (RiskLimitUsage.current_total_exposure + sizing.notional_exposure) <= max_total_exposure,
                    )
                    .values(
                        current_open_positions_count=RiskLimitUsage.current_open_positions_count + 1,
                        current_total_exposure=RiskLimitUsage.current_total_exposure + sizing.notional_exposure,
                        updated_at=now,
                    )
                )
                res = db.execute(stmt)
                if res.rowcount == 0:
                    decision = "BLOCKED_CONCURRENT_LIMIT_BREACH"
                    reasons.append(
                        f"Atomic reservation rejected: Concurrent proposal limit reached on max positions ({profile.max_open_positions}) or exposure (₹{max_total_exposure:,.2f})."
                    )
                    is_appr = False
                    db.rollback()
                else:
                    db.commit()
                    db.refresh(usage)

            record = RiskAssessment(
                assessment_id=assessment_uid,
                symbol=proposal.symbol,
                market_segment=proposal.market_segment,
                direction=proposal.direction.upper(),
                proposed_entry_price=proposal.proposed_entry_price,
                stop_loss_price=proposal.stop_loss_price,
                target_price=proposal.target_price,
                calculated_quantity=sizing.quantity,
                lot_size=sizing.lot_size,
                max_monetary_loss=sizing.max_monetary_loss,
                reward_to_risk_ratio=sizing.reward_to_risk_ratio,
                estimated_costs=sizing.estimated_costs,
                estimated_slippage=sizing.estimated_slippage,
                current_simulated_exposure=usage.current_total_exposure,
                remaining_daily_risk_allowance=round(rem_daily_budget, 2),
                gate_decision=decision,
                rejection_reasons_json=json.dumps(reasons),
                is_approved=is_appr,
                data_provenance=provenance,
                is_simulated=provenance != "REAL",
                assessed_at=now,
            )
            db.add(record)
            db.commit()
            db.refresh(record)

            return RiskAssessmentResponse(
                assessment_id=record.assessment_id,
                symbol=record.symbol,
                market_segment=record.market_segment,
                direction=record.direction,
                proposed_entry_price=record.proposed_entry_price,
                stop_loss_price=record.stop_loss_price,
                target_price=record.target_price,
                calculated_quantity=record.calculated_quantity,
                lot_size=record.lot_size,
                max_monetary_loss=record.max_monetary_loss,
                reward_to_risk_ratio=record.reward_to_risk_ratio,
                estimated_costs=record.estimated_costs,
                estimated_slippage=record.estimated_slippage,
                current_simulated_exposure=record.current_simulated_exposure,
                remaining_daily_risk_allowance=record.remaining_daily_risk_allowance,
                gate_decision=record.gate_decision,
                rejection_reasons=reasons,
                is_approved=record.is_approved,
                data_provenance=record.data_provenance,
                is_simulated=record.is_simulated,
                assessed_at=record.assessed_at,
            )

    @classmethod
    def get_assessment_history(cls, db: Session, limit: int = 20) -> List[RiskAssessmentResponse]:
        """Returns recent risk assessments."""
        records = db.query(RiskAssessment).order_by(desc(RiskAssessment.assessed_at)).limit(limit).all()
        results = []
        for r in records:
            reasons = json.loads(r.rejection_reasons_json) if r.rejection_reasons_json else []
            results.append(
                RiskAssessmentResponse(
                    assessment_id=r.assessment_id,
                    symbol=r.symbol,
                    market_segment=r.market_segment,
                    direction=r.direction,
                    proposed_entry_price=r.proposed_entry_price,
                    stop_loss_price=r.stop_loss_price,
                    target_price=r.target_price,
                    calculated_quantity=r.calculated_quantity,
                    lot_size=r.lot_size,
                    max_monetary_loss=r.max_monetary_loss,
                    reward_to_risk_ratio=r.reward_to_risk_ratio,
                    estimated_costs=r.estimated_costs,
                    estimated_slippage=r.estimated_slippage,
                    current_simulated_exposure=r.current_simulated_exposure,
                    remaining_daily_risk_allowance=r.remaining_daily_risk_allowance,
                    gate_decision=r.gate_decision,
                    rejection_reasons=reasons,
                    is_approved=r.is_approved,
                    data_provenance=r.data_provenance,
                    is_simulated=r.is_simulated,
                    assessed_at=r.assessed_at,
                )
            )
        return results

    @classmethod
    def get_limits_usage(cls, db: Session) -> RiskLimitUsageResponse:
        """Returns current daily simulated risk usage and remaining allowance."""
        usage = cls.get_or_create_daily_usage(db)
        profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()
        cap = profile.simulated_capital if profile else 100000.0
        max_d_loss = cap * ((profile.max_daily_loss_pct if profile else 2.0) / 100.0)
        accum_loss = abs(min(0.0, usage.simulated_realized_pnl + usage.simulated_unrealized_pnl))
        rem_allowance = max(0.0, max_d_loss - accum_loss)

        return RiskLimitUsageResponse(
            session_date=usage.session_date,
            simulated_realized_pnl=usage.simulated_realized_pnl,
            simulated_unrealized_pnl=usage.simulated_unrealized_pnl,
            total_trades_count=usage.total_trades_count,
            losing_trades_count=usage.losing_trades_count,
            consecutive_losses=usage.consecutive_losses,
            current_open_positions_count=usage.current_open_positions_count,
            current_total_exposure=usage.current_total_exposure,
            is_loss_limit_reached=usage.is_loss_limit_reached,
            is_lockout_active=usage.is_lockout_active,
            lockout_until=usage.lockout_until,
            remaining_daily_loss_allowance=round(rem_allowance, 2),
            updated_at=usage.updated_at,
        )

    @classmethod
    def reset_daily_usage(cls, db: Session, session_date: Optional[str] = None) -> RiskLimitUsageResponse:
        """Resets daily usage counters for new session initialization or maintenance atomically."""
        with cls._risk_lock:
            usage = cls.get_or_create_daily_usage(db, session_date=session_date)
            now_utc = datetime.now(timezone.utc)
            stmt = (
                update(RiskLimitUsage)
                .where(RiskLimitUsage.id == usage.id)
                .values(
                    current_open_positions_count=0,
                    current_total_exposure=0.0,
                    simulated_realized_pnl=0.0,
                    simulated_unrealized_pnl=0.0,
                    total_trades_count=0,
                    losing_trades_count=0,
                    consecutive_losses=0,
                    is_loss_limit_reached=False,
                    is_lockout_active=False,
                    lockout_until=None,
                    updated_at=now_utc,
                )
            )
            db.execute(stmt)
            db.commit()
            db.refresh(usage)
            return cls.get_limits_usage(db)

    @classmethod
    def get_safety_status(cls, db: Session) -> SafetyControlStatusResponse:
        """Returns current kill switch and safety control state."""
        state = SafetyController.get_or_create_state(db)
        return SafetyControlStatusResponse.model_validate(state)

    @classmethod
    def trip_kill_switch(cls, db: Session, payload: KillSwitchRequest) -> SafetyControlStatusResponse:
        """Engages the emergency kill switch."""
        state = SafetyController.trip_kill_switch(db, operator=payload.operator, reason=payload.reason)
        return SafetyControlStatusResponse.model_validate(state)

    @classmethod
    def resume_operations(cls, db: Session, payload: ResumeRequest) -> Tuple[bool, str, Optional[SafetyControlStatusResponse]]:
        """Deactivates kill switch after manual validation."""
        ok, msg, state = SafetyController.resume_operations(
            db, operator=payload.operator, acknowledgement=payload.acknowledgement, reason=payload.reason
        )
        return ok, msg, SafetyControlStatusResponse.model_validate(state) if state else None

    @classmethod
    def update_safety_controls(cls, db: Session, payload: SafetyControlUpdateRequest) -> SafetyControlStatusResponse:
        """Updates fine-grained safety pause flags."""
        state = SafetyController.update_safety_pauses(
            db,
            pause_all_alerts=payload.pause_all_alerts,
            pause_opportunity_alerts=payload.pause_opportunity_alerts,
            pause_risk_assessment=payload.pause_risk_assessment,
            operator=payload.operator,
            reason=payload.reason,
        )
        return SafetyControlStatusResponse.model_validate(state)

    @classmethod
    def get_system_status(cls, db: Session) -> RiskStatusResponse:
        """Returns operational telemetry for Module 16."""
        profile = db.query(RiskProfile).filter(RiskProfile.is_active == True).first()
        state = SafetyController.get_or_create_state(db)
        usage = cls.get_or_create_daily_usage(db)

        cap = profile.simulated_capital if profile else 100000.0
        max_d_loss = cap * ((profile.max_daily_loss_pct if profile else 2.0) / 100.0)
        accum_loss = abs(min(0.0, usage.simulated_realized_pnl + usage.simulated_unrealized_pnl))
        rem_allowance = max(0.0, max_d_loss - accum_loss)

        return RiskStatusResponse(
            module_16_status="operational",
            active_profile_name=profile.profile_name if profile else "DEFAULT_CONSERVATIVE",
            is_kill_switch_active=state.is_kill_switch_active,
            is_lockout_active=usage.is_lockout_active,
            daily_loss_limit_reached=usage.is_loss_limit_reached,
            current_open_positions=usage.current_open_positions_count,
            max_open_positions_allowed=profile.max_open_positions if profile else 3,
            daily_simulated_pnl=usage.simulated_realized_pnl + usage.simulated_unrealized_pnl,
            remaining_daily_risk_budget=round(rem_allowance, 2),
            timestamp=datetime.now(timezone.utc),
        )
