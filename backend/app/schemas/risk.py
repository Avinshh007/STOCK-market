"""
Pydantic schemas for Independent Risk Management & Safety Guardrails (Module 16).
Defines schemas for risk profiles, hypothetical proposals, gate assessments,
limit usage tracking, and emergency kill-switch controls.
"""

from datetime import datetime
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, ConfigDict


class RiskProfileBase(BaseModel):
    """Configuration parameters for independent pre-trade risk controls."""

    profile_name: str = Field("DEFAULT_CONSERVATIVE", description="Risk profile identifier")
    simulated_capital: float = Field(100000.0, ge=1000.0, description="Hypothetical portfolio capital base")
    risk_per_trade_pct: float = Field(0.5, ge=0.01, le=10.0, description="Max risk percentage per trade (default 0.5%)")
    max_daily_loss_pct: float = Field(2.0, ge=0.1, le=25.0, description="Max accumulated daily loss allowance (default 2.0%)")
    max_open_positions: int = Field(3, ge=1, le=20, description="Max concurrent open hypothetical positions")
    min_reward_to_risk: float = Field(1.50, ge=0.5, le=10.0, description="Minimum acceptable R:R ratio")
    max_consecutive_losses: int = Field(3, ge=1, le=10, description="Consecutive losses triggering lockout")
    loss_cooldown_minutes: int = Field(60, ge=5, le=1440, description="Lockout duration after consecutive loss breach")
    max_position_exposure_pct: float = Field(25.0, ge=1.0, le=100.0, description="Max notional exposure per position")
    max_total_exposure_pct: float = Field(75.0, ge=1.0, le=200.0, description="Max gross portfolio exposure")
    max_spread_bps: float = Field(10.0, ge=0.5, le=100.0, description="Max allowable bid/ask spread in bps")
    min_daily_volume: int = Field(50000, ge=0, description="Minimum instrument daily volume threshold")
    permitted_hours_start_utc: str = Field("03:45", description="Market open time in UTC (09:15 IST)")
    permitted_hours_end_utc: str = Field("09:45", description="Intraday cutoff time in UTC (15:15 IST)")
    event_blackout_minutes: int = Field(15, ge=0, le=120, description="High-impact news blackout window")
    is_active: bool = Field(True, description="Whether this risk profile is currently active")


class RiskProfileUpdate(BaseModel):
    """Payload to update configurable risk controls."""

    simulated_capital: Optional[float] = Field(None, ge=1000.0)
    risk_per_trade_pct: Optional[float] = Field(None, ge=0.01, le=10.0)
    max_daily_loss_pct: Optional[float] = Field(None, ge=0.1, le=25.0)
    max_open_positions: Optional[int] = Field(None, ge=1, le=20)
    min_reward_to_risk: Optional[float] = Field(None, ge=0.5, le=10.0)
    max_consecutive_losses: Optional[int] = Field(None, ge=1, le=10)
    loss_cooldown_minutes: Optional[int] = Field(None, ge=5, le=1440)
    max_position_exposure_pct: Optional[float] = Field(None, ge=1.0, le=100.0)
    max_total_exposure_pct: Optional[float] = Field(None, ge=1.0, le=200.0)
    max_spread_bps: Optional[float] = Field(None, ge=0.5, le=100.0)
    min_daily_volume: Optional[int] = Field(None, ge=0)
    permitted_hours_start_utc: Optional[str] = None
    permitted_hours_end_utc: Optional[str] = None
    event_blackout_minutes: Optional[int] = Field(None, ge=0, le=120)


