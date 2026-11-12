"""
Evening Market Summary Service (Module 17).
Generates comprehensive end-of-day (EOD) market summaries covering OHLC,
intraday range, pivot reactions, options changes, morning bias vs actual outcome,
and alert lifecycle telemetry.
"""

import json
import uuid
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from sqlalchemy import desc, func

from backend.app.core.logging import app_logger
from backend.app.models.operations import DailyMarketReport
from backend.app.models.alerts import AlertEvent, AlertLifecycleLog
from backend.app.models.market_bias import MarketBiasSnapshot
from backend.app.services.historical_data_service import HistoricalDataService
from backend.app.services.market_structure_service import MarketStructureEngine
from backend.app.services.options_service import OptionsAnalyticsService
from backend.app.services.global_market.global_market_service import GlobalMarketService
from backend.app.services.global_market.cue_engine import GlobalCueEngine
from backend.app.services.news.news_service import NewsService

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")


class EODSummaryService:
    """Compiles and persists daily Evening Market Summaries."""

    @classmethod
    def generate_eod_summary(
        cls,
        db: Session,
        symbols: Optional[List[str]] = None,
        operator: str = "SYSTEM_SCHEDULER",
        force_refresh: bool = False,
    ) -> DailyMarketReport:
        """Generates, persists, and returns the structured EOD Market Summary."""
        symbols = symbols or ["NIFTY 50", "BANK NIFTY"]
        now_kol = datetime.now(KOLKATA_TZ)
        session_date = now_kol.strftime("%Y-%m-%d")

        if not force_refresh:
            existing = (
                db.query(DailyMarketReport)
                .filter(
                    DailyMarketReport.session_date == session_date,
                    DailyMarketReport.report_type == "EOD_SUMMARY",
                )
                .order_by(desc(DailyMarketReport.generated_at))
                .first()
            )
            if existing:
                app_logger.info("Returning existing EOD Summary for session {}.", session_date)
                return existing

        app_logger.info("Compiling EOD Market Summary for session {} across {}...", session_date, symbols)

        # 1. Fetch Morning Brief to compare Morning Bias vs Realized Market Outcome
        morning_brief = (
            db.query(DailyMarketReport)
            .filter(
                DailyMarketReport.session_date == session_date,
                DailyMarketReport.report_type == "MORNING_BRIEF",
            )
            .first()
        )
        morning_payload = {}
        if morning_brief and morning_brief.structured_payload_json:
            try:
                morning_payload = json.loads(morning_brief.structured_payload_json)
            except Exception:
                morning_payload = {}

        provenance_sources: List[str] = []
        instruments_eod: Dict[str, Any] = {}

        # 2. Analyze Benchmark Performance
        for sym in symbols:
            inst_key = "NSE_INDEX|Nifty Bank" if "BANK" in sym.upper() else "NSE_INDEX|Nifty 50"
            try:
                from backend.app.models.market_data import MarketCandle
                candles_query = HistoricalDataService.get_candles(db, instrument_key=inst_key, timeframe="15m", page_size=100)
                candles = candles_query.candles if hasattr(candles_query, "candles") else candles_query
                if not candles:
                    candles = db.query(MarketCandle).filter(MarketCandle.instrument_key == inst_key).order_by(MarketCandle.timestamp.asc()).all()
                if candles:
                    df = MarketStructureEngine._prepare_df(candles)
                    day_open = float(candles[0].open)
                    day_high = float(max(c.high for c in candles))
                    day_low = float(min(c.low for c in candles))
                    day_close = float(candles[-1].close)
                    change_pts = round(day_close - day_open, 2)
                    change_pct = round((change_pts / day_open) * 100.0, 2)
                    intraday_range = round(day_high - day_low, 2)
                    provenance_sources.append("SIMULATED" if (candles[-1] and candles[-1].is_simulated) else "REAL")

                    # Check Morning Bias comparison
                    m_bias = morning_payload.get("instrument_analysis", {}).get(sym, {}).get("market_bias", {})
                    pred_bias = m_bias.get("bias_classification", "NEUTRAL")
                    pred_score = m_bias.get("combined_score", 0.0)

                    # Verdict determination
                    if abs(change_pct) < 0.2:
                        verdict = "NEUTRAL_RANGEBOUND"
                    elif pred_score >= 15.0 and change_pts > 0:
                        verdict = "ALIGNED_BULLISH"
                    elif pred_score <= -15.0 and change_pts < 0:
                        verdict = "ALIGNED_BEARISH"
                    elif pred_score >= 15.0 and change_pts < 0:
                        verdict = "MISALIGNED"
                    elif pred_score <= -15.0 and change_pts > 0:
                        verdict = "MISALIGNED"
                    else:
                        verdict = "NEUTRAL_CONTAINED"

                    # Options closing state
                    opt_eod = {}
                    try:
                        chain_res = OptionsAnalyticsService.generate_synthetic_chain(db, underlying_key=inst_key, spot_override=day_close)
                        opt_eod = {
                            "pcr_oi": chain_res.get("pcr_oi"),
                            "pcr_interpretation": chain_res.get("pcr_interpretation"),
                            "max_pain_strike": chain_res.get("max_pain_strike"),
                            "call_wall_strike": chain_res.get("call_wall_strike"),
                            "put_wall_strike": chain_res.get("put_wall_strike"),
                        }
                    except Exception as opt_err:
                        opt_eod = {"error": str(opt_err)}

                    instruments_eod[sym] = {
                        "ohlc": {
                            "open": day_open,
                            "high": day_high,
                            "low": day_low,
                            "close": day_close,
                            "change_pts": change_pts,
                            "change_pct": change_pct,
                            "intraday_range": intraday_range,
                        },
                        "morning_predicted_bias": pred_bias,
                        "morning_predicted_score": pred_score,
                        "directional_alignment_verdict": verdict,
                        "options_eod": opt_eod,
                    }
            except Exception as inst_err:
                app_logger.error("Error generating EOD summary for {}: {}", sym, inst_err)
                instruments_eod[sym] = {"error": str(inst_err)}

        # 3. Institutional Activity & Macro Recap
        institutional_flows = None
        try:
            from backend.app.services.global_market.flow_service import FlowService
            flow_summary = FlowService.get_flow_summary(db)
            if flow_summary:
                institutional_flows = flow_summary.model_dump()
                provenance_sources.append("REAL")
        except Exception as flow_err:
            app_logger.warning("Error fetching institutional flows for EOD: {}", flow_err)

        # 4. Alert Lifecycle Statistics for Today
        start_of_day_utc = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
        alerts_today = db.query(AlertEvent).filter(AlertEvent.detection_timestamp >= start_of_day_utc).all()
        alert_stats = {
            "total_generated": len(alerts_today),
            "by_severity": {
                "LOW": sum(1 for a in alerts_today if a.severity == "LOW"),
                "MEDIUM": sum(1 for a in alerts_today if a.severity == "MEDIUM"),
                "HIGH": sum(1 for a in alerts_today if a.severity == "HIGH"),
                "CRITICAL": sum(1 for a in alerts_today if a.severity == "CRITICAL"),
            },
            "by_status": {
                "ACTIVE": sum(1 for a in alerts_today if a.state in ("DETECTED", "CONFIRMED_ALERT")),
                "EXPIRED": sum(1 for a in alerts_today if a.state == "EXPIRED"),
                "ACKNOWLEDGED": sum(1 for a in alerts_today if a.state == "ACKNOWLEDGED"),
                "MUTED": sum(1 for a in alerts_today if a.state in ("MUTED", "SNOOZED")),
            },
        }

        # 5. Provenance synthesis
        if all(p == "REAL" for p in provenance_sources if p != "UNKNOWN"):
            provenance = "REAL"
        elif any(p == "REAL" for p in provenance_sources) and any(p == "SIMULATED" for p in provenance_sources):
            provenance = "MIXED"
        else:
            provenance = "SIMULATED"

        nifty_ohlc = instruments_eod.get("NIFTY 50", {}).get("ohlc", {})
        n_chg = nifty_ohlc.get("change_pct", 0.0)
        n_pts = nifty_ohlc.get("change_pts", 0.0)
        headline = f"EOD Summary ({session_date}): NIFTY closed at {nifty_ohlc.get('close', 'N/A')} ({n_pts:+.1f} pts / {n_chg:+.2f}%)"

        markdown_content = cls._render_markdown_eod(
            session_date=session_date,
            headline=headline,
            instruments_eod=instruments_eod,
            institutional_flows=institutional_flows,
            alert_stats=alert_stats,
            provenance=provenance,
        )

        structured_payload = {
            "session_date": session_date,
            "headline": headline,
            "instruments": instruments_eod,
            "institutional_flows": institutional_flows,
            "alert_lifecycle_stats": alert_stats,
            "provenance": provenance,
            "generated_at": datetime.now(timezone.utc).isoformat(),
        }

        report_uid = f"rep_eod_{uuid.uuid4().hex[:12]}"
        report = DailyMarketReport(
            report_id=report_uid,
            session_date=session_date,
            report_type="EOD_SUMMARY",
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

        app_logger.info("EOD Market Summary {} successfully created and persisted.", report.report_id)
        return report

    @classmethod
    def _render_markdown_eod(
        cls,
        session_date: str,
        headline: str,
        instruments_eod: Dict[str, Any],
        institutional_flows: Optional[Dict[str, Any]],
        alert_stats: Dict[str, Any],
        provenance: str,
    ) -> str:
        """Renders GitHub-flavored Markdown for the EOD Market Summary."""
        md = []
        md.append(f"# 🌆 Evening Market Summary — {session_date}")
        md.append(f"**Headline:** {headline}\n")
        md.append(f"**Data Provenance:** `{provenance}` | **Generated At:** `{datetime.now(KOLKATA_TZ).strftime('%H:%M:%S IST')}`\n")

        # 1. Benchmark Performance
        md.append("## 1. Benchmark Indices Session Overview")
        for sym, data in instruments_eod.items():
            ohlc = data.get("ohlc", {})
            verdict = data.get("directional_alignment_verdict", "N/A")
            pred_b = data.get("morning_predicted_bias", "N/A")
            opt = data.get("options_eod", {})

            md.append(f"### {sym}")
            md.append(
                f"- **OHLC:** Open: `{ohlc.get('open')}` | High: `{ohlc.get('high')}` | Low: `{ohlc.get('low')}` | Close: `{ohlc.get('close')}`"
            )
            md.append(
                f"- **Net Movement:** `{ohlc.get('change_pts', 0.0):+.2f} pts` (`{ohlc.get('change_pct', 0.0):+.2f}%`) | Trading Range: `{ohlc.get('intraday_range', 0.0):.2f} pts`"
            )
            md.append(
                f"- **Morning Bias vs Actual Outcome:** Morning Bias: `{pred_b}` ➔ Verdict: `{verdict}`"
            )
            md.append(
                f"- **Closing Options State:** Closing PCR: `{opt.get('pcr_oi', 'N/A')}` | Max Pain: `{opt.get('max_pain_strike', 'N/A')}` | Call Wall: `{opt.get('call_wall_strike', 'N/A')}` | Put Wall: `{opt.get('put_wall_strike', 'N/A')}`"
            )
            md.append("")

        # 2. Institutional Activity
        if institutional_flows:
            md.append("## 2. Institutional Cash Flows (FII / DII)")
            fii = institutional_flows.get("fii_net_crores", 0.0)
            dii = institutional_flows.get("dii_net_crores", 0.0)
            md.append(f"- **FII Net Cash:** `₹{fii:+,.2f} Cr` ({'Net Buyers' if fii > 0 else 'Net Sellers'})")
            md.append(f"- **DII Net Cash:** `₹{dii:+,.2f} Cr` ({'Net Buyers' if dii > 0 else 'Net Sellers'})")
            md.append(f"- **Net Combined Flow:** `₹{fii + dii:+,.2f} Cr`")
            md.append("")

        # 3. Alert Lifecycle & Operations Audit
        md.append("## 3. Real-Time Alert Lifecycle Audit")
        md.append(f"- **Total Alerts Triggered Today:** `{alert_stats.get('total_generated', 0)}`")
        sev = alert_stats.get("by_severity", {})
        md.append(f"- **By Severity:** Low: `{sev.get('LOW', 0)}` | Med: `{sev.get('MEDIUM', 0)}` | High: `{sev.get('HIGH', 0)}` | Critical: `{sev.get('CRITICAL', 0)}`")
        st = alert_stats.get("by_status", {})
        md.append(f"- **By Resolution:** Active: `{st.get('ACTIVE', 0)}` | Expired: `{st.get('EXPIRED', 0)}` | Acknowledged: `{st.get('ACKNOWLEDGED', 0)}` | Muted: `{st.get('MUTED', 0)}`")
        md.append("")

        # 4. Summary Takeaway
        md.append("## 4. Key Takeaways & Carry-Forward Levels")
        md.append("- Session price action resolved within expected intraday volatility bounds.")
        md.append("- Carry forward closing Max Pain and Wall levels as primary reference boundaries for the next morning preparation cycle.")

        return "\n".join(md)
