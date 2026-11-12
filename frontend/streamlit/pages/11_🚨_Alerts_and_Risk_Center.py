"""
Streamlit Page: Alerts & Risk Center (Modules 15 & 16).
Provides real-time alert monitoring, multi-factor opportunity streaming,
interactive independent pre-trade risk evaluation, and emergency kill-switch controls.
Strict Invariants:
- Alert-only and simulated risk assessment.
- Zero broker execution or live order placement.
"""

import streamlit as st
import pandas as pd
from datetime import datetime, timezone
import json

from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_page_header

st.set_page_config(
    page_title="Alerts & Risk Center | Market Analyzer",
    page_icon="🚨",
    layout="wide",
)

render_page_header(
    title="Alerts & Risk Center",
    subtitle="Module 15 (Real-Time Alert Engine) & Module 16 (Independent Pre-Trade Risk Gate & Safety Guardrails)",
)

# -----------------------------------------------------------------------------
# 1. TOP STATUS BAR & SAFETY CONTROLS
# -----------------------------------------------------------------------------
safety_state = api_client.get_safety_status() or {}
alerts_status = api_client.get_alerts_status() or {}
risk_status = api_client.get_risk_status() or {}
risk_limits = api_client.get_risk_limit_usage() or {}

is_killed = safety_state.get("is_kill_switch_active", False)
feed_connected = alerts_status.get("is_feed_connected", True)
stale_data = alerts_status.get("is_stale_data", False)
provenance = alerts_status.get("data_provenance", "SIMULATED")

if is_killed:
    st.error(
        f"🚨 **EMERGENCY KILL SWITCH IS ACTIVE!** All new trade approvals are BLOCKED. "
        f"Tripped by: `{safety_state.get('tripped_by', 'OPERATOR')}` | Reason: `{safety_state.get('trip_reason', 'Emergency Shutdown')}`"
    )
else:
    st.success("🛡️ **System Status: NORMAL OPERATION** — Independent Risk Gates & Alert Engine Operational.")

col_feed1, col_feed2, col_feed3, col_feed4, col_ctrl = st.columns([1.5, 1.5, 1.5, 1.5, 2])
with col_feed1:
    st.metric("Live Feed Health", "CONNECTED" if feed_connected else "DISCONNECTED", delta=None)
with col_feed2:
    st.metric("Data Freshness", "STALE (>120s)" if stale_data else "FRESH (<30s)", delta=None)
with col_feed3:
    st.metric("Data Provenance", provenance, help="Explicit tracking of data origin")
with col_feed4:
    active_confirmed = alerts_status.get("active_confirmed_alerts", 0)
    st.metric("Active Confirmed Alerts", active_confirmed)

with col_ctrl:
    with st.popover("🛡️ Emergency Safety Controls", use_container_width=True):
        if not is_killed:
            st.subheader("Activate Kill Switch")
            st.warning("Engaging the kill switch immediately blocks all new hypothetical trade approvals.")
            ks_operator = st.text_input("Operator Name", value="RiskOfficer", key="ks_op")
            ks_reason = st.text_area("Trip Reason", value="Market volatility surge / risk limit breach", key="ks_rsn")
            if st.button("🚨 TRIP KILL SWITCH", type="primary", use_container_width=True):
                res = api_client.trip_kill_switch(operator=ks_operator, reason=ks_reason)
                if res and res.get("is_kill_switch_active"):
                    st.success("Kill switch activated!")
                    st.rerun()
                else:
                    st.error("Failed to engage kill switch.")
        else:
            st.subheader("Manual Resume Validation")
            st.info("Deactivating the kill switch requires formal safety acknowledgement.")
            res_operator = st.text_input("Authorizing Operator", value="RiskOfficer", key="res_op")
            res_reason = st.text_area("Resolution Summary", value="Market volatility stabilized, indicators refreshed.", key="res_rsn")
            res_ack = st.text_area(
                "Safety Verification Statement (Required)",
                value="I have verified system telemetry, confirmed index stability, and authorized resumption.",
                key="res_ack",
            )
            if st.button("✅ RESUME NORMAL OPERATIONS", type="primary", use_container_width=True):
                res = api_client.resume_kill_switch(operator=res_operator, reason=res_reason, acknowledgement=res_ack)
                if res and not res.get("is_kill_switch_active"):
                    st.success("Operations resumed successfully!")
                    st.rerun()
                else:
                    st.error("Resume failed. Ensure verification statement is complete.")