class RiskProfileResponse(RiskProfileBase):
    """Registered risk profile response."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class HypotheticalTradeProposal(BaseModel):
    """
    Hypothetical trade proposal submitted to the independent risk gate.
    Does NOT execute any broker order; strictly for simulated risk review.
    """

    symbol: str = Field("NIFTY 50", description="Target instrument")
    market_segment: str = Field("NSE_EQUITY_INTRADAY", description="NSE segment (NSE_EQUITY_INTRADAY, NSE_INDEX_FUTURES, etc.)")
    direction: str = Field(..., description="BUY or SELL")
    proposed_entry_price: float = Field(..., gt=0.0, description="Hypothetical entry price")
    stop_loss_price: float = Field(..., gt=0.0, description="Mandatory stop-loss price level")
    target_price: float = Field(..., gt=0.0, description="Take-profit target price level")
    capital_override: Optional[float] = Field(None, gt=0.0, description="Optional custom capital override")
    context_notes: Optional[str] = Field(None, description="Optional notes on opportunity confluence")
    data_provenance: Optional[str] = Field("SIMULATED", description="Data provenance (REAL, SIMULATED, MIXED, UNKNOWN)")
    require_instrument_master: Optional[bool] = Field(False, description="Strict requirement for authoritative Instrument Master metadata")


class RiskAssessmentResponse(BaseModel):
    """
    Comprehensive result of an independent pre-trade risk evaluation.
    Details gate outcome, position sizing, risk/reward metrics, and statutory cost estimates.
    """

    model_config = ConfigDict(from_attributes=True)

    assessment_id: str
    symbol: str
    market_segment: str
    direction: str
    proposed_entry_price: float
    stop_loss_price: float
    target_price: float
    calculated_quantity: int
    lot_size: int
    max_monetary_loss: float
    reward_to_risk_ratio: float
    estimated_costs: float
    estimated_slippage: float
    current_simulated_exposure: float
    remaining_daily_risk_allowance: float
    gate_decision: str  # APPROVED_FOR_PAPER_REVIEW, REJECTED, BLOCKED_*
    rejection_reasons: List[str]
    is_approved: bool
    data_provenance: str
    is_simulated: bool = True
    assessed_at: datetime
    disclaimer: str = (
        "Independent risk assessment strictly simulates hypothetical position limits and capital risk. "
        "Approval NEVER authorizes or triggers actual live broker execution."
    )


class RiskLimitUsageResponse(BaseModel):
    """Current daily risk utilization, consecutive loss tracking, and lockout status."""

    model_config = ConfigDict(from_attributes=True)

    session_date: str
    simulated_realized_pnl: float
    simulated_unrealized_pnl: float
    total_trades_count: int
    losing_trades_count: int
    consecutive_losses: int
    current_open_positions_count: int
    current_total_exposure: float
    is_loss_limit_reached: bool
    is_lockout_active: bool
    lockout_until: Optional[datetime] = None
    remaining_daily_loss_allowance: float
    updated_at: datetime


class SafetyControlStatusResponse(BaseModel):
    """Master safety and emergency kill-switch status."""

    model_config = ConfigDict(from_attributes=True)

    is_kill_switch_active: bool
    pause_all_alerts: bool
    pause_opportunity_alerts: bool
    pause_risk_assessment: bool
    auto_lockout_active: bool
    last_tripped_at: Optional[datetime] = None
    tripped_by: Optional[str] = None
    trip_reason: Optional[str] = None
    updated_at: datetime


class SafetyControlUpdateRequest(BaseModel):
    """Payload to toggle safety pause flags."""

    pause_all_alerts: Optional[bool] = None
    pause_opportunity_alerts: Optional[bool] = None
    pause_risk_assessment: Optional[bool] = None
    operator: str = Field("OPERATOR")
    reason: Optional[str] = Field(None)


class KillSwitchRequest(BaseModel):
    """Emergency kill switch engagement request."""

    operator: str = Field("OPERATOR", description="Operator identity activating the kill switch")
    reason: str = Field(..., min_length=5, description="Mandatory detailed reason for emergency shutdown")


class ResumeRequest(BaseModel):
    """Manual resume request after kill switch or lockout."""

    operator: str = Field("OPERATOR", description="Operator identity resuming operations")
    acknowledgement: str = Field(..., description="Explicit acknowledgement text (e.g. 'I confirm safety checks passed')")
    reason: str = Field(..., min_length=5, description="Justification for resuming")


class RiskStatusResponse(BaseModel):
    """Telemetry status of Module 16 (Risk Management & Safety Guardrails)."""

    module_16_status: str = "operational"
    active_profile_name: str
    is_kill_switch_active: bool
    is_lockout_active: bool
    daily_loss_limit_reached: bool
    current_open_positions: int
    max_open_positions_allowed: int
    daily_simulated_pnl: float
    remaining_daily_risk_budget: float
    timestamp: datetime
