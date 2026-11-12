"""
Streamlit Page: Daily Intelligence & Operations (Modules 17 & 18).
Automated morning preparation, intraday market monitoring, EOD summaries,
multi-horizon prediction accuracy evaluation, hypothetical trading journal,
and operations system health dashboard.
Strict Invariants:
- Simulated risk assessment and paper journal review only.
- ZERO live broker execution or live order placement.
- Explicit REAL, SIMULATED, MIXED, and UNKNOWN provenance disclosures.
"""

import streamlit as st
import pandas as pd
from datetime import datetime, timezone
import json

from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_page_header

st.set_page_config(
    page_title="Daily Intelligence & Operations | Market Analyzer",
    page_icon="🌅",
    layout="wide",
)

render_page_header(
    title="Daily Intelligence & Operations",
    subtitle="Automated Workflows, Market Monitoring, Prediction Evaluation & Daily Trading Journal",
)

# -----------------------------------------------------------------------------
# 0. OPERATOR SESSION STATE & AUTH EXPANDER
# -----------------------------------------------------------------------------
if "operator_token" not in st.session_state:
    st.session_state["operator_token"] = None
if "operator_user" not in st.session_state:
    st.session_state["operator_user"] = "anonymous"

with st.sidebar:
    st.header("🔑 Operator Access")
    if st.session_state["operator_token"]:
        st.success(f"Logged in as `{st.session_state['operator_user']}`")
        if st.button("Log Out"):
            st.session_state["operator_token"] = None
            st.session_state["operator_user"] = "anonymous"
            st.rerun()
    else:
        st.info("Operator authentication required to trigger jobs or submit journal entries.")
        with st.form("op_login_form"):
            u = st.text_input("Username", value="admin")
            p = st.text_input("Password", type="password", value="MarketAnalyzerAdmin2026!")
            submit = st.form_submit_button("Authenticate")
            if submit:
                # Login via api_client
                import requests
                try:
                    res = requests.post(
                        f"{api_client.base_url}/auth/operator/login",
                        json={"username": u, "password": p},
                        timeout=5,
                    )
                    if res.status_code == 200:
                        data = res.json()
                        st.session_state["operator_token"] = data.get("token")
                        st.session_state["operator_user"] = data.get("operator", {}).get("username", u)
                        st.success("Authenticated successfully!")
                        st.rerun()
                    else:
                        st.error(f"Authentication failed: {res.text}")
                except Exception as ex:
                    st.error(f"Login error: {ex}")

# -----------------------------------------------------------------------------
# 1. TOP STATUS BAR & HEALTH TELEMETRY
# -----------------------------------------------------------------------------
health_summary = api_client.get_operations_health() or {}
status_color = "green" if health_summary.get("status") == "HEALTHY" else ("orange" if health_summary.get("status") == "DEGRADED" else "red")

sched_info = health_summary.get("scheduler", {})
is_open = sched_info.get("market_session_open", False)
session_msg = sched_info.get("market_session_message", "Checking session...")
feed_info = health_summary.get("market_feed", {})
feed_running = feed_info.get("is_running", True)
freshness_info = health_summary.get("data_freshness", {})

col_s1, col_s2, col_s3, col_s4, col_s5 = st.columns(5)
with col_s1:
    st.metric("System Health", health_summary.get("status", "HEALTHY"))
with col_s2:
    st.metric("Market Session", "OPEN" if is_open else "CLOSED", delta=session_msg)
with col_s3:
    st.metric("Live Feed", "CONNECTED" if feed_running else "DISCONNECTED")
with col_s4:
    st.metric("Data Freshness", freshness_info.get("status", "FRESH"))
with col_s5:
    st.metric("Provenance", freshness_info.get("provenance", "SIMULATED"))

if health_summary.get("warnings"):
    for w in health_summary["warnings"]:
        st.warning(f"⚠️ {w}")

st.markdown("---")

# -----------------------------------------------------------------------------
# 2. MAIN OPERATIONS TABS
# -----------------------------------------------------------------------------
tab_brief, tab_monitor, tab_eod, tab_journal, tab_jobs = st.tabs([
    "🌅 Morning Market Brief",
    "⚡ Intraday Monitor & Alerts",
    "🌆 EOD Summary & Prediction Accuracy",
    "📓 Daily Trading Journal",
    "⚙️ Scheduler Jobs & Operations Health",
])

token = st.session_state.get("operator_token")