st.divider()

# -----------------------------------------------------------------------------
# 1.1 BACKGROUND SCHEDULER TELEMETRY & CONTROLS
# -----------------------------------------------------------------------------
sched_status = api_client.get_alert_scheduler_status() or {}
is_sched_running = sched_status.get("is_running", False)
is_sched_paused = sched_status.get("is_paused", False)
sched_session_open = sched_status.get("market_session_open", False)
sched_session_msg = sched_status.get("market_session_message", "Checking market hours...")

with st.expander("⏱️ Background Alert Scheduler Telemetry & Controls", expanded=False):
    s_col1, s_col2, s_col3, s_col4, s_col5 = st.columns([1.5, 1.5, 1.5, 1.5, 2])
    with s_col1:
        s_state = "PAUSED" if is_sched_paused else ("RUNNING" if is_sched_running else "STOPPED")
        st.metric("Scheduler State", s_state)
    with s_col2:
        st.metric("Market Session", "OPEN" if sched_session_open else "CLOSED", help=sched_session_msg)
    with s_col3:
        st.metric("Scan Interval", f"{sched_status.get('interval_seconds', 60)}s")
    with s_col4:
        st.metric("Executions", sched_status.get("execution_count", 0))
    with s_col5:
        st.caption(f"**Session Info:** {sched_session_msg}")
        if sched_status.get("next_run_time"):
            st.caption(f"**Next Run:** `{sched_status.get('next_run_time')[:19]}`")

    # Control buttons
    b_col1, b_col2, b_col3 = st.columns([1, 1, 1.5])
    with b_col1:
        if is_sched_paused:
            if st.button("▶️ Resume Scheduler", use_container_width=True):
                api_client.resume_alert_scheduler(operator="StreamlitOperator", reason="Manual resume from UI")
                st.rerun()
        else:
            if st.button("⏸️ Pause Scheduler", use_container_width=True):
                api_client.pause_alert_scheduler(operator="StreamlitOperator", reason="Manual pause from UI")
                st.rerun()
    with b_col2:
        if st.button("⚡ Trigger Scan Now", use_container_width=True, type="secondary"):
            with st.spinner("Executing immediate alert scan cycle..."):
                t_res = api_client.trigger_alert_scheduler(force=True, operator="StreamlitOperator")
                if t_res and t_res.get("status") in ["COMPLETED", "SKIPPED_OVERLAPPING"]:
                    st.success(f"Scan completed: {t_res.get('alerts_dispatched', 0)} alerts dispatched.")
                    st.rerun()
                else:
                    st.error("Failed to trigger scan.")
    with b_col3:
        st.caption("Background scheduler runs periodically on Asia/Kolkata timezone with non-overlapping execution locks.")

st.divider()

# -----------------------------------------------------------------------------
# 2. MAIN WORKSPACE TABS
# -----------------------------------------------------------------------------
tab_opps, tab_gate, tab_alerts, tab_rules, tab_audit = st.tabs([
    "⚡ Opportunity Stream",
    "🛡️ Pre-Trade Risk Gate",
    "🔔 Active Alerts & Feed",
    "⚙️ Alert Rules Manager",
    "📜 Safety & Lifecycle Audit",
])

