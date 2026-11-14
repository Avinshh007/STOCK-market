"""
Independent Pre-Trade Risk Gate (Module 16).
Enforces 12 strict safety rules evaluating hypothetical trade proposals.
Strict Invariants:
- Executes completely independently of the signal engine.
- Signal engine CANNOT bypass a risk rejection.
- Approval strictly authorizes simulated paper review; NEVER live broker execution.
"""

from datetime import datetime, timezone
from typing import List, Tuple, Dict, Any, Optional
from sqlalchemy.orm import Session

from backend.app.schemas.risk import HypotheticalTradeProposal
from backend.app.models.risk import RiskProfile, RiskLimitUsage, SafetyControlState
from backend.app.services.risk.position_sizer import PositionSizer, PositionSizingResult
from backend.app.core.logging import app_logger


class IndependentRiskGate:
    """Evaluates hypothetical trade proposals against independent risk limits."""

    @classmethod
    def evaluate_proposal(
        cls,
        proposal: HypotheticalTradeProposal,
        profile: RiskProfile,
        usage: RiskLimitUsage,
        safety_state: SafetyControlState,
        feed_connected: bool = True,
        is_stale_data: bool = False,
        provenance: str = "SIMULATED",
        current_spread_bps: float = 2.0,
        current_volume: int = 100000,
        in_event_blackout: bool = False,
        current_time_utc: Optional[datetime] = None,
        db: Optional[Session] = None,
        require_instrument_master: bool = False,
    ) -> Tuple[str, List[str], PositionSizingResult]:
        """
        Runs independent 12-rule validation pipeline.
        Returns: (gate_decision, rejection_reasons, sizing_result).
        """
        rejection_reasons: List[str] = []
        now = current_time_utc or datetime.now(timezone.utc)
        capital = proposal.capital_override or (profile.simulated_capital if profile else 100000.0)
        risk_pct = (profile.risk_per_trade_pct if profile and profile.risk_per_trade_pct else 1.0)

        # -------------------------------------------------------------
        # Gate 1: Emergency Kill Switch & Safety Pause
        # -------------------------------------------------------------
        if safety_state.is_kill_switch_active:
            rejection_reasons.append(
                f"Emergency Kill Switch is ACTIVE (Tripped by: {safety_state.tripped_by or 'OPERATOR'} | Reason: {safety_state.trip_reason or 'Emergency shutdown'})."
            )
            sizing = PositionSizer.calculate_sizing(capital, risk_pct, proposal.proposed_entry_price, proposal.stop_loss_price, proposal.target_price, proposal.symbol, db=db)
            return "BLOCKED_KILL_SWITCH", rejection_reasons, sizing

        if safety_state.pause_risk_assessment:
            rejection_reasons.append("Safety Controller has paused simulated risk assessments.")
            sizing = PositionSizer.calculate_sizing(capital, risk_pct, proposal.proposed_entry_price, proposal.stop_loss_price, proposal.target_price, proposal.symbol, db=db)
            return "BLOCKED_KILL_SWITCH", rejection_reasons, sizing

        # -------------------------------------------------------------
        # Gate 2: Data Freshness & Feed Health
        # -------------------------------------------------------------
        if not feed_connected or is_stale_data:
            rejection_reasons.append("Market feed is disconnected or historical candle data is STALE (>120s latency).")
            sizing = PositionSizer.calculate_sizing(capital, risk_pct, proposal.proposed_entry_price, proposal.stop_loss_price, proposal.target_price, proposal.symbol, db=db)
            return "BLOCKED_STALE_DATA", rejection_reasons, sizing

        # -------------------------------------------------------------
        # Gate 3: Data Provenance Consistency
        # -------------------------------------------------------------
        prov_clean = provenance.upper()
        if prov_clean == "UNKNOWN":
            rejection_reasons.append("Market data provenance is UNKNOWN or unverifiable.")
            sizing = PositionSizer.calculate_sizing(capital, risk_pct, proposal.proposed_entry_price, proposal.stop_loss_price, proposal.target_price, proposal.symbol, db=db)
            return "BLOCKED_UNKNOWN_PROVENANCE", rejection_reasons, sizing

        # -------------------------------------------------------------
        # Gate 4: Mandatory Valid Stop-Loss Geometry
        # -------------------------------------------------------------
        entry = proposal.proposed_entry_price
        stop = proposal.stop_loss_price
        target = proposal.target_price
        direction = proposal.direction.upper()

        if stop <= 0 or target <= 0 or entry <= 0:
            rejection_reasons.append("Invalid price levels: entry, stop-loss, and target prices must be strictly greater than zero.")
            sizing = PositionSizer.calculate_sizing(capital, risk_pct, entry, max(1.0, stop), max(1.0, target), proposal.symbol, db=db)
            return "BLOCKED_INVALID_STOP", rejection_reasons, sizing

        if direction == "BUY":
            if stop >= entry:
                rejection_reasons.append(f"Invalid Long Stop-Loss: Stop-loss (₹{stop:.2f}) must be strictly below Entry price (₹{entry:.2f}).")
            if target <= entry:
                rejection_reasons.append(f"Invalid Long Target: Target (₹{target:.2f}) must be strictly above Entry price (₹{entry:.2f}).")
        elif direction == "SELL":
            if stop <= entry:
                rejection_reasons.append(f"Invalid Short Stop-Loss: Stop-loss (₹{stop:.2f}) must be strictly above Entry price (₹{entry:.2f}).")
            if target >= entry:
                rejection_reasons.append(f"Invalid Short Target: Target (₹{target:.2f}) must be strictly below Entry price (₹{entry:.2f}).")

        if rejection_reasons:
            sizing = PositionSizer.calculate_sizing(capital, risk_pct, entry, stop, target, proposal.symbol, db=db)
            return "BLOCKED_INVALID_STOP", rejection_reasons, sizing

        # -------------------------------------------------------------
        # Compute Position Sizing with Instrument Master Metadata
        # -------------------------------------------------------------
        sizing = PositionSizer.calculate_sizing(
            capital=capital,
            risk_per_trade_pct=risk_pct,
            entry_price=entry,
            stop_loss_price=stop,
            target_price=target,
            symbol=proposal.symbol,
            direction=direction,
            segment=proposal.market_segment,
            max_exposure_pct=profile.max_position_exposure_pct,
            db=db,
            require_instrument_master=require_instrument_master,
        )

        if not sizing.is_valid:
            reason = sizing.rejection_reason or "Position sizing failed."
            rejection_reasons.append(reason)
            if "expired" in reason.lower():
                return "BLOCKED_EXPIRED_CONTRACT", rejection_reasons, sizing
            elif "tick size" in reason.lower():
                return "BLOCKED_INVALID_TICK_SIZE", rejection_reasons, sizing
            elif "freeze" in reason.lower():
                return "BLOCKED_FREEZE_QUANTITY_EXCEEDED", rejection_reasons, sizing
            elif "not found" in reason.lower():
                return "BLOCKED_INVALID_INSTRUMENT_METADATA", rejection_reasons, sizing
            return "REJECTED", rejection_reasons, sizing

        # -------------------------------------------------------------
        # Gate 5: Reward-to-Risk Ratio Check
        # -------------------------------------------------------------
        if sizing.reward_to_risk_ratio < profile.min_reward_to_risk:
            rejection_reasons.append(
                f"Reward-to-Risk ratio ({sizing.reward_to_risk_ratio:.2f}) is below the required minimum ({profile.min_reward_to_risk:.2f})."
            )

        # -------------------------------------------------------------
        # Gate 6: Daily Loss Limit Check
        # -------------------------------------------------------------
        max_daily_loss = capital * (profile.max_daily_loss_pct / 100.0)
        accumulated_loss = abs(min(0.0, usage.simulated_realized_pnl + usage.simulated_unrealized_pnl))
        if accumulated_loss >= max_daily_loss or usage.is_loss_limit_reached:
            rejection_reasons.append(
                f"Daily simulated loss limit reached: Accumulated loss of ₹{accumulated_loss:.2f} >= max daily loss allowance of ₹{max_daily_loss:.2f} ({profile.max_daily_loss_pct}%)."
            )
            return "BLOCKED_DAILY_LOSS", rejection_reasons, sizing

        # -------------------------------------------------------------
        # Gate 7: Consecutive Loss Lockout Check
        # -------------------------------------------------------------
        if usage.consecutive_losses >= profile.max_consecutive_losses or usage.is_lockout_active:
            if usage.lockout_until:
                lockout_dt = usage.lockout_until if usage.lockout_until.tzinfo else usage.lockout_until.replace(tzinfo=timezone.utc)
                if lockout_dt > now:
                    rem_mins = (lockout_dt - now).total_seconds() / 60.0
                    rejection_reasons.append(
                        f"Consecutive loss lockout active: {usage.consecutive_losses} consecutive losses. Cooldown remaining: {rem_mins:.1f} minutes."
                    )
                    return "BLOCKED_CONSECUTIVE_LOSS_LOCKOUT", rejection_reasons, sizing

        # -------------------------------------------------------------
        # Gate 8: Concurrent Open Positions & Total Exposure
        # -------------------------------------------------------------
        if usage.current_open_positions_count >= profile.max_open_positions:
            rejection_reasons.append(
                f"Maximum open simulated positions ({profile.max_open_positions}) already reached."
            )
            return "BLOCKED_EXPOSURE_LIMIT", rejection_reasons, sizing

        max_portfolio_exposure = capital * (profile.max_total_exposure_pct / 100.0)
        new_total_exposure = usage.current_total_exposure + sizing.notional_exposure
        if new_total_exposure > max_portfolio_exposure:
            rejection_reasons.append(
                f"Total portfolio exposure (₹{new_total_exposure:,.2f}) would exceed max allowed exposure of ₹{max_portfolio_exposure:,.2f} ({profile.max_total_exposure_pct}%)."
            )
            return "BLOCKED_EXPOSURE_LIMIT", rejection_reasons, sizing

        # -------------------------------------------------------------
        # Gate 9: Permitted Trading Hours Check
        # -------------------------------------------------------------
        now_time_str = now.strftime("%H:%M")
        if profile.permitted_hours_start_utc != "00:00" and not (profile.permitted_hours_start_utc <= now_time_str <= profile.permitted_hours_end_utc):
            rejection_reasons.append(
                f"Outside permitted intraday trading hours: Current time ({now_time_str} UTC) is outside permitted window ({profile.permitted_hours_start_utc} - {profile.permitted_hours_end_utc} UTC / 09:15 - 15:15 IST)."
            )
            return "BLOCKED_OUTSIDE_HOURS", rejection_reasons, sizing

        # -------------------------------------------------------------
        # Gate 10: Liquidity and Bid/Ask Spread Check
        # -------------------------------------------------------------
        if current_spread_bps > profile.max_spread_bps:
            rejection_reasons.append(
                f"Excessive bid/ask spread: {current_spread_bps:.1f} bps exceeds limit of {profile.max_spread_bps:.1f} bps."
            )
            return "BLOCKED_LIQUIDITY", rejection_reasons, sizing

        if current_volume < profile.min_daily_volume:
            rejection_reasons.append(
                f"Insufficient instrument liquidity: Daily volume ({current_volume}) below minimum ({profile.min_daily_volume})."
            )
            return "BLOCKED_LIQUIDITY", rejection_reasons, sizing

        # -------------------------------------------------------------
        # Gate 11: Event Blackout Window
        # -------------------------------------------------------------
        if in_event_blackout:
            rejection_reasons.append(
                f"Event Risk Blackout: Proposed trade falls within high-impact news blackout window ({profile.event_blackout_minutes} mins)."
            )
            return "BLOCKED_EVENT_WINDOW", rejection_reasons, sizing

        # -------------------------------------------------------------
        # Final Decision
        # -------------------------------------------------------------
        if rejection_reasons:
            return "REJECTED", rejection_reasons, sizing

        # Check for MIXED provenance transparency
        if prov_clean == "MIXED":
            app_logger.info("Hypothetical proposal approved with MIXED data provenance note.")

        app_logger.info(
            "Hypothetical Proposal APPROVED for paper review: {} {} @ ₹{:.2f} (Sized Qty: {} lots={})",
            direction, proposal.symbol, entry, sizing.quantity, sizing.num_lots
        )
        return "APPROVED_FOR_PAPER_REVIEW", [], sizing