# =============================================================================
# TAB 1: MORNING MARKET BRIEF
# =============================================================================
with tab_brief:
    st.subheader("🌅 Automated Morning Market Preparation")
    st.caption("Aggregates overnight global cues, previous session technical structure, options positioning, and multi-factor bias.")

    col_btn1, col_btn2 = st.columns([2, 4])
    with col_btn1:
        if st.button("🔄 Refresh / Regenerate Morning Brief", use_container_width=True):
            with st.spinner("Generating Morning Market Brief..."):
                res = api_client.generate_morning_brief(force_refresh=True, token=token)
                if res:
                    st.success("Morning Brief regenerated successfully!")
                    st.rerun()
                else:
                    st.error("Failed to generate Morning Brief. Check operator authentication.")

    brief = api_client.get_morning_brief_latest()
    if brief:
        st.info(f"**Session Date:** `{brief.get('session_date')}` | **Provenance:** `{brief.get('provenance')}` | **Generated At:** `{brief.get('generated_at')}`")
        st.markdown(brief.get("content_markdown", "No content available."))

        with st.expander("🔍 Inspect Structured JSON Data"):
            st.json(brief.get("structured_payload", {}))
    else:
        st.info("No Morning Market Brief available yet. Click 'Generate Morning Brief' above.")


# =============================================================================
# TAB 2: INTRADAY MONITOR & LIVE ALERT STREAM
# =============================================================================
with tab_monitor:
    st.subheader("⚡ Continuous Intraday Market Monitoring")
    st.caption("Evaluates indicators, options chain changes, alert triggers, and hypothetical risk guardrails in real-time.")

    col_m1, col_m2 = st.columns([2, 4])
    with col_m1:
        if st.button("▶️ Run Immediate Monitoring Cycle", use_container_width=True):
            with st.spinner("Executing monitoring cycle across target instruments..."):
                m_res = api_client.run_intraday_monitor_cycle(token=token)
                if m_res:
                    st.success("Intraday monitoring cycle completed!")
                    st.rerun()
                else:
                    st.error("Failed to run monitoring cycle. Operator authentication may be required.")

    monitor_status = api_client.get_intraday_monitor_status()
    if monitor_status:
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            st.metric("Instruments Monitored", len(monitor_status.get("symbols_monitored", [])))
        with c2:
            st.metric("Alerts Dispatched", monitor_status.get("alerts_dispatched_count", 0))
        with c3:
            st.metric("Risk Proposals Assessed", monitor_status.get("proposals_assessed_count", 0))
        with c4:
            st.metric("Cycle Latency", f"{monitor_status.get('last_cycle_duration_ms', 0):.1f} ms")

        if monitor_status.get("health_warnings"):
            for hw in monitor_status["health_warnings"]:
                st.warning(f"⚠️ {hw}")

        st.markdown("### Active Monitored Symbols")
        st.write(", ".join([f"`{s}`" for s in monitor_status.get("symbols_monitored", [])]))
    else:
        st.info("Monitoring telemetry unavailable.")


