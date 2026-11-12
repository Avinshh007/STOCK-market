"""
Technical Analysis & Market Structure REST endpoints.
Exposes indicators, support/resistance, pivot points, candle patterns, trend analysis,
and consolidated market structure overviews.
"""

from typing import Dict, List, Optional, Any
from datetime import datetime, timezone
import pandas as pd
import numpy as np
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.exceptions import ResourceNotFoundError, MarketAnalyzerException, ValidationError
from backend.app.models.system import ModuleStatus
from backend.app.models.instrument import Instrument
from backend.app.models.market_data import MarketCandle
from backend.app.services.historical_data_service import HistoricalDataService
from backend.app.services.indicators_service import TechnicalIndicatorEngine
from backend.app.services.market_structure_service import MarketStructureEngine
from backend.app.schemas.analytics import (
    IndicatorPointSchema,
    IndicatorsQueryResponse,
    PivotsResponse,
    SupportResistanceResponse,
    SupportResistanceZone,
    SwingPoint,
    CandlePatternsResponse,
    CandlePatternItem,
    TrendClassificationResponse,
    MarketStructureOverviewResponse,
)

router = APIRouter(prefix="/analytics", tags=["Technical Analysis & Market Structure"])

VALID_TIMEFRAMES = {"1m", "5m", "15m", "30m", "1h", "1d"}


def _validate_instrument_and_timeframe(
    db: Session, instrument_key: str, timeframe: Optional[str] = None
) -> None:
    """Validates that timeframe is supported and instrument exists in master or candle store."""
    if timeframe and timeframe not in VALID_TIMEFRAMES:
        raise ValidationError(
            f"Unsupported timeframe '{timeframe}'. Supported timeframes are: {sorted(list(VALID_TIMEFRAMES))}"
        )
    inst = db.query(Instrument).filter(Instrument.instrument_key == instrument_key).first()
    has_candles = db.query(MarketCandle).filter(MarketCandle.instrument_key == instrument_key).first()
    if not inst and not has_candles:
        raise ResourceNotFoundError(
            f"Unsupported instrument '{instrument_key}'. Please check instrument master."
        )


def _update_analytics_modules(db: Session):
    """Updates status of Module 5 (Technical Analysis), Module 7 (Market Structure), and Module 8 (Market Regime)."""
    now = datetime.now(timezone.utc)
    for mod_num, name in [(5, "Technical analysis"), (7, "Market structure"), (8, "Market regime")]:
        mod = db.query(ModuleStatus).filter(ModuleStatus.module_number == mod_num).first()
        if mod and mod.status != "operational":
            mod.status = "operational"
            mod.last_heartbeat = now
            mod.details = f"Active calculations serving {name}"
    db.commit()


