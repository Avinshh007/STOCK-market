"""
REST API endpoints for Safety Controls & Emergency Kill Switch (Module 16).
"""

from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_operator, require_operator_role
from backend.app.models.operator import OperatorUser

require_operator = require_operator_role(["ADMIN", "OPERATOR"])
from backend.app.schemas.risk import (
    SafetyControlStatusResponse,
    SafetyControlUpdateRequest,
    KillSwitchRequest,
    ResumeRequest,
)
from backend.app.services.risk.risk_service import RiskService

router = APIRouter(prefix="/safety", tags=["Module 16 - Safety & Kill Switch"])


@router.get(
    "/status",
    response_model=SafetyControlStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Safety Control Status",
    description="Returns current kill switch status, safety pause flags, and lockout conditions.",
)
def get_safety_status(db: Session = Depends(get_db)) -> SafetyControlStatusResponse:
    return RiskService.get_safety_status(db)


@router.post(
    "/controls",
    response_model=SafetyControlStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Update Safety Controls",
    description="Toggles fine-grained safety pause flags for alerts, opportunities, and risk assessment.",
)
def update_safety_controls(
    payload: SafetyControlUpdateRequest,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
) -> SafetyControlStatusResponse:
    payload.operator = current_op.username
    return RiskService.update_safety_controls(db, payload)


@router.post(
    "/kill-switch",
    response_model=SafetyControlStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Activate Emergency Kill Switch",
    description="Immediately trips the emergency kill switch, blocking confirmed opportunity alerts and risk approvals.",
)
def trip_kill_switch(
    payload: KillSwitchRequest,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
) -> SafetyControlStatusResponse:
    payload.operator = current_op.username
    return RiskService.trip_kill_switch(db, payload)


@router.post(
    "/resume",
    response_model=SafetyControlStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Manual Operations Resume",
    description="Deactivates emergency kill switch after explicit manual acknowledgement and validation.",
)
def resume_operations(
    payload: ResumeRequest,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
) -> SafetyControlStatusResponse:
    payload.operator = current_op.username
    ok, msg, state = RiskService.resume_operations(db, payload)
    if not ok:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=msg)
    return state
