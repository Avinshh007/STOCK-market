"""
Global Market Context and Institutional Flow (FII/DII) REST endpoints.
Provides multi-asset international indices, commodities, currencies, volatility,
GIFT Nifty status, EOD institutional flow analysis, and explainable global cues.
"""

from typing import Optional
from datetime import date
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.services.global_market.global_market_service import GlobalMarketService
from backend.app.services.global_market.flow_service import FlowService
from backend.app.services.global_market.cue_engine import GlobalCueEngine
from backend.app.schemas.global_market import (
    GlobalInstrumentListResponse,
    GlobalSnapshotListResponse,
    GlobalMarketSummaryResponse,
    GlobalCueResponse,
    GlobalSystemStatusResponse,
    GlobalSyncResponse,
    GlobalSyncLogsListResponse,
    InstitutionalFlowSchema,
    FlowsListResponse,
    FlowSummaryResponse,
)

router = APIRouter(prefix="/global", tags=["Global Market Intelligence"])
flows_router = APIRouter(prefix="/flows", tags=["Institutional Flows (FII/DII)"])


# ==============================================================================
# GLOBAL MARKET ENDPOINTS (/api/v1/global)
# ==============================================================================

@router.get(
    "/status",
    response_model=GlobalSystemStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Global Market & Institutional Flow Operational Status",
    description="Returns telemetry across Module 10 (Global cues), Module 11 (FII/DII), data freshness, and GIFT Nifty licensing state.",
)
def get_global_system_status(db: Session = Depends(get_db)) -> GlobalSystemStatusResponse:
    return GlobalMarketService.get_system_status(db=db)


@router.get(
    "/instruments",
    response_model=GlobalInstrumentListResponse,
    status_code=status.HTTP_200_OK,
    summary="Registered Global Market Instruments",
    description="Lists tracked US indices, commodities, currency pairs, volatility gauges, and derivative benchmarks.",
)
def get_global_instruments(
    category: Optional[str] = Query(None, description="Asset category: US_EQUITY, COMMODITY, CURRENCY, VOLATILITY, INDEX_DERIVATIVE"),
    is_enabled: Optional[bool] = Query(None, description="Filter by active status"),
    db: Session = Depends(get_db),
) -> GlobalInstrumentListResponse:
    return GlobalMarketService.get_instruments(db=db, category=category, is_enabled=is_enabled)


@router.get(
    "/snapshots",
    response_model=GlobalSnapshotListResponse,
    status_code=status.HTTP_200_OK,
    summary="Global Market Snapshot History",
    description="Paginated point-in-time quotes, price changes, and data freshness across international assets.",
)
def get_global_snapshots(
    symbol: Optional[str] = Query(None, description="Instrument symbol (e.g. SPX, BRENT, USDINR, INDIA_VIX)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(50, ge=1, le=200, description="Items per page"),
    is_simulated: Optional[bool] = Query(None, description="Filter by simulated provenance"),
    db: Session = Depends(get_db),
) -> GlobalSnapshotListResponse:
    return GlobalMarketService.get_snapshots(
        db=db,
        symbol=symbol,
        page=page,
        page_size=page_size,
        is_simulated=is_simulated,
    )


@router.get(
    "/summary",
    response_model=GlobalMarketSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Grouped Global Market Overview",
    description="Returns current quotes and percentage changes grouped into US indices, commodities, currencies, volatility, and GIFT Nifty.",
)
def get_global_market_summary(db: Session = Depends(get_db)) -> GlobalMarketSummaryResponse:
    return GlobalMarketService.get_market_summary(db=db)


@router.get(
    "/cues",
    response_model=GlobalCueResponse,
    status_code=status.HTTP_200_OK,
    summary="Explainable Multi-Asset Global Cue Synthesis",
    description="Synthesizes US momentum, crude oil impact, currency pressure, VIX hedging costs, and institutional flows into an explainable risk environment and Indian directional bias.",
)
def get_global_cues(db: Session = Depends(get_db)) -> GlobalCueResponse:
    return GlobalCueEngine.evaluate_cues(db=db)


@router.get(
    "/sync-logs",
    response_model=GlobalSyncLogsListResponse,
    status_code=status.HTTP_200_OK,
    summary="Global Data Provider Audit Logs",
    description="Paginated synchronization audit history including HTTP response codes, latency, and error tracking.",
)
def get_global_sync_logs(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    provider: Optional[str] = Query(None, description="Filter by provider name"),
    db: Session = Depends(get_db),
) -> GlobalSyncLogsListResponse:
    return GlobalMarketService.get_sync_logs(
        db=db,
        page=page,
        page_size=page_size,
        provider=provider,
    )


@router.post(
    "/sync",
    response_model=GlobalSyncResponse,
    status_code=status.HTTP_200_OK,
    summary="Trigger Global Market & Flow Sync",
    description="Polls external providers (Yahoo Finance, GIFT Nifty, NSE) or resilient test fallbacks, updates snapshots, and evaluates cues.",
)
def sync_global_market(db: Session = Depends(get_db)) -> GlobalSyncResponse:
    return GlobalMarketService.sync_all(db=db)


# ==============================================================================
# INSTITUTIONAL FLOW ENDPOINTS (/api/v1/flows)
# ==============================================================================

@flows_router.get(
    "/status",
    response_model=FlowSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Institutional Flow Status & Current Trend",
    description="Returns the latest institutional cash flow summary, cumulative metrics, and trend classification.",
)
def get_flow_status(db: Session = Depends(get_db)) -> FlowSummaryResponse:
    return FlowService.get_flow_summary(db=db)


@flows_router.get(
    "/latest",
    response_model=Optional[InstitutionalFlowSchema],
    status_code=status.HTTP_200_OK,
    summary="Latest Institutional Cash Flow Figure",
    description="Returns the most recent single trading day official FII and DII gross and net cash market figures.",
)
def get_latest_flow(db: Session = Depends(get_db)) -> Optional[InstitutionalFlowSchema]:
    return FlowService.get_latest_flow(db=db)


@flows_router.get(
    "/history",
    response_model=FlowsListResponse,
    status_code=status.HTTP_200_OK,
    summary="Paginated Institutional Cash Flow History",
    description="Returns historical daily FII and DII buy/sell/net cash market flows in ₹ Crores.",
)
def get_flow_history(
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(20, ge=1, le=100, description="Items per page"),
    start_date: Optional[date] = Query(None, description="Start date filter (YYYY-MM-DD)"),
    end_date: Optional[date] = Query(None, description="End date filter (YYYY-MM-DD)"),
    market_segment: str = Query("CASH", description="Market segment: CASH or DERIVATIVES"),
    db: Session = Depends(get_db),
) -> FlowsListResponse:
    return FlowService.get_flow_history(
        db=db,
        page=page,
        page_size=page_size,
        start_date=start_date,
        end_date=end_date,
        market_segment=market_segment,
    )


@flows_router.get(
    "/summary",
    response_model=FlowSummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Institutional Flow Multi-Day Cumulative Analysis",
    description="Calculates 5-day, 10-day, and 20-day cumulative net flows, trend directions, and institutional divergence.",
)
def get_flow_summary(
    market_segment: str = Query("CASH", description="Market segment: CASH or DERIVATIVES"),
    db: Session = Depends(get_db),
) -> FlowSummaryResponse:
    return FlowService.get_flow_summary(db=db, market_segment=market_segment)