@router.get(
    "/indicators",
    response_model=IndicatorsQueryResponse,
    status_code=status.HTTP_200_OK,
    summary="Calculate Technical Indicators",
    description="Computes EMAs (9, 20, 50, 200), SMAs (20, 50, 200), RSI (14), MACD (12, 26, 9), ATR (14), Bollinger Bands (20, 2), VWAP, Supertrend, and RVOL.",
)
def get_indicators(
    instrument_key: str = Query("NSE_INDEX|Nifty 50", description="Instrument identifier"),
    timeframe: str = Query("5m", description="Timeframe: 1m, 5m, 15m, 30m, 1h, 1d"),
    limit: int = Query(250, ge=20, le=1000, description="Number of candles to calculate on"),
    db: Session = Depends(get_db),
) -> IndicatorsQueryResponse:
    _validate_instrument_and_timeframe(db, instrument_key, timeframe)
    candles_resp = HistoricalDataService.get_candles(
        db=db,
        instrument_key=instrument_key,
        timeframe=timeframe,
        page=1,
        page_size=limit,
    )
    if not candles_resp.candles:
        raise ResourceNotFoundError(f"No candle data available for '{instrument_key}'.")

    # Compute full indicators
    candle_dicts = [c.model_dump() for c in candles_resp.candles]
    df = TechnicalIndicatorEngine.compute_all_indicators(candle_dicts)

    # Format series rows
    series = []
    for _, row in df.iterrows():
        series.append(
            IndicatorPointSchema(
                timestamp=row["timestamp"],
                close=round(float(row["close"]), 2),
                ema_9=round(float(row["ema_9"]), 2) if pd.notna(row.get("ema_9")) else None,
                ema_20=round(float(row["ema_20"]), 2) if pd.notna(row.get("ema_20")) else None,
                ema_50=round(float(row["ema_50"]), 2) if pd.notna(row.get("ema_50")) else None,
                ema_200=round(float(row["ema_200"]), 2) if pd.notna(row.get("ema_200")) else None,
                sma_20=round(float(row["sma_20"]), 2) if pd.notna(row.get("sma_20")) else None,
                sma_50=round(float(row["sma_50"]), 2) if pd.notna(row.get("sma_50")) else None,
                sma_200=round(float(row["sma_200"]), 2) if pd.notna(row.get("sma_200")) else None,
                rsi_14=round(float(row["rsi_14"]), 2) if pd.notna(row.get("rsi_14")) else None,
                macd=round(float(row["macd"]), 2) if pd.notna(row.get("macd")) else None,
                macd_signal=round(float(row["macd_signal"]), 2) if pd.notna(row.get("macd_signal")) else None,
                macd_hist=round(float(row["macd_hist"]), 2) if pd.notna(row.get("macd_hist")) else None,
                roc_14=round(float(row["roc_14"]), 2) if pd.notna(row.get("roc_14")) else None,
                atr_14=round(float(row["atr_14"]), 2) if pd.notna(row.get("atr_14")) else None,
                bb_upper=round(float(row["bb_upper"]), 2) if pd.notna(row.get("bb_upper")) else None,
                bb_middle=round(float(row["bb_middle"]), 2) if pd.notna(row.get("bb_middle")) else None,
                bb_lower=round(float(row["bb_lower"]), 2) if pd.notna(row.get("bb_lower")) else None,
                bb_percent_b=round(float(row["bb_percent_b"]), 2) if pd.notna(row.get("bb_percent_b")) else None,
                bb_bandwidth=round(float(row["bb_bandwidth"]), 2) if pd.notna(row.get("bb_bandwidth")) else None,
                hv_20=round(float(row["hv_20"]), 2) if pd.notna(row.get("hv_20")) else None,
                vwap=round(float(row["vwap"]), 2) if pd.notna(row.get("vwap")) else None,
                volume_sma_20=round(float(row["volume_sma_20"]), 2) if pd.notna(row.get("volume_sma_20")) else None,
                rvol=round(float(row["rvol"]), 2) if pd.notna(row.get("rvol")) else None,
                supertrend=round(float(row["supertrend"]), 2) if pd.notna(row.get("supertrend")) else None,
                supertrend_direction=float(row["supertrend_direction"]) if pd.notna(row.get("supertrend_direction")) else None,
            )
        )

    last = series[-1].model_dump()
    _update_analytics_modules(db)

    return IndicatorsQueryResponse(
        instrument_key=instrument_key,
        timeframe=timeframe,
        candles_count=len(series),
        is_simulated=True,
        latest_indicators=last,
        series=series,
    )


@router.get(
    "/pivots",
    response_model=PivotsResponse,
    status_code=status.HTTP_200_OK,
    summary="Daily Pivot Points",
    description="Calculates Standard Floor Trader and Fibonacci Pivot levels (P, R1-R3, S1-S3).",
)
def get_pivots(
    instrument_key: str = Query("NSE_INDEX|Nifty 50", description="Instrument identifier"),
    db: Session = Depends(get_db),
) -> PivotsResponse:
    _validate_instrument_and_timeframe(db, instrument_key)
    # Query daily or 1m candles to derive previous day H/L/C
    candles_resp = HistoricalDataService.get_candles(
        db=db, instrument_key=instrument_key, timeframe="1m", page=1, page_size=500
    )
    candle_dicts = [c.model_dump() for c in candles_resp.candles]
    df = TechnicalIndicatorEngine.prepare_dataframe(candle_dicts)
    df["date"] = pd.to_datetime(df["timestamp"]).dt.date

    prev_levels = MarketStructureEngine.calculate_previous_session_levels(df)
    pdh = prev_levels.get("pdh")
    pdl = prev_levels.get("pdl")
    pdc = prev_levels.get("pdc")

    if pdh is None or pdl is None or pdc is None:
        raise MarketAnalyzerException("Insufficient session data to calculate pivots.")

    pivots_data = MarketStructureEngine.calculate_pivots(pdh, pdl, pdc)
    _update_analytics_modules(db)

    return PivotsResponse(
        instrument_key=instrument_key,
        timeframe="1d",
        is_simulated=True,
        pdh=pdh,
        pdl=pdl,
        pdc=pdc,
        **pivots_data,
    )


