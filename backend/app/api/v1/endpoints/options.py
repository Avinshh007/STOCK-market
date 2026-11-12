"""
Options Analytics REST endpoints.
Provides normalized option chains, Greeks, Open Interest analytics, Put-Call Ratios,
Max Pain, Implied Volatility skew curves, and multi-expiry comparisons.
"""

from typing import Dict, List, Optional, Any
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from backend.app.core.database import get_db
from backend.app.core.exceptions import ResourceNotFoundError, ValidationError, MarketAnalyzerException
from backend.app.models.system import ModuleStatus
from backend.app.services.options_service import OptionsAnalyticsService, SUPPORTED_UNDERLYINGS
from backend.app.schemas.options import (
    OptionChainResponse,
    GreeksTableResponse,
    PCRResponse,
    MaxPainResponse,
    OIAnalysisResponse,
    IVAnalysisResponse,
    ExpiryAnalysisResponse,
    OptionsSimulationStatusResponse,
    ExpiryOverviewItem,
)

router = APIRouter(prefix="/options", tags=["Options Analytics & Derivative Intelligence"])


def _validate_underlying(underlying_key: str) -> None:
    """Validates that underlying is supported in the options engine."""
    if underlying_key not in SUPPORTED_UNDERLYINGS:
        raise ResourceNotFoundError(
            f"Unsupported underlying '{underlying_key}'. Supported derivatives: {list(SUPPORTED_UNDERLYINGS.keys())}"
        )


def _parse_or_default_expiry(expiry_str: Optional[str], db: Optional[Session] = None) -> datetime:
    """Parses optional expiry string (YYYY-MM-DD) or returns nearest upcoming Tuesday expiry."""
    if expiry_str:
        try:
            parsed = datetime.fromisoformat(expiry_str.replace("Z", "+00:00"))
            if parsed.tzinfo is None:
                parsed = parsed.replace(tzinfo=timezone.utc)
            return parsed
        except ValueError:
            try:
                d = datetime.strptime(expiry_str, "%Y-%m-%d")
                return datetime(d.year, d.month, d.day, 10, 0, 0, tzinfo=timezone.utc)
            except ValueError:
                raise ValidationError(f"Invalid expiry format '{expiry_str}'. Expected YYYY-MM-DD or ISO string.")
    expiries = OptionsAnalyticsService.get_upcoming_expiries(count=1, db=db)
    return expiries[0]


def _update_options_module_status(db: Session, underlying_symbol: str) -> None:
    """Updates Module 6 (Options analytics) status to operational."""
    mod6 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 6).first()
    if mod6:
        mod6.status = "operational"
        mod6.last_heartbeat = datetime.now(timezone.utc)
        mod6.details = f"Options calculations active for {underlying_symbol}"
        db.commit()