# =============================================================================
# TAB 3: EOD SUMMARY & PREDICTION ACCURACY
# =============================================================================
with tab_eod:
    st.subheader("🌆 Evening Market Summary & Prediction Verification")

    subtab_summary, subtab_pred = st.tabs(["📊 EOD Summary Report", "🎯 Multi-Horizon Prediction Accuracy"])

    with subtab_summary:
        col_e1, col_e2 = st.columns([2, 4])
        with col_e1:
            if st.button("🔄 Generate / Refresh EOD Summary", use_container_width=True):
                with st.spinner("Generating EOD Market Summary..."):
                    eod_res = api_client.generate_eod_summary(force_refresh=True, token=token)
                    if eod_res:
                        st.success("EOD Summary regenerated successfully!")
                        st.rerun()
                    else:
                        st.error("Failed to generate EOD summary. Check operator login.")

        eod = api_client.get_eod_summary_latest()
        if eod:
            st.info(f"**Session Date:** `{eod.get('session_date')}` | **Provenance:** `{eod.get('provenance')}` | **Generated At:** `{eod.get('generated_at')}`")
            st.markdown(eod.get("content_markdown", "No content available."))
            with st.expander("🔍 Inspect Structured EOD JSON"):
                st.json(eod.get("structured_payload", {}))
        else:
            st.info("No EOD Market Summary available yet. Click 'Generate EOD Summary' above.")

    with subtab_pred:
        st.subheader("🎯 Prediction Accuracy & Directional Verification")
        st.caption("Empirical audit comparing directional market bias snapshots against subsequent candle realizations.")

        col_p1, col_p2 = st.columns([2, 4])
        with col_p1:
            if st.button("⚡ Run Multi-Horizon Accuracy Evaluation", use_container_width=True):
                with st.spinner("Evaluating snapshots across horizons..."):
                    p_res = api_client.run_prediction_eval(token=token)
                    if p_res:
                        st.success("Prediction evaluation completed!")
                        st.rerun()
                    else:
                        st.error("Failed to run prediction evaluation.")

        pred_data = api_client.get_prediction_eval(symbol="NIFTY 50")
        if pred_data and "per_symbol_results" in pred_data:
            c1, c2, c3, c4 = st.columns(4)
            with c1:
                st.metric("Total Observations", pred_data.get("total_observations", 0))
            with c2:
                st.metric("Evaluable Observations", pred_data.get("evaluable_observations", 0))
            with c3:
                st.metric("Insufficient Data", pred_data.get("insufficient_data_observations", 0), help="Excluded from accuracy denominator")
            with c4:
                st.metric("Combined Directional Hit Rate", f"{pred_data.get('combined_directional_accuracy_pct', 0.0):.1f}%")

            st.markdown("### Per-Horizon Breakdown (NIFTY 50)")
            nifty_eval = pred_data["per_symbol_results"].get("NIFTY 50", {})
            h_summaries = nifty_eval.get("horizon_summaries", [])
            if h_summaries:
                df_h = pd.DataFrame(h_summaries)
                st.dataframe(df_h, use_container_width=True)
            else:
                st.info("No horizon summaries available.")
        else:
            st.info("No prediction evaluation data available yet.")


# =============================================================================
# TAB 4: DAILY TRADING JOURNAL (HYPOTHETICAL REVIEW)
# =============================================================================
with tab_journal:
    st.subheader("📓 Daily Trading Journal — Hypothetical Review")
    st.error("⚠️ **STRICT SAFETY GUARDRAIL**: ALL ENTRIES ARE HYPOTHETICAL SIMULATED PAPER TRADES. NO REAL BROKER ORDERS.")

    # 1. Summary Metrics Bar
    summary = api_client.get_journal_summary()
    if summary:
        s1, s2, s3, s4, s5, s6 = st.columns(6)
        with s1:
            st.metric("Total Trades", summary.get("total_trades", 0))
        with s2:
            st.metric("Open Paper Positions", summary.get("open_positions", 0))
        with s3:
            st.metric("Closed Trades", summary.get("closed_trades", 0))
        with s4:
            st.metric("Win Rate", f"{summary.get('win_rate_pct', 0):.1f}%")
        with s5:
            pnl_val = summary.get("total_realized_pnl", 0.0)
            st.metric("Simulated Realized P&L", f"₹{pnl_val:+,.2f}", delta=f"{pnl_val:+,.2f}")
        with s6:
            st.metric("Profit Factor", f"{summary.get('profit_factor', 0):.2f}")

    st.markdown("---")

    # 2. Add New Hypothetical Entry / Update Form
    with st.expander("➕ Log New Hypothetical Trade Entry"):
        with st.form("new_journal_entry_form"):
            col_f1, col_f2, col_f3 = st.columns(3)
            with col_f1:
                j_symbol = st.selectbox("Symbol", ["NIFTY 50", "BANK NIFTY", "FINNIFTY"])
                j_dir = st.selectbox("Direction", ["LONG", "SHORT"])
            with col_f2:
                j_entry = st.number_input("Proposed Entry Price", value=24500.0, step=0.5)
                j_sl = st.number_input("Stop Loss Price", value=24400.0, step=0.5)
            with col_f3:
                j_tp = st.number_input("Target Price", value=24700.0, step=0.5)
                j_qty = st.number_input("Quantity", value=25, step=25)

            j_notes = st.text_area("Setup Notes & Rationale", "Breakout above Pivot with bullish CPR alignment.")
            j_submit = st.form_submit_button("Record Hypothetical Paper Trade")

            if j_submit:
                if not token:
                    st.error("Operator authentication required to log trade entries.")
                else:
                    payload = {
                        "symbol": j_symbol,
                        "direction": j_dir,
                        "proposed_entry_price": j_entry,
                        "executed_entry_price": j_entry,
                        "stop_loss_price": j_sl,
                        "target_price": j_tp,
                        "quantity": j_qty,
                        "technical_setup_notes": j_notes,
                    }
                    res = api_client.create_journal_entry(payload, token=token)
                    if res:
                        st.success("Hypothetical entry recorded!")
                        st.rerun()
                    else:
                        st.error("Failed to record entry.")

    # 3. Journal Entries Table
    entries = api_client.get_journal_entries(limit=50)
    if entries:
        df_entries = pd.DataFrame(entries)
        display_cols = [
            "entry_id", "session_date", "symbol", "direction", "status",
            "proposed_entry_price", "stop_loss_price", "target_price",
            "exit_price", "realized_pnl", "return_pct", "exit_reason"
        ]
        available_cols = [c for c in display_cols if c in df_entries.columns]
        st.dataframe(df_entries[available_cols], use_container_width=True)

        # Update entry selector
        with st.expander("✏️ Update or Close Hypothetical Trade"):
            entry_ids = [e["entry_id"] for e in entries if e.get("status") in ("PROPOSED", "ACTIVE_PAPER")]
            if entry_ids:
                with st.form("update_journal_form"):
                    sel_id = st.selectbox("Select Active Entry", entry_ids)
                    col_u1, col_u2 = st.columns(2)
                    with col_u1:
                        new_status = st.selectbox("New Status", ["ACTIVE_PAPER", "CLOSED_PAPER", "INVALIDATED", "DISCARDED"])
                        exit_px = st.number_input("Exit Price", value=24600.0, step=0.5)
                    with col_u2:
                        exit_reason = st.selectbox("Exit Reason", ["TARGET", "STOP_LOSS", "SESSION_SQUARE_OFF", "INVALIDATED", "DISCRETIONARY_EXIT"])
                        lessons = st.text_input("Lessons Learned / Review Notes", "Exit executed near resistance.")

                    up_submit = st.form_submit_button("Update Paper Trade")
                    if up_submit:
                        if not token:
                            st.error("Operator authentication required.")
                        else:
                            up_data = {
                                "status": new_status,
                                "exit_price": exit_px,
                                "exit_reason": exit_reason,
                                "lessons_learned": lessons,
                            }
                            u_res = api_client.update_journal_entry(sel_id, up_data, token=token)
                            if u_res:
                                st.success("Trade updated and P&L realized!")
                                st.rerun()
                            else:
                                st.error("Failed to update trade.")
            else:
                st.info("No active open paper trades to update.")
    else:
        st.info("No journal entries recorded yet.")