@router.get(
    "/support-resistance",
    response_model=SupportResistanceResponse,
    status_code=status.HTTP_200_OK,
    summary="Support and Resistance Zones",
    description="Detects confirmed swing highs & lows without look-ahead bias and clusters them into S/R levels.",
)
def get_support_resistance(
    instrument_key: str = Query("NSE_INDEX|Nifty 50", description="Instrument identifier"),
    timeframe: str = Query("5m", description="Timeframe"),
    window: int = Query(2, ge=1, le=10, description="Confirmation window on each side"),
    db: Session = Depends(get_db),
) -> SupportResistanceResponse:
    _validate_instrument_and_timeframe(db, instrument_key, timeframe)
    candles_resp = HistoricalDataService.get_candles(
        db=db, instrument_key=instrument_key, timeframe=timeframe, page=1, page_size=300
    )
    candle_dicts = [c.model_dump() for c in candles_resp.candles]
    df = TechnicalIndicatorEngine.prepare_dataframe(candle_dicts)

    swing_highs, swing_lows = MarketStructureEngine.detect_confirmed_swings(df, window=window)
    zones = MarketStructureEngine.cluster_support_resistance_zones(swing_highs, swing_lows)

    recent_swings = [
        SwingPoint(**h) for h in swing_highs[-10:]
    ] + [
        SwingPoint(**l) for l in swing_lows[-10:]
    ]
    recent_swings.sort(key=lambda s: s.timestamp, reverse=True)

    _update_analytics_modules(db)

    return SupportResistanceResponse(
        instrument_key=instrument_key,
        timeframe=timeframe,
        is_simulated=True,
        supports=[SupportResistanceZone(**s) for s in zones["supports"]],
        resistances=[SupportResistanceZone(**r) for r in zones["resistances"]],
        recent_swings=recent_swings[:15],
    )


@router.get(
    "/candle-patterns",
    response_model=CandlePatternsResponse,
    status_code=status.HTTP_200_OK,
    summary="Detect Candlestick Patterns",
    description="Identifies Doji, Hammer, Shooting Star, Engulfing, and Morning/Evening Star patterns on candle close.",
)
def get_candle_patterns(
    instrument_key: str = Query("NSE_INDEX|Nifty 50", description="Instrument identifier"),
    timeframe: str = Query("5m", description="Timeframe"),
    limit: int = Query(200, ge=10, le=500),
    db: Session = Depends(get_db),
) -> CandlePatternsResponse:
    _validate_instrument_and_timeframe(db, instrument_key, timeframe)
    candles_resp = HistoricalDataService.get_candles(
        db=db, instrument_key=instrument_key, timeframe=timeframe, page=1, page_size=limit
    )
    candle_dicts = [c.model_dump() for c in candles_resp.candles]
    df = TechnicalIndicatorEngine.prepare_dataframe(candle_dicts)

    patterns = MarketStructureEngine.detect_candle_patterns(df)
    _update_analytics_modules(db)

    return CandlePatternsResponse(
        instrument_key=instrument_key,
        timeframe=timeframe,
        is_simulated=True,
        total_patterns=len(patterns),
        patterns=[CandlePatternItem(**p) for p in patterns[-30:]],
    )


