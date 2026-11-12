"""
Pydantic schemas for Real-Time Alerting, Trade Opportunity Notifications & Lifecycle (Module 15).
Defines request and response structures for alert rules, events, evaluations, and stats.
"""

from datetime import datetime
from typing import List, Dict, Optional, Any
from pydantic import BaseModel, Field, ConfigDict


class AlertRuleBase(BaseModel):
    """Base schema for an alert rule."""

    rule_name: str = Field(..., max_length=100, description="Unique human-readable rule identifier")
    symbol: Optional[str] = Field(None, max_length=50, description="Target symbol (e.g. NIFTY 50), or None for all")
    category: str = Field(..., description="MARKET_BIAS, TECHNICAL, MARKET_STRUCTURE, OPTIONS, NEWS_EVENT, OPPORTUNITY")
    trigger_type: str = Field(..., description="Specific trigger pattern (e.g. STRONG_BULLISH_BIAS, EMA_9_20_CROSSOVER)")
    description: Optional[str] = Field(None, max_length=255)
    threshold_parameters: Dict[str, Any] = Field(default_factory=dict, description="Configurable threshold parameters")
    severity: str = Field("MEDIUM", description="LOW, MEDIUM, HIGH, CRITICAL")
    is_enabled: bool = Field(True, description="Whether rule actively scans")
    cooldown_minutes: int = Field(15, ge=1, le=1440, description="Suppression window for identical conditions")


class AlertRuleCreate(AlertRuleBase):
    """Request payload to create a new alert rule."""
    pass


class AlertRuleUpdate(BaseModel):
    """Request payload to update an existing alert rule."""

    symbol: Optional[str] = None
    description: Optional[str] = None
    threshold_parameters: Optional[Dict[str, Any]] = None
    severity: Optional[str] = None
    is_enabled: Optional[bool] = None
    cooldown_minutes: Optional[int] = Field(None, ge=1, le=1440)


class AlertRuleResponse(AlertRuleBase):
    """Response payload for a registered alert rule."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    threshold_parameters_json: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class AlertEventResponse(BaseModel):
    """Detailed response schema for an individual alert event."""

    model_config = ConfigDict(from_attributes=True)

    id: Optional[int] = None
    alert_id: str
    rule_id: Optional[int] = None
    fingerprint: str
    symbol: str
    category: str
    trigger_type: str
    direction: Optional[str] = None  # BULLISH, BEARISH, NEUTRAL
    severity: str
    state: str  # DETECTED, PENDING_CONFIRMATION, CONFIRMED_ALERT, ACKNOWLEDGED, SNOOZED, INVALIDATED, RESOLVED, EXPIRED
    trigger_description: str
    reference_price: float
    market_timestamp: datetime
    detection_timestamp: datetime
    indicator_values: Dict[str, Any] = Field(default_factory=dict)
    supporting_evidence: List[str] = Field(default_factory=list)
    invalidation_condition: Optional[str] = None
    confidence_label: str = "MODERATE_CONVICTION"
    data_provenance: str = "SIMULATED"
    is_simulated: bool = True
    snoozed_until: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime


class AlertListResponse(BaseModel):
    """Paginated response containing alert events."""

    total_count: int
    page: int
    page_size: int
    alerts: List[AlertEventResponse]


class AlertAcknowledgeRequest(BaseModel):
    """Payload to acknowledge an active alert."""

    operator: str = Field("OPERATOR", description="Operator identity acknowledging the alert")
    note: Optional[str] = Field(None, description="Optional acknowledgement comment")


class AlertSnoozeRequest(BaseModel):
    """Payload to snooze an active alert."""

    snooze_duration_minutes: int = Field(30, ge=1, le=1440, description="Duration in minutes to snooze notifications")
    operator: str = Field("OPERATOR")
    reason: Optional[str] = None


class AlertResolveRequest(BaseModel):
    """Payload to manually resolve or invalidate an alert."""

    target_state: str = Field("RESOLVED", description="RESOLVED or INVALIDATED")
    reason: str = Field(..., description="Justification for resolving/invalidating")
    operator: str = Field("OPERATOR")


class AlertEvaluationRequest(BaseModel):
    """Request payload to manually trigger multi-factor opportunity evaluation."""

    symbol: str = Field("NIFTY 50", description="Target symbol to scan")
    timeframe: str = Field("15m", description="Candle timeframe")


class AlertEvaluationResponse(BaseModel):
    """Response returned after scanning market condition rules."""

    symbol: str
    timeframe: str
    evaluation_timestamp: datetime
    feed_status: str
    is_feed_connected: bool
    is_stale_data: bool
    data_provenance: str
    total_rules_evaluated: int
    new_alerts_count: int
    suppressed_cooldown_count: int
    alerts: List[AlertEventResponse]


class AlertStatsResponse(BaseModel):
    """Aggregate statistics for alert activity."""

    total_alerts_generated: int
    active_confirmed_alerts: int
    pending_confirmation_alerts: int
    acknowledged_alerts: int
    snoozed_alerts: int
    invalidated_alerts: int
    resolved_alerts: int
    expired_alerts: int
    alerts_by_category: Dict[str, int]
    alerts_by_severity: Dict[str, int]


class AlertStatusResponse(BaseModel):
    """Telemetry status of Module 15 (Alert Engine)."""

    module_15_status: str = "operational"
    is_scanning_enabled: bool = True
    total_rules_registered: int
    active_rules_count: int
    last_scan_timestamp: Optional[datetime] = None
    feed_connection_status: str
    data_quality_status: str
    cooldown_suppression_active: bool = True
    disclaimer: str = (
        "Alerts reflect heuristic rule confluences on simulated or historical market data. "
        "Alerts are NOT live trading recommendations, signals, or guarantees of price direction."
    )
    timestamp: datetime


class AlertSchedulerStatusResponse(BaseModel):
    """Telemetry status of the background APScheduler."""

    is_running: bool
    is_paused: bool
    job_id: str
    interval_seconds: int
    target_symbols: List[str]
    execution_count: int
    next_run_time: Optional[str] = None
    last_successful_run: Optional[str] = None
    last_failed_run: Optional[str] = None
    last_error: Optional[str] = None
    total_alerts_dispatched: int
    total_alerts_expired: int
    market_session_open: bool
    market_session_message: str


class SchedulerControlRequest(BaseModel):
    """Payload to pause or resume background scheduling."""

    operator: str = Field("OPERATOR", min_length=3, description="Authenticated operator identity")
    reason: Optional[str] = Field(None, description="Reason for pause/resume action")


class SchedulerTriggerRequest(BaseModel):
    """Payload to trigger an immediate scan iteration."""

    force: bool = Field(True, description="Whether to bypass market hours restriction")
    operator: str = Field("OPERATOR", min_length=3, description="Operator initiating trigger")


class SchedulerTriggerResponse(BaseModel):
    """Response returned after manual scan trigger."""

    status: str
    timestamp: str
    alerts_dispatched: int
    alerts_expired: int
    session_open: bool
    message: str
    error: Optional[str] = None

