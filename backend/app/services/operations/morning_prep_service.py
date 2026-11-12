"""
Morning Market Preparation Workflow & Intelligence Service (Module 17).
Automatically aggregates overnight cues, previous session technical structure,
options positioning, institutional flows, and multi-factor bias into a
structured Morning Market Brief with explicit data disclosures.
"""

import json
import uuid
from datetime import datetime, timezone, date
from zoneinfo import ZoneInfo
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.app.core.logging import app_logger
from backend.app.models.operations import DailyMarketReport
from backend.app.models.market_data import MarketCandle
from backend.app.services.historical_data_service import HistoricalDataService
from backend.app.services.market_structure_service import MarketStructureEngine
from backend.app.services.indicators_service import TechnicalIndicatorEngine
from backend.app.services.options_service import OptionsAnalyticsService
from backend.app.services.global_market.global_market_service import GlobalMarketService
from backend.app.services.global_market.cue_engine import GlobalCueEngine
from backend.app.services.news.news_service import NewsService
from backend.app.services.market_bias.bias_service import MarketBiasService
from backend.app.services.data_freshness_service import DataFreshnessService
from backend.app.services.simulated_feed_service import simulated_feed

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")


class MorningPrepService:
    """Prepares and compiles daily morning market briefs."""

    @classmethod
    def generate_morning_brief(
        cls,
        db: Session,
        symbols: Optional[List[str]] = None,
        operator: str = "SYSTEM_SCHEDULER",
        force_refresh: bool = False,
    ) -> DailyMarketReport:
        """Generates, persists, and returns the structured Morning Market Brief."""
        symbols = symbols or ["NIFTY 50", "BANK NIFTY"]
        now_kol = datetime.now(KOLKATA_TZ)
        session_date = now_kol.strftime("%Y-%m-%d")

        # 1. Check if a brief already exists for today unless force_refresh is requested
        if not force_refresh:
            existing = (
                db.query(DailyMarketReport)
                .filter(
                    DailyMarketReport.session_date == session_date,
                    DailyMarketReport.report_type == "MORNING_BRIEF",
                )
                .order_by(desc(DailyMarketReport.generated_at))
                .first()
            )
            if existing:
                app_logger.info("Returning existing Morning Brief for session {}.", session_date)
                return existing

        app_logger.info("Compiling Morning Market Brief for session {} across {}...", session_date, symbols)

        warnings: List[str] = []
        provenance_sources: List[str] = []

        # 2. Global Cues & GIFT Nifty
        global_cues_data: Dict[str, Any] = {}
        try:
            from backend.app.models.global_market import GlobalMarketSnapshot
            from backend.app.services.global_market.cue_engine import GlobalCueEngine
            from backend.app.services.global_market.flow_service import FlowService

            cue_res = GlobalCueEngine.evaluate_cues(db)
            gift_snap = (
                db.query(GlobalMarketSnapshot)
                .filter(GlobalMarketSnapshot.symbol == "GIFT_NIFTY")
                .order_by(GlobalMarketSnapshot.market_timestamp.desc())
                .first()
            )
            flow_summary = FlowService.get_flow_summary(db)

            gift_px = float(gift_snap.price) if gift_snap else 24500.0
            gift_chg = float(gift_snap.change_pct) if gift_snap else 0.0
            gap_pts = round(gift_px * (gift_chg / 100.0), 1)
            gap_type = "GAP_UP" if gift_chg >= 0.25 else ("GAP_DOWN" if gift_chg <= -0.25 else "FLAT")

            global_cues_data = {
                "overall_sentiment": cue_res.external_bias,
                "composite_score": cue_res.confidence_score,
                "risk_environment": cue_res.risk_environment,
                "gift_nifty": {
                    "price": gift_px,
                    "change_pct": gift_chg,
                    "implied_gap_points": gap_pts,
                    "implied_gap_type": gap_type,
                    "provenance": "SIMULATED" if (gift_snap and gift_snap.is_simulated) else "REAL",
                    "is_simulated": gift_snap.is_simulated if gift_snap else True,
                },
                "asset_biases": cue_res.asset_biases,
                "institutional_flows": flow_summary.model_dump() if flow_summary else None,
                "supporting": cue_res.supporting_observations,
                "conflicting": cue_res.conflicting_observations,
            }
            if not gift_snap or gift_snap.is_simulated:
                warnings.append("GIFT Nifty data is simulated / indicative (No commercial SGX/NSE IX license configured).")
                provenance_sources.append("SIMULATED")
            else:
                provenance_sources.append("REAL")
        except Exception as e:
            app_logger.warning("Error fetching global cues for morning brief: {}", e)
            warnings.append(f"Global cues unavailable or degraded: {e}")
            provenance_sources.append("UNKNOWN")

        # 3. Overnight News & Events
        news_summary: Dict[str, Any] = {"articles": [], "events": [], "sentiment": "NEUTRAL"}
        try:
            digest = NewsService.get_news_digest(db, time_window_hours=24)
            news_summary = {
                "top_articles": [a.model_dump() for a in digest.breaking_top_stories[:5]],
                "upcoming_events": [e.model_dump() for e in digest.high_impact_events[:5]],
                "market_sentiment": digest.sentiment_verdict,
                "sentiment_score": digest.market_sentiment_index,
            }
            provenance_sources.append("REAL")
        except Exception as e:
            app_logger.warning("Error fetching news for morning brief: {}", e)
            warnings.append(f"News intelligence unavailable: {e}")

        # 4. Instrument-specific analysis (Technicals, Options, Structure, Bias)
        instrument_analysis: Dict[str, Any] = {}
        for sym in symbols:
            inst_key = "NSE_INDEX|Nifty Bank" if "BANK" in sym.upper() else "NSE_INDEX|Nifty 50"
            try:
                # 4a. Technical structure from candles
                candles_query = HistoricalDataService.get_candles(db, instrument_key=inst_key, timeframe="15m", page_size=100)
                candles = candles_query.candles if hasattr(candles_query, "candles") else candles_query
                if not candles:
                    candles = db.query(MarketCandle).filter(MarketCandle.instrument_key == inst_key).order_by(MarketCandle.timestamp.asc()).all()
                tech_data: Dict[str, Any] = {}
                if candles:
                    df = MarketStructureEngine._prepare_df(candles)
                    prev_levels = MarketStructureEngine.calculate_previous_session_levels(df)
                    pivots = {}
                    if prev_levels.get("pdh") and prev_levels.get("pdl") and prev_levels.get("pdc"):
                        pivots = MarketStructureEngine.calculate_pivots(
                            prev_levels["pdh"], prev_levels["pdl"], prev_levels["pdc"]
                        )
                    trend = MarketStructureEngine.classify_trend(df)
                    ind_df = TechnicalIndicatorEngine.calculate_all_indicators(df)
                    last_c = candles[-1]
                    rsi_val = float(ind_df["rsi_14"].dropna().iloc[-1]) if "rsi_14" in ind_df and len(ind_df["rsi_14"].dropna()) > 0 else 50.0
                    macd_val = float(ind_df["macd"].dropna().iloc[-1]) if "macd" in ind_df and len(ind_df["macd"].dropna()) > 0 else 0.0
                    tech_data = {
                        "last_close": last_c.close,
                        "pdh": prev_levels.get("pdh"),
                        "pdl": prev_levels.get("pdl"),
                        "pdc": prev_levels.get("pdc"),
                        "cpr": prev_levels.get("cpr"),
                        "pivots": pivots.get("standard", {}),
                        "fib_pivots": pivots.get("fibonacci", {}),
                        "trend": trend.get("trend", "NEUTRAL"),
                        "rsi": round(rsi_val, 1),
                        "macd": round(macd_val, 2),
                    }
                    provenance_sources.append("SIMULATED" if (last_c and last_c.is_simulated) else "REAL")

                # 4b. Options Analytics (PCR, Max Pain, Walls)
                opt_data: Dict[str, Any] = {}
                try:
                    spot = tech_data.get("last_close", 24500.0)
                    chain_res = OptionsAnalyticsService.generate_synthetic_chain(db, underlying_key=inst_key, spot_override=spot)
                    opt_data = {
                        "pcr_volume": chain_res.get("pcr_volume"),
                        "pcr_oi": chain_res.get("pcr_oi"),
                        "pcr_interpretation": chain_res.get("pcr_interpretation", "NEUTRAL"),
                        "max_pain_strike": chain_res.get("max_pain_strike"),
                        "call_wall_strike": chain_res.get("call_wall_strike"),
                        "put_wall_strike": chain_res.get("put_wall_strike"),
                        "atm_strike": chain_res.get("atm_strike"),
                    }
                except Exception as opt_err:
                    app_logger.warning("Error fetching options data for {}: {}", sym, opt_err)
                    opt_data = {"error": str(opt_err)}

                # 4c. Multi-Factor Market Bias
                bias_data: Dict[str, Any] = {}
                try:
                    bias_res = MarketBiasService.get_latest_bias(db, symbol=sym, force_refresh=False)
                    bias_data = {
                        "combined_score": bias_res.combined_score,
                        "bias_classification": bias_res.bias_classification,
                        "conviction": bias_res.heuristic_conviction,
                        "reference_price": bias_res.reference_price,
                        "primary_timeframe": bias_res.primary_timeframe,
                        "alignment": bias_res.multi_timeframe_alignment,
                        "bullish_evidence": bias_res.bullish_evidence,
                        "bearish_evidence": bias_res.bearish_evidence,
                        "scenarios": [s.model_dump() for s in bias_res.scenarios] if hasattr(bias_res, "scenarios") and bias_res.scenarios else [],
                    }
                except Exception as bias_err:
                    app_logger.warning("Error fetching market bias for {}: {}", sym, bias_err)
                    bias_data = {"combined_score": 0.0, "bias_classification": "NEUTRAL", "conviction": 0.5}

                instrument_analysis[sym] = {
                    "technicals": tech_data,
                    "options": opt_data,
                    "market_bias": bias_data,
                }
            except Exception as inst_err:
                app_logger.error("Error analyzing instrument {} for morning brief: {}", sym, inst_err)
                instrument_analysis[sym] = {"error": str(inst_err)}

        # 5. Check feed and data freshness health
        feed_connected = getattr(simulated_feed, "is_running", True)
        if not feed_connected:
            warnings.append("Market data feed is currently DISCONNECTED or IDLE.")

        # Determine overall provenance
        if all(p == "REAL" for p in provenance_sources if p != "UNKNOWN"):
            provenance = "REAL"
        elif any(p == "REAL" for p in provenance_sources) and any(p == "SIMULATED" for p in provenance_sources):
            provenance = "MIXED"
        elif any(p == "UNKNOWN" for p in provenance_sources) and not any(p in ("REAL", "SIMULATED") for p in provenance_sources):
            provenance = "UNKNOWN"
        else:
            provenance = "SIMULATED"

        # 6. Headline & Markdown Composition
        nifty_bias = instrument_analysis.get("NIFTY 50", {}).get("market_bias", {}).get("bias_classification", "NEUTRAL")
        nifty_score = instrument_analysis.get("NIFTY 50", {}).get("market_bias", {}).get("combined_score", 0.0)
        gap_type = global_cues_data.get("gift_nifty", {}).get("implied_gap_type", "FLAT")
        gap_pts = global_cues_data.get("gift_nifty", {}).get("implied_gap_points", 0.0)

        headline = f"Morning Brief ({session_date}): NIFTY Bias {nifty_bias} ({nifty_score:+.1f}) | GIFT Nifty {gap_type} ({gap_pts:+.0f} pts)"

        markdown_content = cls._render_markdown_brief(
            session_date=session_date,
            headline=headline,
            global_cues=global_cues_data,
            news=news_summary,
            instrument_analysis=instrument_analysis,
            warnings=warnings,
            provenance=provenance,
        )

        structured_payload = {
            "session_date": session_date,
            "headline": headline,
            "global_cues": global_cues_data,
            "news_summary": news_summary,
            "instrument_analysis": instrument_analysis,
            "warnings": warnings,
            "provenance": provenance,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

        # 7. Persist Report
        report_uid = f"rep_mb_{uuid.uuid4().hex[:12]}"
        report = DailyMarketReport(
            report_id=report_uid,
            session_date=session_date,
            report_type="MORNING_BRIEF",
            headline=headline,
            content_markdown=markdown_content,
            structured_payload_json=json.dumps(structured_payload, default=str),
            provenance=provenance,
            symbols=", ".join(symbols),
            generated_at=datetime.now(timezone.utc),
            operator=operator,
        )
        db.add(report)
        db.commit()
        db.refresh(report)

        app_logger.info("Morning Market Brief {} successfully created and persisted.", report.report_id)
        return report

    @classmethod
    def _render_markdown_brief(
        cls,
        session_date: str,
        headline: str,
        global_cues: Dict[str, Any],
        news: Dict[str, Any],
        instrument_analysis: Dict[str, Any],
        warnings: List[str],
        provenance: str,
    ) -> str:
        """Renders GitHub-flavored Markdown for the Morning Market Brief."""
        md = []
        md.append(f"# 🌅 Morning Market Brief — {session_date}")
        md.append(f"**Headline:** {headline}\n")
        md.append(f"**Data Provenance:** `{provenance}` | **Generated At:** `{datetime.now(KOLKATA_TZ).strftime('%H:%M:%S IST')}`\n")

        # Disclosures and Warnings
        if warnings:
            md.append("> [!WARNING]")
            md.append("> **Data Disclosures & Health Warnings:**")
            for w in warnings:
                md.append(f"> - {w}")
            md.append("")

        # 1. Global & Macro Cues
        md.append("## 1. Global Market Cues & Pre-Market Setup")
        gn = global_cues.get("gift_nifty", {})
        md.append(f"- **GIFT Nifty Implied Gap:** `{gn.get('implied_gap_type', 'FLAT')}` ({gn.get('implied_gap_points', 0.0):+.1f} pts) | Implied Price: `{gn.get('price')}`")
        md.append(f"- **Global Cues Composite Sentiment:** `{global_cues.get('overall_sentiment', 'NEUTRAL')}` (Score: {global_cues.get('composite_score', 0.0):+.2f})")

        flows = global_cues.get("institutional_flows")
        if flows:
            md.append(f"- **Institutional Flows (Prev Session):** FII Cash: `₹{flows.get('fii_net_crores', 0.0):+,.2f} Cr` | DII Cash: `₹{flows.get('dii_net_crores', 0.0):+,.2f} Cr`")
        md.append("")

        # 2. Key Instruments Technical & Options Structure
        md.append("## 2. Key Benchmark Structure & Reference Levels")
        for sym, data in instrument_analysis.items():
            tech = data.get("technicals", {})
            opt = data.get("options", {})
            bias = data.get("market_bias", {})

            md.append(f"### {sym}")
            md.append(f"- **Bias:** `{bias.get('bias_classification', 'NEUTRAL')}` (Score: `{bias.get('combined_score', 0.0):+.1f}`, Conviction: `{bias.get('conviction', 0.5):.0%}`)")
            md.append(f"- **Previous Session:** PDH: `{tech.get('pdh')}`, PDL: `{tech.get('pdl')}`, PDC: `{tech.get('pdc')}`")

            pivots = tech.get("pivots", {})
            cpr = tech.get("cpr", {})
            md.append(f"- **Pivot Levels:** Pivot: `{pivots.get('pivot')}`, R1: `{pivots.get('r1')}`, S1: `{pivots.get('s1')}` | CPR: `{cpr.get('range_type', 'NORMAL')}`")
            md.append(f"- **Options Positioning:** PCR (OI): `{opt.get('pcr_oi', 'N/A')}` ({opt.get('pcr_interpretation', 'NEUTRAL')}) | Max Pain: `{opt.get('max_pain_strike', 'N/A')}` | Call Wall: `{opt.get('call_wall_strike', 'N/A')}` | Put Wall: `{opt.get('put_wall_strike', 'N/A')}`")

            # Evidence
            bull_ev = bias.get("bullish_evidence", [])
            bear_ev = bias.get("bearish_evidence", [])
            if bull_ev:
                md.append(f"  - **Bullish Drivers:** {', '.join(bull_ev[:3])}")
            if bear_ev:
                md.append(f"  - **Bearish Drivers:** {', '.join(bear_ev[:3])}")
            md.append("")

        # 3. Overnight News & Events
        md.append("## 3. Overnight News & Scheduled Macro Events")
        top_arts = news.get("top_articles", [])
        if top_arts:
            for art in top_arts:
                md.append(f"- **{art.get('title')}** ({art.get('source', 'News')}) — Sentiment: `{art.get('sentiment_label', 'NEUTRAL')}`")
        else:
            md.append("- No critical overnight headlines detected.")

        up_evs = news.get("upcoming_events", [])
        if up_evs:
            md.append("\n**Scheduled Events Today:**")
            for ev in up_evs:
                md.append(f"- `{ev.get('event_type')}`: {ev.get('title')} (Impact: {ev.get('importance', 'MEDIUM')})")
        md.append("")

        # 4. Actionable Scenarios & Opening Reference Range
        md.append("## 4. Potential Scenarios & Risk Guardrails")
        md.append("- **Scenario A (Bullish Continuation):** Sustained trade above Pivot / PDH targets R1 resistance with Put Wall support.")
        md.append("- **Scenario B (Mean Reversion / Breakdown):** Rejection at Call Wall or break below Pivot / PDL tests S1 support.")
        md.append("- **Risk Guardrail:** Observe opening 15-minute range (09:15-09:30 IST) before evaluating hypothetical trade proposals. Strictly simulated risk assess mode.")

        return "\n".join(md)