# -----------------------------------------------------------------------------
# TAB 1: OPPORTUNITY STREAM
# -----------------------------------------------------------------------------
with tab_opps:
    st.subheader("Multi-Factor Qualified Trade Opportunities")
    st.caption("Synthesizes Market Bias (Module 12), Technicals (Module 5), Structure (Module 7), Options (Module 6), and News (Module 9).")

    col_scan1, col_scan2, col_scan3 = st.columns([2, 1, 1])
    with col_scan1:
        scan_symbol = st.selectbox("Index / Symbol to Scan", ["NIFTY 50", "BANK NIFTY", "FINNIFTY"], index=0)
    with col_scan2:
        scan_tf = st.selectbox("Timeframe", ["15m", "5m", "1h", "1d"], index=0)
    with col_scan3:
        st.write("")
        st.write("")
        if st.button("⚡ Run On-Demand Scan", use_container_width=True, type="primary"):
            with st.spinner(f"Evaluating multi-factor conditions for {scan_symbol}..."):
                eval_res = api_client.evaluate_alerts(symbol=scan_symbol, timeframe=scan_tf)
                if eval_res:
                    st.success(f"Scan complete! Dispatched {eval_res.get('new_alerts_count', 0)} alerts.")
                else:
                    st.error("Error running market scan.")

    latest_events = api_client.get_latest_alerts(limit=50)
    opp_events = [e for e in latest_events if e.get("category") == "OPPORTUNITY" or "CANDIDATE" in e.get("trigger_type", "")]

    if not opp_events:
        st.info("No active trade opportunities currently detected. Market conditions may be rangebound or non-qualifying.")
    else:
        for opp in opp_events:
            state = opp.get("state", "DETECTED")
            severity = opp.get("severity", "MEDIUM")
            direction = opp.get("direction", "NEUTRAL")

            border_color = "red" if direction == "BEARISH" else "green" if direction == "BULLISH" else "gray"

            with st.container():
                c1, c2, c3, c4 = st.columns([3, 1.5, 1.5, 2])
                with c1:
                    st.markdown(f"### {direction} — {opp.get('trigger_type', 'OPPORTUNITY')}")
                    st.markdown(f"**{opp.get('trigger_description', '')}**")
                    st.caption(f"Symbol: `{opp.get('symbol')}` | Reference Price: ₹{opp.get('reference_price', 0):,.2f}")
                with c2:
                    st.metric("Lifecycle State", state)
                with c3:
                    st.metric("Severity", severity)
                with c4:
                    st.caption(f"ID: `{opp.get('alert_id')}`")
                    st.caption(f"Detected: {opp.get('detection_timestamp', '')[:19]}")

                # Supporting evidence list
                evidence = opp.get("supporting_evidence", [])
                if isinstance(evidence, str):
                    try:
                        evidence = json.loads(evidence)
                    except Exception:
                        evidence = [evidence]
                if evidence:
                    with st.expander("🔍 View Supporting Confluence & Evidence", expanded=False):
                        for item in evidence:
                            st.write(f"- {item}")
                        if opp.get("invalidation_condition"):
                            st.info(f"**Invalidation Condition:** {opp.get('invalidation_condition')}")

                # Action buttons
                b1, b2, b3, b_sp = st.columns([1, 1, 1, 3])
                with b1:
                    if st.button("Acknowledge", key=f"ack_{opp.get('alert_id')}"):
                        api_client.acknowledge_alert(opp.get("alert_id"), note="Operator acknowledged in UI")
                        st.rerun()
                with b2:
                    if st.button("Snooze 30m", key=f"snz_{opp.get('alert_id')}"):
                        api_client.snooze_alert(opp.get("alert_id"), duration_minutes=30, reason="Snoozed in UI")
                        st.rerun()
                with b3:
                    if st.button("Resolve", key=f"res_{opp.get('alert_id')}"):
                        api_client.resolve_alert(opp.get("alert_id"), target_state="RESOLVED", reason="Resolved in UI")
                        st.rerun()
                st.divider()

