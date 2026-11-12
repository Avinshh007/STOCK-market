"""
Instrument Master REST endpoints.
Exposes paginated listing, multi-field search, key lookup, status, and refresh.
"""

from typing import Optional
from fastapi import APIRouter, Depends, Query, Path, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.services.instrument_service import InstrumentService
from backend.app.schemas.instrument import (
    InstrumentSchema,
    InstrumentPaginationResponse,
    InstrumentSearchResponse,
    InstrumentSyncStatusResponse,
    InstrumentRefreshResponse,
)

router = APIRouter(prefix="/instruments", tags=["Instrument Master"])


@router.get(
    "",
    response_model=InstrumentPaginationResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Paginated Instruments",
    description="Returns paginated master records with optional exchange and asset_type filters.",
)
def get_instruments(
    page: int = Query(1, ge=1, description="Page number (1-based)"),
    page_size: int = Query(50, ge=1, le=500, description="Records per page"),
    asset_type: Optional[str] = Query(None, description="Filter: STOCK, INDEX, FUTURE, OPTION"),
    exchange: Optional[str] = Query(None, description="Filter: NSE, BSE, MCX"),
    db: Session = Depends(get_db),
) -> InstrumentPaginationResponse:
    return InstrumentService.get_instruments(
        db=db,
        page=page,
        page_size=page_size,
        asset_type=asset_type,
        exchange=exchange,
    )


@router.get(
    "/search",
    response_model=InstrumentSearchResponse,
    status_code=status.HTTP_200_OK,
    summary="Search Instruments",
    description="Searches trading symbols and names across stocks, indices, futures, and options.",
)
def search_instruments(
    q: str = Query(..., min_length=1, description="Search query string"),
    asset_type: Optional[str] = Query(None, description="Optional filter: STOCK, INDEX, FUTURE, OPTION"),
    exchange: Optional[str] = Query(None, description="Optional filter: NSE, BSE, MCX"),
    limit: int = Query(50, ge=1, le=200, description="Max results to return"),
    db: Session = Depends(get_db),
) -> InstrumentSearchResponse:
    return InstrumentService.search_instruments(
        db=db,
        query=q,
        asset_type=asset_type,
        exchange=exchange,
        limit=limit,
    )


@router.get(
    "/status",
    response_model=InstrumentSyncStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Instrument Master Sync Status",
    description="Reports total instrument counts, breakdown by asset type, and last refresh timestamp.",
)
def get_sync_status(db: Session = Depends(get_db)) -> InstrumentSyncStatusResponse:
    return InstrumentService.get_sync_status(db=db)


@router.post(
    "/refresh",
    response_model=InstrumentRefreshResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh Instrument Master",
    description="Downloads latest instrument master from Upstox, parses records, and updates database.",
)
def refresh_instruments(db: Session = Depends(get_db)) -> InstrumentRefreshResponse:
    return InstrumentService.refresh_from_upstox(db=db)


@router.get(
    "/{instrument_key:path}",
    response_model=InstrumentSchema,
    status_code=status.HTTP_200_OK,
    summary="Get Instrument by Key",
    description="Returns detailed specifications for an exact instrument key (e.g., 'NSE_EQ|INE002A01018').",
)
def get_instrument_by_key(
    instrument_key: str = Path(..., description="Unique instrument key"),
    db: Session = Depends(get_db),
) -> InstrumentSchema:
    return InstrumentService.get_instrument_by_key(db=db, instrument_key=instrument_key)
