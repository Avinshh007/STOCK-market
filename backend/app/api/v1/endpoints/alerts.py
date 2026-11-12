"""
REST API endpoints for Real-Time Alerting, Trade Opportunity Notifications & Lifecycle (Module 15).
"""

from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Path, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.schemas.alerts import (
    AlertRuleCreate,
    AlertRuleUpdate,
    AlertRuleResponse,
    AlertEventResponse,
    AlertListResponse,
    AlertAcknowledgeRequest,
    AlertSnoozeRequest,
    AlertResolveRequest,
    AlertEvaluationRequest,
    AlertEvaluationResponse,
    AlertStatsResponse,
    AlertStatusResponse,
)
from backend.app.services.alerts.alert_service import AlertService

router = APIRouter(prefix="/alerts", tags=["Module 15 - Alerts & Opportunity Engine"])


@router.get(
    "/status",
    response_model=AlertStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Alert Engine Status",
    description="Returns telemetry and health for Module 15 (Alert Engine).",
)
def get_alert_status(db: Session = Depends(get_db)) -> AlertStatusResponse:
    return AlertService.get_system_status(db)


@router.get(
    "/rules",
    response_model=List[AlertRuleResponse],
    status_code=status.HTTP_200_OK,
    summary="List Alert Rules",
    description="Retrieves all registered alert detection rules.",
)
def list_alert_rules(db: Session = Depends(get_db)) -> List[AlertRuleResponse]:
    return AlertService.get_rules(db)


@router.post(
    "/rules",
    response_model=AlertRuleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Alert Rule",
    description="Registers a new configurable alert rule.",
)
def create_alert_rule(payload: AlertRuleCreate, db: Session = Depends(get_db)) -> AlertRuleResponse:
    return AlertService.create_rule(db, payload)


@router.put(
    "/rules/{rule_id}",
    response_model=AlertRuleResponse,
    status_code=status.HTTP_200_OK,
    summary="Update Alert Rule",
    description="Updates an existing alert rule's thresholds, severity, or enabled state.",
)
def update_alert_rule(
    rule_id: int = Path(..., description="ID of rule to update"),
    payload: AlertRuleUpdate = ...,
    db: Session = Depends(get_db),
) -> AlertRuleResponse:
    updated = AlertService.update_rule(db, rule_id, payload)
    if not updated:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Rule {rule_id} not found.")
    return updated


@router.get(
    "/latest",
    response_model=List[AlertEventResponse],
    status_code=status.HTTP_200_OK,
    summary="Latest Alerts",
    description="Retrieves the most recent alerts and trade opportunities.",
)
def get_latest_alerts(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[AlertEventResponse]:
    return AlertService.get_latest_alerts(db, limit)


@router.get(
    "/history",
    response_model=AlertListResponse,
    status_code=status.HTTP_200_OK,
    summary="Alert History (Paginated)",
    description="Retrieves paginated alert history with optional filtering by category, severity, or state.",
)
def get_alert_history(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    category: Optional[str] = Query(None, description="MARKET_BIAS, TECHNICAL, MARKET_STRUCTURE, OPTIONS, NEWS_EVENT, OPPORTUNITY"),
    severity: Optional[str] = Query(None, description="LOW, MEDIUM, HIGH, CRITICAL"),
    state: Optional[str] = Query(None, description="DETECTED, PENDING_CONFIRMATION, CONFIRMED_ALERT, ACKNOWLEDGED, SNOOZED, INVALIDATED, RESOLVED, EXPIRED"),
    db: Session = Depends(get_db),
) -> AlertListResponse:
    return AlertService.get_alerts_history(db, page, page_size, category, severity, state)


@router.get(
    "/stats",
    response_model=AlertStatsResponse,
    status_code=status.HTTP_200_OK,
    summary="Alert Statistics",
    description="Returns aggregate counts of alerts across states, categories, and severities.",
)
def get_alert_stats(db: Session = Depends(get_db)) -> AlertStatsResponse:
    return AlertService.get_stats(db)


@router.post(
    "/evaluate",
    response_model=AlertEvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Evaluate Dynamic Alert Scan",
    description="Triggers dynamic evaluation of alert rules and multi-factor opportunities for target symbol.",
)
def evaluate_alerts(
    payload: AlertEvaluationRequest,
    db: Session = Depends(get_db),
) -> AlertEvaluationResponse:
    return AlertService.evaluate_and_dispatch(db, symbol=payload.symbol, timeframe=payload.timeframe)


@router.get(
    "/{alert_id}",
    response_model=AlertEventResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Alert Details",
    description="Retrieves detailed event payload for a specific alert ID.",
)
def get_alert_details(
    alert_id: str = Path(..., description="Unique alert ID (e.g. alt_xxxxxxxx)"),
    db: Session = Depends(get_db),
) -> AlertEventResponse:
    alert = AlertService.get_alert_by_id(db, alert_id)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Alert '{alert_id}' not found.")
    return alert


@router.post(
    "/{alert_id}/acknowledge",
    response_model=AlertEventResponse,
    status_code=status.HTTP_200_OK,
    summary="Acknowledge Alert",
    description="Marks an active alert as ACKNOWLEDGED.",
)
def acknowledge_alert(
    alert_id: str = Path(..., description="Alert ID to acknowledge"),
    payload: AlertAcknowledgeRequest = AlertAcknowledgeRequest(),
    db: Session = Depends(get_db),
) -> AlertEventResponse:
    alert = AlertService.acknowledge_alert(db, alert_id, operator=payload.operator, note=payload.note)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Alert '{alert_id}' not found.")
    return alert


@router.post(
    "/{alert_id}/snooze",
    response_model=AlertEventResponse,
    status_code=status.HTTP_200_OK,
    summary="Snooze Alert",
    description="Snoozes an alert for a specified duration, suppressing repetitive notifications.",
)
def snooze_alert(
    alert_id: str = Path(..., description="Alert ID to snooze"),
    payload: AlertSnoozeRequest = AlertSnoozeRequest(),
    db: Session = Depends(get_db),
) -> AlertEventResponse:
    alert = AlertService.snooze_alert(db, alert_id, duration_minutes=payload.snooze_duration_minutes, operator=payload.operator, reason=payload.reason)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Alert '{alert_id}' not found.")
    return alert


@router.post(
    "/{alert_id}/resolve",
    response_model=AlertEventResponse,
    status_code=status.HTTP_200_OK,
    summary="Resolve or Invalidate Alert",
    description="Transitions an alert state to RESOLVED or INVALIDATED.",
)
def resolve_alert(
    alert_id: str = Path(..., description="Alert ID to resolve"),
    payload: AlertResolveRequest = ...,
    db: Session = Depends(get_db),
) -> AlertEventResponse:
    alert = AlertService.resolve_alert(db, alert_id, target_state=payload.target_state, reason=payload.reason, operator=payload.operator)
    if not alert:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Alert '{alert_id}' not found.")
    return alert
