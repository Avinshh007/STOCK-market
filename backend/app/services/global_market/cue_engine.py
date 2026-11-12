"""
Explainable Global Cue Analysis & Risk Environment Engine.
Synthesizes multi-asset international macro drivers (US equities, crude oil,
currency, volatility, GIFT Nifty, and institutional flows) into an explainable
external risk environment and directional bias for Indian markets.
"""

import json
from typing import Dict, Any, List, Optional, Tuple
from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.app.models.global_market import GlobalMarketSnapshot, InstitutionalFlow, GlobalCueSnapshot
from backend.app.schemas.global_market import GlobalCueResponse
from backend.app.services.global_market.flow_service import FlowService
from backend.app.core.logging import app_logger


def _normalize_dt(dt: Optional[datetime]) -> Optional[datetime]:
    """Ensures datetime object is UTC timezone-aware for safe arithmetic."""
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class GlobalCueEngine:
    """Multi-asset contextual synthesis engine evaluating international transmission to Indian equities."""

    @classmethod
    def evaluate_cues(cls, db: Session) -> GlobalCueResponse:
        """
        Synthesizes latest snapshots of US indices, crude oil, USD/INR, India VIX,
        GIFT Nifty, and FII/DII flows into an explainable risk environment assessment.
        """
        now = datetime.now(timezone.utc)
        stale_threshold = now - timedelta(hours=36)

        # 1. Fetch latest snapshot per instrument
        symbols = ["SPX", "IXIC", "DJI", "BRENT", "WTI", "GOLD", "USDINR", "INDIA_VIX", "GIFT_NIFTY"]
        latest_snaps: Dict[str, GlobalMarketSnapshot] = {}

        for sym in symbols:
            snap = (
                db.query(GlobalMarketSnapshot)
                .filter(GlobalMarketSnapshot.symbol == sym)
                .order_by(desc(GlobalMarketSnapshot.market_timestamp))
                .first()
            )
            if snap:
                latest_snaps[sym] = snap

        # 2. Fetch FII/DII flow summary
        flow_summary = FlowService.get_flow_summary(db)

        # Observations and warnings collectors
        supporting: List[str] = []
        conflicting: List[str] = []
        stale_warnings: List[str] = []
        asset_biases: Dict[str, str] = {}

        # Component bias points: +1.0 = positive for India, -1.0 = negative for India, 0.0 = neutral
        component_scores: List[float] = []

        # Check for missing critical benchmarks
        if not latest_snaps.get("SPX") and not latest_snaps.get("IXIC"):
            stale_warnings.append("US equity index quotes are missing from the snapshot database.")
        if not latest_snaps.get("BRENT"):
            stale_warnings.append("Brent crude oil quote is missing.")
        if not latest_snaps.get("USDINR"):
            stale_warnings.append("USD/INR currency benchmark is missing.")

        # --- A. US Market Momentum ---
        us_changes = []
        for us_sym in ["SPX", "IXIC", "DJI"]:
            snap = latest_snaps.get(us_sym)
            if snap:
                us_changes.append(snap.change_pct)
                snap_ts = _normalize_dt(snap.market_timestamp)
                if snap_ts and snap_ts < stale_threshold:
                    stale_warnings.append(f"{snap.symbol} quote is older than 36h ({snap.market_timestamp.date()}).")

        if us_changes:
            avg_us_chg = sum(us_changes) / len(us_changes)
            if avg_us_chg >= 0.40:
                asset_biases["US_EQUITIES"] = "POSITIVE"
                component_scores.append(1.0)
                supporting.append(f"US markets closed higher with average gain of {avg_us_chg:+.2f}%, supporting global risk sentiment.")
            elif avg_us_chg <= -0.40:
                asset_biases["US_EQUITIES"] = "NEGATIVE"
                component_scores.append(-1.0)
                conflicting.append(f"US markets experienced selling pressure ({avg_us_chg:+.2f}% avg), creating negative overnight handover.")
            else:
                asset_biases["US_EQUITIES"] = "NEUTRAL"
                component_scores.append(0.0)
                supporting.append(f"US indices remained relatively flat ({avg_us_chg:+.2f}% avg), offering stable external cues.")
        else:
            asset_biases["US_EQUITIES"] = "INSUFFICIENT_DATA"

        # --- B. Crude Oil Impact (Inverse for India as net importer) ---
        brent = latest_snaps.get("BRENT")
        if brent:
            if brent.change_pct <= -1.20:
                asset_biases["CRUDE_OIL"] = "POSITIVE"
                component_scores.append(1.0)
                supporting.append(f"Brent crude dropped {brent.change_pct:+.2f}% to ${brent.price:.2f}/bbl, reducing Indian import inflation pressure.")
            elif brent.change_pct >= 1.20:
                asset_biases["CRUDE_OIL"] = "NEGATIVE"
                component_scores.append(-1.0)
                conflicting.append(f"Brent crude advanced {brent.change_pct:+.2f}% to ${brent.price:.2f}/bbl, exerting fiscal and rupee headwinds.")
            else:
                asset_biases["CRUDE_OIL"] = "NEUTRAL"
                component_scores.append(0.0)
                supporting.append(f"Brent crude prices held rangebound at ${brent.price:.2f}/bbl ({brent.change_pct:+.2f}%).")
        else:
            asset_biases["CRUDE_OIL"] = "INSUFFICIENT_DATA"

        # --- C. Currency Dynamics (USD/INR) ---
        usdinr = latest_snaps.get("USDINR")
        if usdinr:
            if usdinr.price >= 84.50 or usdinr.change_pct >= 0.20:
                asset_biases["USD_INR"] = "NEGATIVE"
                component_scores.append(-1.0)
                conflicting.append(f"USD/INR depreciated to ₹{usdinr.price:.2f} ({usdinr.change_pct:+.2f}%), raising foreign capital outflow risks.")
            elif usdinr.change_pct <= -0.15:
                asset_biases["USD_INR"] = "POSITIVE"
                component_scores.append(1.0)
                supporting.append(f"Indian Rupee firmed against USD to ₹{usdinr.price:.2f} ({usdinr.change_pct:+.2f}%), signaling currency stability.")
            else:
                asset_biases["USD_INR"] = "NEUTRAL"
                component_scores.append(0.0)
                supporting.append(f"USD/INR traded steady at ₹{usdinr.price:.2f} ({usdinr.change_pct:+.2f}%).")
        else:
            asset_biases["USD_INR"] = "INSUFFICIENT_DATA"

        # --- D. Volatility Climate (India VIX) ---
        vix = latest_snaps.get("INDIA_VIX")
        if vix:
            if vix.price >= 18.0 or vix.change_pct >= 5.0:
                asset_biases["VOLATILITY"] = "NEGATIVE"
                component_scores.append(-1.0)
                conflicting.append(f"India VIX elevated at {vix.price:.2f} ({vix.change_pct:+.2f}%), reflecting heightened hedging and option premiums.")
            elif vix.price <= 13.5 or vix.change_pct <= -3.0:
                asset_biases["VOLATILITY"] = "POSITIVE"
                component_scores.append(1.0)
                supporting.append(f"India VIX subdued at {vix.price:.2f} ({vix.change_pct:+.2f}%), indicating constructive risk appetite.")
            else:
                asset_biases["VOLATILITY"] = "NEUTRAL"
                component_scores.append(0.0)
                supporting.append(f"India VIX stable at {vix.price:.2f} ({vix.change_pct:+.2f}%).")
        else:
            asset_biases["VOLATILITY"] = "INSUFFICIENT_DATA"

        # --- E. Institutional Flow Cues (FII/DII) ---
        if flow_summary.latest_trading_date:
            if "BUYING" in flow_summary.fii_trend:
                asset_biases["INSTITUTIONAL_FLOWS"] = "POSITIVE"
                component_scores.append(1.0)
                supporting.append(f"FII 5-day flow is net positive (₹{flow_summary.cum_5d_fii_net:+,.0f} Cr) with domestic DII absorption.")
            elif "SELLING" in flow_summary.fii_trend:
                asset_biases["INSTITUTIONAL_FLOWS"] = "NEGATIVE"
                component_scores.append(-0.8)
                conflicting.append(f"FIIs remain net sellers (₹{flow_summary.cum_5d_fii_net:+,.0f} Cr over 5 days); domestic DII buying provides support.")
            else:
                asset_biases["INSTITUTIONAL_FLOWS"] = "NEUTRAL"
                component_scores.append(0.0)
                supporting.append("Institutional flows balanced across foreign and domestic participants.")
        else:
            asset_biases["INSTITUTIONAL_FLOWS"] = "INSUFFICIENT_DATA"

        # --- F. GIFT Nifty Early Indicator ---
        gift = latest_snaps.get("GIFT_NIFTY")
        if gift:
            if gift.is_simulated:
                stale_warnings.append("GIFT Nifty feed operates in simulated/test stub mode; real access requires authorized exchange license.")
            if gift.change_pct >= 0.35:
                asset_biases["GIFT_NIFTY"] = "POSITIVE"
                component_scores.append(0.7)
                supporting.append(f"GIFT Nifty indicative futures trading positive ({gift.change_pct:+.2f}% at {gift.price:,.1f}).")
            elif gift.change_pct <= -0.35:
                asset_biases["GIFT_NIFTY"] = "NEGATIVE"
                component_scores.append(-0.7)
                conflicting.append(f"GIFT Nifty indicative futures trading lower ({gift.change_pct:+.2f}% at {gift.price:,.1f}).")
            else:
                asset_biases["GIFT_NIFTY"] = "NEUTRAL"
                component_scores.append(0.0)
        else:
            asset_biases["GIFT_NIFTY"] = "LICENSE_REQUIRED"
            stale_warnings.append("GIFT Nifty data requires authorized NSE IX distributor contract.")

        # --- Multi-factor Synthesis ---
        if len(component_scores) < 3:
            risk_env = "MIXED"
            ext_bias = "INSUFFICIENT_DATA"
            confidence = 0.30
        else:
            net_score = sum(component_scores)
            pos_cnt = sum(1 for s in component_scores if s > 0)
            neg_cnt = sum(1 for s in component_scores if s < 0)

            # Risk environment classification
            if pos_cnt >= 3 and neg_cnt <= 1:
                risk_env = "RISK_ON"
            elif neg_cnt >= 3 and pos_cnt <= 1:
                risk_env = "RISK_OFF"
            else:
                risk_env = "MIXED"

            # Indian market external directional bias
            if net_score >= 1.5:
                ext_bias = "POSITIVE"
            elif net_score <= -1.5:
                ext_bias = "NEGATIVE"
            else:
                ext_bias = "MIXED"

            # Heuristic conviction score (0.40 to 0.90)
            agreement_ratio = max(pos_cnt, neg_cnt) / len(component_scores)
            confidence = round(min(0.92, max(0.40, 0.45 + (0.45 * agreement_ratio))), 2)

        has_simulated = any(s.is_simulated for s in latest_snaps.values()) or flow_summary.is_simulated

        # Persist snapshot to database
        try:
            cue_snap = GlobalCueSnapshot(
                snapshot_timestamp=now,
                risk_environment=risk_env,
                external_bias=ext_bias,
                confidence_score=confidence,
                supporting_observations=json.dumps(supporting),
                conflicting_observations=json.dumps(conflicting),
                stale_warnings=json.dumps(stale_warnings),
                us_market_bias=asset_biases.get("US_EQUITIES", "NEUTRAL"),
                crude_oil_bias=asset_biases.get("CRUDE_OIL", "NEUTRAL"),
                currency_bias=asset_biases.get("USD_INR", "NEUTRAL"),
                vix_bias=asset_biases.get("VOLATILITY", "NEUTRAL"),
                fii_dii_bias=asset_biases.get("INSTITUTIONAL_FLOWS", "NEUTRAL"),
                gift_nifty_bias=asset_biases.get("GIFT_NIFTY", "NEUTRAL"),
                is_simulated=has_simulated,
            )
            db.add(cue_snap)
            db.commit()
        except Exception as exc:
            app_logger.warning("Could not persist GlobalCueSnapshot: {}", exc)
            db.rollback()

        return GlobalCueResponse(
            risk_environment=risk_env,
            external_bias=ext_bias,
            confidence_score=confidence,
            supporting_observations=supporting,
            conflicting_observations=conflicting,
            stale_warnings=stale_warnings,
            asset_biases=asset_biases,
            is_simulated=has_simulated,
            disclaimer="Explainable multi-factor heuristic synthesis; not an empirical probability or directional trading signal.",
            timestamp=now,
        )