@router.get(
    "/chain",
    response_model=OptionChainResponse,
    status_code=status.HTTP_200_OK,
    summary="Normalized Option Chain",
    description="Returns full side-by-side matrix of Call and Put options with pricing, OI, volume, and Greeks.",
)
def get_option_chain(
    underlying_key: str = Query("NSE_INDEX|Nifty 50", description="Underlying instrument key"),
    expiry: Optional[str] = Query(None, description="Expiry date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
) -> OptionChainResponse:
    _validate_underlying(underlying_key)
    exp_dt = _parse_or_default_expiry(expiry, db=db)

    chain_data = OptionsAnalyticsService.generate_synthetic_chain(
        underlying_key=underlying_key,
        expiry=exp_dt,
        db=db,
    )
    # Persist snapshot for historical analytics & trend tracking
    OptionsAnalyticsService.persist_snapshot(db, chain_data)
    _update_options_module_status(db, chain_data["underlying_symbol"])

    return OptionChainResponse(**chain_data)


@router.get(
    "/greeks",
    response_model=GreeksTableResponse,
    status_code=status.HTTP_200_OK,
    summary="Option Greeks Table",
    description="Computes Delta, Gamma, Theta (per calendar day), Vega (per 1% IV), and Rho (per 1% rate) across strikes.",
)
def get_option_greeks(
    underlying_key: str = Query("NSE_INDEX|Nifty 50", description="Underlying instrument key"),
    expiry: Optional[str] = Query(None, description="Expiry date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
) -> GreeksTableResponse:
    _validate_underlying(underlying_key)
    exp_dt = _parse_or_default_expiry(expiry, db=db)

    chain_data = OptionsAnalyticsService.generate_synthetic_chain(
        underlying_key=underlying_key,
        expiry=exp_dt,
        db=db,
    )
    _update_options_module_status(db, chain_data["underlying_symbol"])

    greeks_list = []
    for row in chain_data["chain"]:
        c = row["call"]
        p = row["put"]
        greeks_list.append({
            "strike": row["strike"],
            "is_atm": row["is_atm"],
            "call_delta": c["delta"],
            "call_gamma": c["gamma"],
            "call_theta": c["theta"],
            "call_vega": c["vega"],
            "call_rho": c["rho"],
            "call_iv": c["iv"],
            "put_delta": p["delta"],
            "put_gamma": p["gamma"],
            "put_theta": p["theta"],
            "put_vega": p["vega"],
            "put_rho": p["rho"],
            "put_iv": p["iv"],
        })

    return GreeksTableResponse(
        underlying_key=underlying_key,
        underlying_symbol=chain_data["underlying_symbol"],
        underlying_price=chain_data["underlying_price"],
        expiry=exp_dt,
        days_to_expiry=chain_data["days_to_expiry"],
        exercise_style=chain_data.get("exercise_style", "European (CE/PE)"),
        settlement_type=chain_data.get("settlement_type", "CASH_SETTLED"),
        is_simulated=True,
        greeks=greeks_list,
    )


@router.get(
    "/pcr",
    response_model=PCRResponse,
    status_code=status.HTTP_200_OK,
    summary="Put-Call Ratio (PCR)",
    description="Calculates PCR based on Open Interest and Volume, plus historical sentiment drift.",
)
def get_pcr(
    underlying_key: str = Query("NSE_INDEX|Nifty 50", description="Underlying instrument key"),
    expiry: Optional[str] = Query(None, description="Expiry date (YYYY-MM-DD)"),
    oversold_threshold: float = Query(1.30, ge=0.5, le=5.0, description="Heuristic threshold for oversold / bullish bias"),
    overbought_threshold: float = Query(0.70, ge=0.1, le=2.0, description="Heuristic threshold for overbought / bearish bias"),
    db: Session = Depends(get_db),
) -> PCRResponse:
    _validate_underlying(underlying_key)
    exp_dt = _parse_or_default_expiry(expiry, db=db)

    chain_data = OptionsAnalyticsService.generate_synthetic_chain(
        underlying_key=underlying_key,
        expiry=exp_dt,
        db=db,
    )
    OptionsAnalyticsService.persist_snapshot(db, chain_data)
    _update_options_module_status(db, chain_data["underlying_symbol"])

    pcr_oi = chain_data["pcr_oi"]
    interpretation = OptionsAnalyticsService.interpret_pcr(
        pcr_oi,
        oversold_threshold=oversold_threshold,
        overbought_threshold=overbought_threshold,
    )

    trend = OptionsAnalyticsService.get_historical_pcr_trend(db, underlying_key, limit=10)

    return PCRResponse(
        underlying_key=underlying_key,
        underlying_symbol=chain_data["underlying_symbol"],
        expiry=exp_dt,
        pcr_oi=pcr_oi,
        pcr_volume=chain_data["pcr_volume"],
        total_call_oi=chain_data["total_call_oi"],
        total_put_oi=chain_data["total_put_oi"],
        total_call_volume=chain_data["total_call_volume"],
        total_put_volume=chain_data["total_put_volume"],
        interpretation=interpretation,
        oversold_threshold=oversold_threshold,
        overbought_threshold=overbought_threshold,
        nature_of_signal="HEURISTIC_SENTIMENT_INDICATOR (Not a directional prediction)",
        pcr_trend=trend,
        is_simulated=True,
    )


@router.get(
    "/max-pain",
    response_model=MaxPainResponse,
    status_code=status.HTTP_200_OK,
    summary="Max Pain Analysis",
    description="Identifies the strike where option writers face minimum aggregate financial loss.",
)
def get_max_pain(
    underlying_key: str = Query("NSE_INDEX|Nifty 50", description="Underlying instrument key"),
    expiry: Optional[str] = Query(None, description="Expiry date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
) -> MaxPainResponse:
    _validate_underlying(underlying_key)
    exp_dt = _parse_or_default_expiry(expiry, db=db)

    chain_data = OptionsAnalyticsService.generate_synthetic_chain(
        underlying_key=underlying_key,
        expiry=exp_dt,
        db=db,
    )
    _update_options_module_status(db, chain_data["underlying_symbol"])

    return MaxPainResponse(
        underlying_key=underlying_key,
        underlying_symbol=chain_data["underlying_symbol"],
        underlying_price=chain_data["underlying_price"],
        expiry=exp_dt,
        max_pain_strike=chain_data["max_pain"],
        min_total_payout=chain_data["min_total_payout"],
        lot_size=chain_data["lot_size"],
        calculation_type="THEORETICAL_INTRINSIC_PAYOUT_MODEL",
        payout_table=chain_data["payout_table"],
        is_simulated=True,
    )


@router.get(
    "/oi-analysis",
    response_model=OIAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Open Interest Analytics & Buildup",
    description="Detects Call Wall (Resistance), Put Wall (Support), concentration %, and buildup classifications.",
)
def get_oi_analysis(
    underlying_key: str = Query("NSE_INDEX|Nifty 50", description="Underlying instrument key"),
    expiry: Optional[str] = Query(None, description="Expiry date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
) -> OIAnalysisResponse:
    _validate_underlying(underlying_key)
    exp_dt = _parse_or_default_expiry(expiry, db=db)

    chain_data = OptionsAnalyticsService.generate_synthetic_chain(
        underlying_key=underlying_key,
        expiry=exp_dt,
        db=db,
    )
    _update_options_module_status(db, chain_data["underlying_symbol"])

    oi_conc = OptionsAnalyticsService.calculate_oi_concentration(chain_data)

    strikes_oi = []
    buildup_counts = {"LONG_BUILDUP": 0, "SHORT_BUILDUP": 0, "SHORT_COVERING": 0, "LONG_UNWINDING": 0, "NEUTRAL": 0}

    for row in chain_data["chain"]:
        c = row["call"]
        p = row["put"]
        buildup_counts[c["buildup"]] = buildup_counts.get(c["buildup"], 0) + 1
        buildup_counts[p["buildup"]] = buildup_counts.get(p["buildup"], 0) + 1

        strikes_oi.append({
            "strike": row["strike"],
            "call_oi": c["open_interest"],
            "put_oi": p["open_interest"],
            "call_chg_oi": c["change_oi"],
            "put_chg_oi": p["change_oi"],
            "call_volume": c["volume"],
            "put_volume": p["volume"],
            "call_buildup": c["buildup"],
            "put_buildup": p["buildup"],
        })

    return OIAnalysisResponse(
        underlying_key=underlying_key,
        underlying_symbol=chain_data["underlying_symbol"],
        underlying_price=chain_data["underlying_price"],
        expiry=exp_dt,
        call_wall_strike=chain_data["call_wall_strike"],
        call_wall_oi=chain_data["call_wall_oi"],
        put_wall_strike=chain_data["put_wall_strike"],
        put_wall_oi=chain_data["put_wall_oi"],
        oi_concentration_top3_pct=oi_conc,
        strikes_oi=strikes_oi,
        buildup_summary=buildup_counts,
        is_simulated=True,
    )


@router.get(
    "/iv-analysis",
    response_model=IVAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Implied Volatility & Skew Analysis",
    description="Analyzes the IV smile curve, skew differences, ATM IV, and historical IV percentile.",
)
def get_iv_analysis(
    underlying_key: str = Query("NSE_INDEX|Nifty 50", description="Underlying instrument key"),
    expiry: Optional[str] = Query(None, description="Expiry date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
) -> IVAnalysisResponse:
    _validate_underlying(underlying_key)
    exp_dt = _parse_or_default_expiry(expiry, db=db)

    chain_data = OptionsAnalyticsService.generate_synthetic_chain(
        underlying_key=underlying_key,
        expiry=exp_dt,
        db=db,
    )
    _update_options_module_status(db, chain_data["underlying_symbol"])

    skew_curve = OptionsAnalyticsService.calculate_iv_skew(chain_data)

    # ATM IV
    atm_strike = chain_data["atm_strike"]
    atm_row = next((r for r in chain_data["chain"] if r["strike"] == atm_strike), chain_data["chain"][0])
    atm_iv = atm_row["call"]["iv"] or 15.0

    # Skew: OTM Put IV (strike ~95% spot) minus OTM Call IV (strike ~105% spot)
    otm_put = next((r for r in chain_data["chain"] if r["strike"] < atm_strike * 0.97), chain_data["chain"][0])
    otm_call = next((r for r in reversed(chain_data["chain"]) if r["strike"] > atm_strike * 1.03), chain_data["chain"][-1])
    iv_skew = round((otm_put["put"]["iv"] or atm_iv) - (otm_call["call"]["iv"] or atm_iv), 2)

    iv_percentile = OptionsAnalyticsService.get_iv_percentile(db, underlying_key, atm_iv / 100.0)

    return IVAnalysisResponse(
        underlying_key=underlying_key,
        underlying_symbol=chain_data["underlying_symbol"],
        underlying_price=chain_data["underlying_price"],
        expiry=exp_dt,
        atm_strike=atm_strike,
        atm_iv=atm_iv,
        iv_skew=iv_skew,
        iv_percentile=iv_percentile,
        skew_curve=skew_curve,
        is_simulated=True,
    )


@router.get(
    "/expiry-analysis",
    response_model=ExpiryAnalysisResponse,
    status_code=status.HTTP_200_OK,
    summary="Multi-Expiry Comparison",
    description="Compares PCR, Total OI, Max Pain, and ATM IV across upcoming expiry cycles.",
)
def get_expiry_analysis(
    underlying_key: str = Query("NSE_INDEX|Nifty 50", description="Underlying instrument key"),
    db: Session = Depends(get_db),
) -> ExpiryAnalysisResponse:
    _validate_underlying(underlying_key)

    expiries = OptionsAnalyticsService.get_upcoming_expiries(count=3, db=db)
    overview_items = []
    symbol = SUPPORTED_UNDERLYINGS[underlying_key]["symbol"]
    spot = SUPPORTED_UNDERLYINGS[underlying_key]["spot_base"]

    for exp_dt in expiries:
        c_data = OptionsAnalyticsService.generate_synthetic_chain(
            underlying_key=underlying_key,
            expiry=exp_dt,
            db=db,
        )
        atm_row = next((r for r in c_data["chain"] if r["is_atm"]), c_data["chain"][0])
        atm_iv = atm_row["call"]["iv"] or 15.0

        overview_items.append(
            ExpiryOverviewItem(
                expiry=exp_dt,
                days_to_expiry=c_data["days_to_expiry"],
                total_call_oi=c_data["total_call_oi"],
                total_put_oi=c_data["total_put_oi"],
                pcr_oi=c_data["pcr_oi"],
                max_pain=c_data["max_pain"],
                atm_iv=atm_iv,
            )
        )

    _update_options_module_status(db, symbol)

    return ExpiryAnalysisResponse(
        underlying_key=underlying_key,
        underlying_symbol=symbol,
        underlying_price=spot,
        calendar_convention="NSE_TUESDAY_EXPIRY_WITH_HOLIDAY_ADJUSTMENT",
        expiries=overview_items,
        is_simulated=True,
    )


@router.post(
    "/simulation/start",
    response_model=OptionsSimulationStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Start Synthetic Options Simulation",
    description="Activates background options chain simulation updates.",
)
def start_options_simulation(db: Session = Depends(get_db)) -> OptionsSimulationStatusResponse:
    OptionsAnalyticsService._is_simulating = True
    OptionsAnalyticsService._last_simulation_time = datetime.now(timezone.utc)
    _update_options_module_status(db, "ALL_DERIVATIVES")
    return OptionsSimulationStatusResponse(
        is_simulating=True,
        underlyings_tracked=list(SUPPORTED_UNDERLYINGS.keys()),
        last_update=OptionsAnalyticsService._last_simulation_time,
        is_simulated=True,
    )


@router.post(
    "/simulation/stop",
    response_model=OptionsSimulationStatusResponse,
    status_code=status.HTTP_200_OK,
    summary="Stop Synthetic Options Simulation",
    description="Stops background options chain simulation updates.",
)
def stop_options_simulation(db: Session = Depends(get_db)) -> OptionsSimulationStatusResponse:
    OptionsAnalyticsService._is_simulating = False
    return OptionsSimulationStatusResponse(
        is_simulating=False,
        underlyings_tracked=list(SUPPORTED_UNDERLYINGS.keys()),
        last_update=OptionsAnalyticsService._last_simulation_time,
        is_simulated=True,
    )