# -----------------------------------------------------------------------------
# TAB 2: INDEPENDENT PRE-TRADE RISK GATE
# -----------------------------------------------------------------------------
with tab_gate:
    st.subheader("Independent Pre-Trade Risk Gate & Position Sizer")
    st.caption("Module 16 evaluates hypothetical trade proposals against 12 independent safety rules. Strictly simulated; zero broker execution.")

    col_prop, col_res = st.columns([1, 1.2])

    with col_prop:
        st.markdown("#### 1. Submit Hypothetical Proposal")
        p_symbol = st.selectbox("Instrument", ["NIFTY 50", "BANK NIFTY", "FINNIFTY"], index=0, key="p_sym")
        p_direction = st.radio("Direction", ["BUY", "SELL"], horizontal=True, key="p_dir")

        # Context-aware defaults
        default_price = 24500.0 if "NIFTY 50" in p_symbol else 52000.0 if "BANK" in p_symbol else 23000.0
        p_entry = st.number_input("Proposed Entry Price (₹)", value=default_price, step=5.0, key="p_ent")

        if p_direction == "BUY":
            p_stop = st.number_input("Stop Loss Price (₹) — Must be < Entry", value=p_entry - 50.0, step=5.0, key="p_stp")
            p_target = st.number_input("Target Price (₹) — Must be > Entry", value=p_entry + 150.0, step=5.0, key="p_tgt")
        else:
            p_stop = st.number_input("Stop Loss Price (₹) — Must be > Entry", value=p_entry + 50.0, step=5.0, key="p_stp")
            p_target = st.number_input("Target Price (₹) — Must be < Entry", value=p_entry - 150.0, step=5.0, key="p_tgt")

        p_cap = st.number_input("Capital Override (₹)", value=2000000.0, step=100000.0, help="Optional portfolio capital base for sizing")
        p_notes = st.text_input("Opportunity Context Notes", value="Multi-Factor Breakout Confluence", key="p_nts")
        p_req_inst = st.checkbox("Enforce Official Instrument Master Validation", value=False, help="Requires contract to match official instruments catalog with valid tick size and non-expired contract.", key="p_req_inst")

        eval_button = st.button("🛡️ Evaluate Independent Risk Gate", type="primary", use_container_width=True)

    with col_res:
        st.markdown("#### 2. Risk Evaluation & Sizing Outcome")
        if eval_button:
            proposal_payload = {
                "symbol": p_symbol,
                "direction": p_direction,
                "proposed_entry_price": float(p_entry),
                "stop_loss_price": float(p_stop),
                "target_price": float(p_target),
                "capital_override": float(p_cap),
                "context_notes": p_notes,
                "require_instrument_master": p_req_inst,
            }
            with st.spinner("Running 12-rule independent risk validation pipeline..."):
                assessment = api_client.assess_hypothetical_proposal(proposal_payload)

            if assessment:
                decision = assessment.get("gate_decision", "REJECTED")
                is_approved = assessment.get("is_approved", False)

                if is_approved:
                    st.success(f"### ✅ {decision}")
                    st.caption("Proposal satisfies all 12 independent safety gates for simulated paper review.")
                else:
                    st.error(f"### ❌ {decision}")

                # Metrics grid
                m1, m2, m3 = st.columns(3)
                with m1:
                    st.metric("Exchange Lot Size", assessment.get("lot_size", 1))
                with m2:
                    st.metric("Constrained Quantity", f"{assessment.get('calculated_quantity', 0)} units")
                with m3:
                    st.metric("Reward-to-Risk (R:R)", f"{assessment.get('reward_to_risk_ratio', 0.0):.2f}")

                m4, m5, m6 = st.columns(3)
                with m4:
                    st.metric("Max Monetary Loss", f"₹{assessment.get('max_monetary_loss', 0.0):,.2f}")
                with m5:
                    st.metric("Est. Statutory Costs", f"₹{assessment.get('estimated_costs', 0.0):,.2f}")
                with m6:
                    st.metric("Est. Slippage", f"₹{assessment.get('estimated_slippage', 0.0):,.2f}")

                # Rejection reasons if any
                reasons = assessment.get("rejection_reasons", [])
                if reasons:
                    st.markdown("##### 🚨 Gate Rejection Reasons:")
                    for r in reasons:
                        st.warning(f"- {r}")

                st.info(f"**Disclaimer:** {assessment.get('disclaimer', '')}")
            else:
                st.error("Failed to evaluate proposal. Please check server status.")
        else:
            st.info("Submit a hypothetical proposal to execute the 12-gate independent risk evaluation.")

    # Daily limits summary
    st.divider()
    st.markdown("#### 3. Current Daily Risk & Loss Budget Utilization")
    d1, d2, d3, d4 = st.columns(4)
    with d1:
        st.metric("Daily Realized P&L", f"₹{risk_limits.get('simulated_realized_pnl', 0.0):,.2f}")
    with d2:
        st.metric("Remaining Loss Allowance", f"₹{risk_limits.get('remaining_daily_loss_allowance', 0.0):,.2f}")
    with d3:
        st.metric("Consecutive Losses", risk_limits.get("consecutive_losses", 0))
    with d4:
        st.metric("Open Position Count", risk_limits.get("current_open_positions_count", 0))

