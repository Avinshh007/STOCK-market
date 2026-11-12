"""
Market Data & Simulated Live Feed REST and WebSocket endpoints.
Provides historical candle retrieval, latest quotes, data quality telemetry,
simulation lifecycle controls, and streaming WebSocket tick feeds.
"""

from typing import List, Optional
from datetime import datetime
from fastapi import (
    APIRouter,
    Depends,
    Query,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.logging import app_logger
from backend.app.services.historical_data_service import HistoricalDataService
from backend.app.services.data_quality_service import DataQualityService
from backend.app.services.simulated_feed_service import simulated_feed
from backend.app.schemas.market_data import (
    CandlesQueryResponse,
    LatestQuoteSchema,
    MarketFeedStatusResponse,
    DataQualitySummaryResponse,
    SimulationControlResponse,
)

router = APIRouter(prefix="/market", tags=["Market Data & Live Feed"])


@router.get(
    "/status",
    response_model=MarketFeedStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Market Feed Status",
    description="Returns live feed connection state, stale indicator, and active simulation parameters.",
)
def get_feed_status() -> MarketFeedStatusResponse:
    return simulated_feed.get_status()


@router.get(
    "/candles",
    response_model=CandlesQueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Get Historical Candles",
    description="Queries paginated OHLCV candles across 1m, 5m, 15m, 30m, 1h, and 1d timeframes. Labelled as SIMULATED.",
)
def get_candles(
    instrument_key: str = Query("NSE_INDEX|Nifty 50", description="Instrument identifier"),
    timeframe: str = Query("1m", description="Timeframe: 1m, 5m, 15m, 30m, 1h, 1d"),
    start_time: Optional[datetime] = Query(None, description="Start datetime (ISO)"),
    end_time: Optional[datetime] = Query(None, description="End datetime (ISO)"),
    page: int = Query(1, ge=1, description="Page number"),
    page_size: int = Query(100, ge=1, le=1000, description="Records per page"),
    db: Session = Depends(get_db),
) -> CandlesQueryResponse:
    return HistoricalDataService.get_candles(
        db=db,
        instrument_key=instrument_key,
        timeframe=timeframe,
        start_time=start_time,
        end_time=end_time,
        page=page,
        page_size=page_size,
    )


@router.get(
    "/latest",
    response_model=List[LatestQuoteSchema],
    status_code=status.HTTP_200_OK,
    summary="Get Latest Quotes",
    description="Returns latest snapshot prices/quotes for active simulated instruments.",
)
def get_latest_quotes(
    instrument_key: Optional[str] = Query(None, description="Filter for single instrument"),
) -> List[LatestQuoteSchema]:
    if instrument_key:
        quote = simulated_feed.get_latest_quote(instrument_key)
        return [quote] if quote else []
    return simulated_feed.get_all_latest_quotes()


@router.get(
    "/instruments",
    response_model=List[str],
    status_code=status.HTTP_200_OK,
    summary="List Active Feed Instruments",
    description="Returns list of instruments currently streaming in the market feed.",
)
def get_active_instruments() -> List[str]:
    return list(simulated_feed._quotes.keys())


@router.get(
    "/data-quality",
    response_model=DataQualitySummaryResponse,
    status_code=status.HTTP_200_OK,
    summary="Data Quality Telemetry",
    description="Audits data anomalies, gaps, OHLC integrity, and feed freshness.",
)
def get_data_quality(
    instrument_key: Optional[str] = Query(None, description="Filter by instrument"),
    db: Session = Depends(get_db),
) -> DataQualitySummaryResponse:
    return DataQualityService.get_summary(db=db, instrument_key=instrument_key)


@router.post(
    "/simulation/start",
    response_model=SimulationControlResponse,
    status_code=status.HTTP_200_OK,
    summary="Start Market Simulation",
    description="Launches the background simulated price feed generating realistic live ticks.",
)
async def start_simulation() -> SimulationControlResponse:
    await simulated_feed.start()
    return SimulationControlResponse(
        success=True,
        message="Simulated market feed started successfully.",
        is_simulating=True,
        connection_status="connected",
    )


@router.post(
    "/simulation/stop",
    response_model=SimulationControlResponse,
    status_code=status.HTTP_200_OK,
    summary="Stop Market Simulation",
    description="Halts the simulated price feed generator.",
)
async def stop_simulation() -> SimulationControlResponse:
    await simulated_feed.stop()
    return SimulationControlResponse(
        success=True,
        message="Simulated market feed stopped.",
        is_simulating=False,
        connection_status="disconnected",
    )


@router.websocket("/ws")
async def market_websocket_endpoint(websocket: WebSocket):
    """
    WebSocket endpoint streaming live simulated ticks and candle updates.
    Accepts client subscriptions and broadcasts updates every second.
    """
    await simulated_feed.connect_client(websocket)
    try:
        while True:
            # Keep socket open and receive any incoming ping/subscribe messages
            data = await websocket.receive_text()
            app_logger.debug("Received message from WebSocket client: {}", data)
    except WebSocketDisconnect:
        simulated_feed.disconnect_client(websocket)
    except Exception as exc:
        app_logger.warning("WebSocket connection exception: {}", exc)
        simulated_feed.disconnect_client(websocket)