# =============================================================================
# TAB 5: SCHEDULER JOBS & OPERATIONS HEALTH
# =============================================================================
with tab_jobs:
    st.subheader("⚙️ Operational Background Jobs (APScheduler)")
    st.caption("Central background scheduler managing 7 non-overlapping operational jobs with distributed database locks.")

    jobs = api_client.get_operational_jobs()
    if jobs:
        df_jobs = pd.DataFrame(jobs)
        st.dataframe(df_jobs, use_container_width=True)

        st.markdown("### Manual Job Trigger (On-Demand)")
        col_t1, col_t2 = st.columns([3, 1])
        with col_t1:
            job_choices = {f"{j['job_name']} ({j['job_id']})": j['job_id'] for j in jobs}
            sel_label = st.selectbox("Select Operational Job", list(job_choices.keys()))
            sel_job_id = job_choices[sel_label]
        with col_t2:
            st.write("")
            st.write("")
            if st.button("🚀 Trigger Job Now", use_container_width=True):
                if not token:
                    st.error("Operator authentication required to trigger jobs.")
                else:
                    with st.spinner(f"Triggering {sel_job_id}..."):
                        trig_res = api_client.trigger_operational_job(sel_job_id, force=True, token=token)
                        if trig_res:
                            st.success(f"Job triggered: {trig_res.get('status', 'SUCCESS')}")
                            st.rerun()
                        else:
                            st.error("Failed to trigger job.")

    st.markdown("---")
    st.subheader("📋 Recent Job Execution Audit Logs")
    history = api_client.get_job_history(limit=25)
    if history:
        df_hist = pd.DataFrame(history)
        hist_cols = ["execution_id", "job_id", "job_name", "status", "triggered_by", "started_at", "duration_ms", "items_processed", "error_message"]
        avail_hist = [c for c in hist_cols if c in df_hist.columns]
        st.dataframe(df_hist[avail_hist], use_container_width=True)
    else:
        st.info("No execution logs recorded yet.")