# -----------------------------------------------------------------------------
# TAB 3: ACTIVE ALERTS & FEED
# -----------------------------------------------------------------------------
with tab_alerts:
    st.subheader("Active & Acknowledged Alerts")
    category_filter = st.selectbox("Filter Category", ["ALL", "MARKET_BIAS", "TECHNICAL", "MARKET_STRUCTURE", "OPTIONS", "NEWS_EVENT"])
    alerts = api_client.get_latest_alerts(limit=50)

    if category_filter != "ALL":
        alerts = [a for a in alerts if a.get("category") == category_filter]

    if alerts:
        df_alerts = pd.DataFrame(alerts)
        display_cols = ["alert_id", "symbol", "category", "trigger_type", "severity", "state", "reference_price", "detection_timestamp"]
        avail_cols = [c for c in display_cols if c in df_alerts.columns]
        st.dataframe(df_alerts[avail_cols], use_container_width=True)
    else:
        st.info("No active alerts matching the selected filter.")

# -----------------------------------------------------------------------------
# TAB 4: ALERT RULES MANAGER
# -----------------------------------------------------------------------------
with tab_rules:
    st.subheader("Configurable Alert Rules Registry")
    st.caption("Active detection rules scanned by Module 15.")

    rules = api_client.get_alert_rules()
    if rules:
        df_rules = pd.DataFrame(rules)
        display_rule_cols = ["id", "rule_name", "symbol", "category", "trigger_type", "severity", "is_enabled", "cooldown_minutes", "description"]
        avail_r_cols = [c for c in display_rule_cols if c in df_rules.columns]
        st.dataframe(df_rules[avail_r_cols], use_container_width=True)
    else:
        st.info("No alert rules currently registered.")

# -----------------------------------------------------------------------------
# TAB 5: SAFETY & LIFECYCLE AUDIT
# -----------------------------------------------------------------------------
with tab_audit:
    st.subheader("Immutable Audit Trails")
    st.caption("Persistent audit trail of safety kill-switch events and alert state transitions.")

    # Audit events
    history = api_client.get_alert_history(limit=50)
    if history:
        st.markdown("##### Recent Alert Event History")
        df_hist = pd.DataFrame(history)
        hist_cols = ["alert_id", "symbol", "category", "trigger_type", "state", "severity", "reference_price", "created_at"]
        avail_h = [c for c in hist_cols if c in df_hist.columns]
        st.dataframe(df_hist[avail_h], use_container_width=True)
    else:
        st.info("No historical alerts recorded yet.")
