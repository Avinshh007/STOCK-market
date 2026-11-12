"""
Multi-Factor Market Bias Engine REST Endpoints (Module 12).
Provides directional scoring, factor contributions, multi-timeframe analysis,
conditional market scenarios, historical snapshot logs, and configuration management.
"""

from typing import List, Dict, Optional
from fastapi import APIRouter, Depends, Query, Path, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.services.market_bias.bias_service import MarketBiasService
from backend.app.schemas.market_bias import (
    MarketBiasEvaluationResponse,
    MarketBiasHistoryResponse,
    BiasConfigSchema,
    BiasSystemStatusResponse,
    TimeframeBiasSchema,
    MarketScenarioSchema,
    FactorResultSchema,
    BiasEvaluateRequest,
)

router = APIRouter(prefix="/bias", tags=["Multi-Factor Market Bias Engine"])


@router.get(
    "/status",
    response_model=BiasSystemStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Market Bias Engine Operational Status",
    description="Returns telemetry for Module 12, supported instruments, active config profile, and evaluation count.",
)
def get_bias_status(db: Session = Depends(get_db)) -> BiasSystemStatusResponse:
    return MarketBiasService.get_system_status(db=db)


@router.get(
    "/latest",
    response_model=MarketBiasEvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Latest Market Bias Evaluation",
    description="Retrieves the most recent multi-factor directional assessment for NIFTY 50 or specified index.",
)
def get_latest_bias(
    symbol: str = Query("NIFTY 50", description="Index symbol: NIFTY 50, BANK NIFTY, FINNIFTY"),
    force_refresh: bool = Query(False, description="Whether to bypass cache and recalculate"),
    db: Session = Depends(get_db),
) -> MarketBiasEvaluationResponse:
    return MarketBiasService.get_latest_bias(db=db, symbol=symbol, force_refresh=force_refresh)


@router.get(
    "/instrument/{symbol}",
    response_model=MarketBiasEvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Market Bias for Specific Index",
    description="Returns comprehensive multi-factor directional synthesis for the requested instrument.",
)
def get_bias_for_instrument(
    symbol: str = Path(..., description="Index symbol: NIFTY 50, BANK NIFTY, FINNIFTY"),
    db: Session = Depends(get_db),
) -> MarketBiasEvaluationResponse:
    return MarketBiasService.get_latest_bias(db=db, symbol=symbol)


@router.get(
    "/timeframes/{symbol}",
    response_model=List[TimeframeBiasSchema],
    status_code=status.HTTP_200_OK,
    summary="Multi-Timeframe Trend Assessment",
    description="Returns separate directional assessments across 5m, 15m, 30m, 1h, and 1d timeframes.",
)
def get_timeframe_analysis(
    symbol: str = Path(..., description="Index symbol: NIFTY 50, BANK NIFTY, FINNIFTY"),
    db: Session = Depends(get_db),
) -> List[TimeframeBiasSchema]:
    return MarketBiasService.get_timeframes_bias(db=db, symbol=symbol)


@router.get(
    "/scenarios/{symbol}",
    response_model=Dict[str, MarketScenarioSchema],
    status_code=status.HTTP_200_OK,
    summary="Conditional Market Scenarios",
    description="Generates explainable conditional Bullish, Bearish, and Neutral market scenarios with trigger, confirmation, and invalidation criteria.",
)
def get_market_scenarios(
    symbol: str = Path(..., description="Index symbol: NIFTY 50, BANK NIFTY, FINNIFTY"),
    db: Session = Depends(get_db),
) -> Dict[str, MarketScenarioSchema]:
    return MarketBiasService.get_scenarios(db=db, symbol=symbol)


@router.get(
    "/factors/{symbol}",
    response_model=List[FactorResultSchema],
    status_code=status.HTTP_200_OK,
    summary="Factor Breakdown and Contributions",
    description="Returns detailed scores, normalized weights, weighted contributions, and evidence across all 7 intelligence factors.",
)
def get_factor_breakdown(
    symbol: str = Path(..., description="Index symbol: NIFTY 50, BANK NIFTY, FINNIFTY"),
    db: Session = Depends(get_db),
) -> List[FactorResultSchema]:
    return MarketBiasService.get_factors(db=db, symbol=symbol)


@router.get(
    "/history",
    response_model=MarketBiasHistoryResponse,
    status_code=status.HTTP_200_OK,
    summary="Paginated Historical Bias Evaluations",
    description="Retrieves immutable snapshot records of previous market bias evaluations for auditing and performance verification.",
)
def get_bias_history(
    symbol: Optional[str] = Query(None, description="Optional filter by index symbol"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    db: Session = Depends(get_db),
) -> MarketBiasHistoryResponse:
    return MarketBiasService.get_history(db=db, symbol=symbol, page=page, page_size=page_size)


@router.post(
    "/evaluate",
    response_model=MarketBiasEvaluationResponse,
    status_code=status.HTTP_200_OK,
    summary="Trigger Fresh Multi-Factor Bias Evaluation",
    description="Executes an on-demand evaluation, recalculating technicals, structure, options, sentiment, global cues, and institutional flows.",
)
def evaluate_market_bias(
    payload: BiasEvaluateRequest,
    db: Session = Depends(get_db),
) -> MarketBiasEvaluationResponse:
    return MarketBiasService.evaluate_instrument(
        db=db,
        symbol=payload.symbol,
        timeframe=payload.timeframe,
        persist=True,
    )


@router.get(
    "/config",
    response_model=BiasConfigSchema,
    status_code=status.HTTP_200_OK,
    summary="Active Scoring Framework Configuration",
    description="Returns configured factor weights, classification threshold boundaries, and minimum coverage policies.",
)
def get_bias_config(db: Session = Depends(get_db)) -> BiasConfigSchema:
    return MarketBiasService.get_config(db=db)