@router.get(
    "/trend",
    response_model=TrendClassificationResponse,
    status_code=status.HTTP_200_OK,
    summary="Trend Classification",
    description="Evaluates trend regime: BULLISH, BEARISH, or SIDEWAYS with conviction score.",
)
def get_trend(
    instrument_key: str = Query("NSE_INDEX|Nifty 50", description="Instrument identifier"),
    timeframe: str = Query("5m", description="Timeframe"),
    db: Session = Depends(get_db),
) -> TrendClassificationResponse:
    _validate_instrument_and_timeframe(db, instrument_key, timeframe)
    candles_resp = HistoricalDataService.get_candles(
        db=db, instrument_key=instrument_key, timeframe=timeframe, page=1, page_size=200
    )
    candle_dicts = [c.model_dump() for c in candles_resp.candles]
    df = TechnicalIndicatorEngine.prepare_dataframe(candle_dicts)

    trend_data = MarketStructureEngine.classify_trend(df)
    _update_analytics_modules(db)

    return TrendClassificationResponse(
        instrument_key=instrument_key,
        timeframe=timeframe,
        is_simulated=True,
        **trend_data,
    )


@router.get(
    "/market-structure",
    response_model=MarketStructureOverviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Market Structure Overview",
    description="Consolidates PDH/PDL, PWH/PWL, Opening Range, Gap analysis, Pivots, Key S/R, Trend, and Patterns.",
)
def get_market_structure(
    instrument_key: str = Query("NSE_INDEX|Nifty 50", description="Instrument identifier"),
    timeframe: str = Query("5m", description="Timeframe"),
    db: Session = Depends(get_db),
) -> MarketStructureOverviewResponse:
    _validate_instrument_and_timeframe(db, instrument_key, timeframe)
    candles_resp = HistoricalDataService.get_candles(
        db=db, instrument_key=instrument_key, timeframe=timeframe, page=1, page_size=300
    )
    candle_dicts = [c.model_dump() for c in candles_resp.candles]
    df = TechnicalIndicatorEngine.prepare_dataframe(candle_dicts)
    df["date"] = pd.to_datetime(df["timestamp"]).dt.date

    # 1. Previous session levels
    prev_levels = MarketStructureEngine.calculate_previous_session_levels(df)
    pdh, pdl, pdc = prev_levels["pdh"], prev_levels["pdl"], prev_levels["pdc"]

    # 2. Pivots
    pivots_raw = MarketStructureEngine.calculate_pivots(pdh, pdl, pdc) if (pdh and pdl and pdc) else {}
    pivots_resp = PivotsResponse(
        instrument_key=instrument_key,
        timeframe="1d",
        is_simulated=True,
        pdh=pdh, pdl=pdl, pdc=pdc,
        **pivots_raw,
    )

    # 3. Opening range & Gap
    opening_range = MarketStructureEngine.calculate_opening_range(df, minutes=30)
    gap_info = MarketStructureEngine.classify_gap(df, prev_levels)

    # 4. Swings and S/R
    swing_highs, swing_lows = MarketStructureEngine.detect_confirmed_swings(df, window=2)
    zones = MarketStructureEngine.cluster_support_resistance_zones(swing_highs, swing_lows)

    # 5. Trend
    trend_dict = MarketStructureEngine.classify_trend(df)
    trend_resp = TrendClassificationResponse(
        instrument_key=instrument_key,
        timeframe=timeframe,
        is_simulated=True,
        **trend_dict,
    )

    # 6. Patterns
    patterns_raw = MarketStructureEngine.detect_candle_patterns(df)
    pattern_items = [CandlePatternItem(**p) for p in patterns_raw[-15:]]

    _update_analytics_modules(db)

    return MarketStructureOverviewResponse(
        instrument_key=instrument_key,
        timeframe=timeframe,
        is_simulated=True,
        label="SIMULATED TEST DATA - NOT REAL MARKET PRICES",
        previous_day={
            "pdh": pdh, "pdl": pdl, "pdo": prev_levels.get("pdo"), "pdc": pdc,
        },
        previous_week={
            "pwh": prev_levels.get("pwh"), "pwl": prev_levels.get("pwl"), "pwc": prev_levels.get("pwc"),
        },
        opening_range=opening_range,
        gap=gap_info,
        trend=trend_resp,
        pivots=pivots_resp,
        key_supports=[SupportResistanceZone(**s) for s in zones["supports"][:5]],
        key_resistances=[SupportResistanceZone(**r) for r in zones["resistances"][:5]],
        recent_patterns=pattern_items,
    )
