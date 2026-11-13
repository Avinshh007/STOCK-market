"""
REST API endpoints for Independent Risk Management & Safety Guardrails (Module 16).
"""

from typing import List
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.security import get_current_operator, require_operator_role
from backend.app.models.operator import OperatorUser
from backend.app.models.system import SystemAuditLog

require_operator = require_operator_role(["ADMIN", "OPERATOR"])
from backend.app.schemas.risk import (
    RiskProfileUpdate,
    RiskProfileResponse,
    HypotheticalTradeProposal,
    RiskAssessmentResponse,
    RiskLimitUsageResponse,
    RiskStatusResponse,
)
from backend.app.services.risk.risk_service import RiskService

router = APIRouter(prefix="/risk", tags=["Module 16 - Risk Management"])


@router.get(
    "/status",
    response_model=RiskStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Risk Engine Status",
    description="Returns telemetry and health for Module 16 (Risk Management Engine).",
)
def get_risk_status(db: Session = Depends(get_db)) -> RiskStatusResponse:
    return RiskService.get_system_status(db)


@router.get(
    "/profile",
    response_model=RiskProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Active Risk Profile",
    description="Retrieves active risk parameters, loss limits, and trading hour controls.",
)
def get_risk_profile(db: Session = Depends(get_db)) -> RiskProfileResponse:
    return RiskService.get_active_profile(db)


@router.put(
    "/profile",
    response_model=RiskProfileResponse,
    status_code=status.HTTP_200_OK,
    summary="Update Risk Profile",
    description="Modifies configurable risk limits and position exposure thresholds.",
)
def update_risk_profile(
    payload: RiskProfileUpdate,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
) -> RiskProfileResponse:
    res = RiskService.update_profile(db, payload)

    audit = SystemAuditLog(
        event_type="RISK_PROFILE_UPDATED",
        source=f"OPERATOR:{current_op.username}",
        message=f"Operator '{current_op.username}' updated risk profile parameters.",
        level="WARNING",
    )
    db.add(audit)
    db.commit()

    return res


@router.post(
    "/assess",
    response_model=RiskAssessmentResponse,
    status_code=status.HTTP_200_OK,
    summary="Assess Hypothetical Trade Proposal",
    description="Independently evaluates a proposed hypothetical trade against 12 risk gates without placing orders.",
)
def assess_trade_proposal(
    payload: HypotheticalTradeProposal,
    db: Session = Depends(get_db),
) -> RiskAssessmentResponse:
    return RiskService.assess_hypothetical_proposal(db, payload)


@router.get(
    "/assessments",
    response_model=List[RiskAssessmentResponse],
    status_code=status.HTTP_200_OK,
    summary="Risk Assessment History",
    description="Returns recent pre-trade risk evaluation audit records.",
)
def get_assessment_history(
    limit: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
) -> List[RiskAssessmentResponse]:
    return RiskService.get_assessment_history(db, limit)


@router.get(
    "/limits",
    response_model=RiskLimitUsageResponse,
    status_code=status.HTTP_200_OK,
    summary="Daily Risk Limit Usage",
    description="Returns current daily simulated PnL, loss limit budget, and consecutive loss tracking.",
)
def get_risk_limits(db: Session = Depends(get_db)) -> RiskLimitUsageResponse:
    return RiskService.get_limits_usage(db)


@router.get(
    "/exposure",
    response_model=RiskLimitUsageResponse,
    status_code=status.HTTP_200_OK,
    summary="Simulated Exposure Status",
    description="Returns open position count and total gross portfolio exposure.",
)
def get_exposure_status(db: Session = Depends(get_db)) -> RiskLimitUsageResponse:
    return RiskService.get_limits_usage(db)
