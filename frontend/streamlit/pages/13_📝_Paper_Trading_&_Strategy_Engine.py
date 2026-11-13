"""
Streamlit Page: Paper Trading & Strategy Management Engine (Phase 11).
Interactive simulation dashboard with 9 dedicated modules:
1. Strategy Builder (Configure, duplicate, archive, and tune strategies)
2. Signal Monitor (Explainable multi-factor trade signals with satisfied/unmet conditions)
3. Simulated Order Book (Submit, review, and cancel simulated orders)
4. Open Positions (Mark-to-market P&L, stop-loss, target, and dynamic trailing stop monitoring)
5. Portfolio Overview (Capital, available margin, daily risk budget, drawdown)
6. Trade History (Closed trades, statutory ESTIMATED_NSE_v2 costs, holding times)
7. Strategy Performance Analytics (Win rate, profit factor, Sharpe/Sortino, sample size warnings)
8. Strategy Comparison Matrix (Side-by-side performance benchmarking)
9. Paper Trading Configuration (Execution friction, slippage, and tariff disclosures)

Strict Invariants:
- Zero broker execution: 100% simulated paper trading.
- Never mix backtest runs with paper trading records.
- Explicit PROVENANCE and INSUFFICIENT_SAMPLE warnings on small samples.
"""

import streamlit as st
import pandas as pd
import json
from datetime import datetime, timezone
from typing import Dict, Any, List

from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_page_header

st.set_page_config(
    page_title="Paper Trading & Strategy Engine | Market Analyzer",
    page_icon="📝",
    layout="wide",
)

render_page_header(
    title="Paper Trading & Strategy Engine",
    subtitle="Simulated Execution, Strategy Management, Signal Monitoring & Performance Analytics",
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
        st.info("Operator authentication required to modify strategies or submit orders.")
        with st.form("paper_op_login"):
            u = st.text_input("Username", value="admin")
            p = st.text_input("Password", type="password", value="MarketAnalyzerAdmin2026!")
            submit = st.form_submit_button("Authenticate")
            if submit:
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

    st.markdown("---")
    st.markdown("### 🛡️ Safety Invariants")
    st.caption("• **No Broker Connection**: Strictly simulated paper execution.")
    st.caption("• **Cost Model**: ESTIMATED_NSE_v2 statutory & exchange tariffs.")
    st.caption("• **Risk Gate**: Pre-trade exposure & loss budget checks.")
    st.caption("• **Square-off**: Mandatory EOD intraday liquidation at 15:20 IST.")

# -----------------------------------------------------------------------------
# 1. TOP PORTFOLIO SUMMARY METRICS
# -----------------------------------------------------------------------------
portfolio = api_client.get_paper_portfolio_snapshot() or {}
capital = portfolio.get("total_capital", 1000000.0)
avail_margin = portfolio.get("available_margin", 1000000.0)
alloc_margin = portfolio.get("allocated_margin", 0.0)
unreal_pnl = portfolio.get("unrealized_pnl", 0.0)
real_pnl = portfolio.get("realized_pnl", 0.0)
open_pos_cnt = portfolio.get("open_positions_count", 0)
open_ord_cnt = portfolio.get("open_orders_count", 0)

m1, m2, m3, m4, m5, m6 = st.columns(6)
m1.metric("Simulated Capital", f"₹{capital:,.2f}")
m2.metric("Available Margin", f"₹{avail_margin:,.2f}")
m3.metric("Allocated Margin", f"₹{alloc_margin:,.2f}")
m4.metric("Unrealized MTM", f"₹{unreal_pnl:,.2f}", delta=f"{unreal_pnl:+.2f}")
m5.metric("Realized P&L Today", f"₹{real_pnl:,.2f}", delta=f"{real_pnl:+.2f}")
m6.metric("Active Positions / Orders", f"{open_pos_cnt} / {open_ord_cnt}")

st.markdown("---")

# -----------------------------------------------------------------------------
# 2. TAB NAVIGATION
# -----------------------------------------------------------------------------
tabs = st.tabs([
    "🛠️ Strategy Builder",
    "📡 Signal Monitor",
    "📋 Simulated Order Book",
    "🎯 Open Positions",
    "💼 Portfolio Overview",
    "📜 Trade History",
    "📈 Performance Analytics",
    "⚖️ Strategy Comparison",
    "⚙️ Configuration",
])

# -----------------------------------------------------------------------------
# TAB 1: STRATEGY BUILDER
# -----------------------------------------------------------------------------
with tabs[0]:
    st.subheader("🛠️ Strategy Builder & Version Management")
    st.caption("Configure multi-factor entry/exit parameters, indicator thresholds, and risk limits.")

    strategies = api_client.get_strategies(include_archived=True)
    active_strats = [s for s in strategies if not s.get("is_archived")]

    strat_col1, strat_col2 = st.columns([1, 2])

    with strat_col1:
        st.markdown("### Configured Strategies")
        if not strategies:
            st.info("No strategies found. Baseline strategies will seed on backend start.")
        else:
            strat_options = {s["strategy_id"]: f"{s['name']} (v{s['active_version']})" for s in strategies}
            selected_strat_id = st.selectbox(
                "Select Strategy to Inspect / Edit",
                options=list(strat_options.keys()),
                format_func=lambda k: strat_options[k],
            )
            selected_strat = next((s for s in strategies if s["strategy_id"] == selected_strat_id), None)

            if selected_strat:
                st.markdown(f"**Status**: {'🟢 ACTIVE' if selected_strat.get('is_active') else '🔴 DISABLED'}")
                if selected_strat.get("is_archived"):
                    st.warning("⚠️ This strategy is ARCHIVED.")
                st.markdown(f"**Timeframe**: `{selected_strat.get('timeframe')}`")
                st.markdown(f"**Segment**: `{selected_strat.get('market_segment')}`")
                st.markdown(f"**Instruments**: `{', '.join(selected_strat.get('applicable_instruments', []))}`")
                st.markdown(f"**Description**: {selected_strat.get('description') or 'N/A'}")

                # Version History Expander
                with st.expander("Audit Version History"):
                    versions = api_client.get_strategy_versions(selected_strat_id)
                    for v in versions:
                        st.markdown(f"• **Version {v['version_number']}** ({v['created_at'][:10]}): {v.get('changelog')}")

                # Action Controls
                st.markdown("#### Strategy Actions")
                c_act1, c_act2, c_act3 = st.columns(3)
                with c_act1:
                    toggle_label = "Disable" if selected_strat.get("is_active") else "Enable"
                    if st.button(toggle_label, disabled=not st.session_state["operator_token"]):
                        new_state = not selected_strat.get("is_active")
                        res = api_client.update_strategy(
                            selected_strat_id, {"is_active": new_state}, token=st.session_state["operator_token"]
                        )
                        if res:
                            st.success(f"Strategy {toggle_label}d!")
                            st.rerun()
                with c_act2:
                    if st.button("Archive", disabled=not st.session_state["operator_token"] or selected_strat.get("is_archived")):
                        res = api_client.archive_strategy(selected_strat_id, token=st.session_state["operator_token"])
                        if res:
                            st.success("Strategy archived!")
                            st.rerun()
                with c_act3:
                    if not st.session_state["operator_token"]:
                        st.caption("🔒 Auth required")

    with strat_col2:
        st.markdown("### Create or Edit Strategy")
        mode = st.radio("Mode", ["Edit Selected Strategy", "Create New Strategy", "Duplicate Strategy"], horizontal=True)

        if mode == "Edit Selected Strategy" and selected_strat:
            p = selected_strat.get("parameters", {})
            ind_p = p.get("indicator_conditions", {})
            struct_p = p.get("market_structure", {})
            opt_p = p.get("options_analytics", {})

            with st.form("edit_strat_form"):
                st.markdown(f"**Editing: `{selected_strat['name']}` (Active Version: {selected_strat['active_version']})**")
                e_name = st.text_input("Strategy Name", value=selected_strat["name"])
                e_desc = st.text_area("Description", value=selected_strat.get("description") or "")
                e_timeframe = st.selectbox("Timeframe", ["1m", "5m", "15m", "30m", "1h", "1d"], index=["1m", "5m", "15m", "30m", "1h", "1d"].index(selected_strat.get("timeframe", "15m")))

                col_e1, col_e2 = st.columns(2)
                with col_e1:
                    st.markdown("**Technicals & Structure**")
                    rsi_min = st.number_input("RSI Bullish Min", value=float(ind_p.get("rsi_bullish_min", 54.0)), step=1.0)
                    rsi_max = st.number_input("RSI Bearish Max", value=float(ind_p.get("rsi_bearish_max", 46.0)), step=1.0)
                    vwap_chk = st.checkbox("Require VWAP Confirmation", value=bool(ind_p.get("vwap_confirmation", True)))
                    cpr_chk = st.checkbox("Require CPR Breakout", value=bool(struct_p.get("cpr_breakout", True)))

                with col_e2:
                    st.markdown("**Bias, Options & Risk**")
                    bias_thresh = st.number_input("Min Market Bias Threshold", value=float(p.get("market_bias_threshold", 15.0)), step=5.0)
                    conv_thresh = st.number_input("Min Conviction Threshold", value=float(p.get("min_conviction_threshold", 60.0)), step=5.0)
                    sl_val = st.number_input("Stop Loss (Points)", value=float(p.get("stop_loss_value", 30.0)), step=5.0)
                    tp_val = st.number_input("Target (R:R Ratio)", value=float(p.get("target_value", 2.0)), step=0.5)

                col_e3, col_e4 = st.columns(2)
                with col_e3:
                    trail_chk = st.checkbox("Enable Trailing Stop", value=bool(p.get("trailing_stop_enabled", False)))
                    trail_act = st.number_input("Trailing Activation (Points Profit)", value=float(p.get("trailing_stop_activation", 30.0)), step=5.0)
                with col_e4:
                    trail_dist = st.number_input("Trailing Distance (Points)", value=float(p.get("trailing_stop_distance", 20.0)), step=5.0)
                    max_trades = st.number_input("Max Daily Trades", value=int(p.get("max_daily_trades", 3)), step=1)

                changelog = st.text_input("Changelog Note for New Version", value=f"Updated parameters by {st.session_state['operator_user']}")
                save_submit = st.form_submit_button("Save Changes (Bumps Strategy Version)", disabled=not st.session_state["operator_token"])

                if save_submit:
                    new_params = {
                        "indicator_conditions": {
                            "rsi_period": 14,
                            "rsi_bullish_min": rsi_min,
                            "rsi_bearish_max": rsi_max,
                            "ema_fast": 9,
                            "ema_slow": 21,
                            "vwap_confirmation": vwap_chk,
                        },
                        "market_structure": {
                            "cpr_breakout": cpr_chk,
                            "pivot_confluence": True,
                        },
                        "options_analytics": opt_p,
                        "market_bias_threshold": bias_thresh,
                        "min_conviction_threshold": conv_thresh,
                        "stop_loss_type": "PIVOT_LEVEL",
                        "stop_loss_value": sl_val,
                        "target_type": "RISK_REWARD_RATIO",
                        "target_value": tp_val,
                        "trailing_stop_enabled": trail_chk,
                        "trailing_stop_activation": trail_act,
                        "trailing_stop_distance": trail_dist,
                        "max_daily_trades": max_trades,
                    }
                    payload = {
                        "name": e_name,
                        "description": e_desc,
                        "timeframe": e_timeframe,
                        "parameters": new_params,
                        "changelog": changelog,
                    }
                    res = api_client.update_strategy(selected_strat_id, payload, token=st.session_state["operator_token"])
                    if res:
                        st.success(f"Strategy updated to version {res.get('active_version')}!")
                        st.rerun()

        elif mode == "Create New Strategy":
            with st.form("create_strat_form"):
                n_id = st.text_input("Strategy ID (unique lowercase alphanumeric)", value="strat_custom_01")
                n_name = st.text_input("Strategy Name", value="Custom Trend Breakout")
                n_desc = st.text_area("Description", value="User-defined momentum strategy.")
                n_insts = st.multiselect("Applicable Instruments", ["NIFTY 50", "BANK NIFTY", "RELIANCE"], default=["NIFTY 50", "BANK NIFTY"])
                n_timeframe = st.selectbox("Timeframe", ["1m", "5m", "15m", "30m", "1h", "1d"], index=2)
                create_submit = st.form_submit_button("Create Strategy", disabled=not st.session_state["operator_token"])

                if create_submit:
                    payload = {
                        "strategy_id": n_id,
                        "name": n_name,
                        "description": n_desc,
                        "applicable_instruments": n_insts,
                        "timeframe": n_timeframe,
                    }
                    res = api_client.create_strategy(payload, token=st.session_state["operator_token"])
                    if res:
                        st.success("New strategy created!")
                        st.rerun()

        elif mode == "Duplicate Strategy" and selected_strat:
            with st.form("duplicate_strat_form"):
                d_id = st.text_input("New Strategy ID", value=f"{selected_strat['strategy_id']}_copy")
                d_name = st.text_input("New Name", value=f"Copy of {selected_strat['name']}")
                d_desc = st.text_area("Description", value=f"Duplicated from {selected_strat['strategy_id']}")
                dup_submit = st.form_submit_button("Duplicate", disabled=not st.session_state["operator_token"])

                if dup_submit:
                    payload = {"new_strategy_id": d_id, "new_name": d_name, "description": d_desc}
                    res = api_client.duplicate_strategy(selected_strat_id, payload, token=st.session_state["operator_token"])
                    if res:
                        st.success("Strategy duplicated successfully!")
                        st.rerun()

# -----------------------------------------------------------------------------
# TAB 2: SIGNAL MONITOR
# -----------------------------------------------------------------------------
with tabs[1]:
    st.subheader("📡 Multi-Factor Strategy Signal Monitor")
    st.caption("Real-time stream of directional signals synthesized from technicals, market structure, options, and directional bias.")

    sig_top1, sig_top2 = st.columns([3, 1])
    with sig_top2:
        if st.button("⚡ Evaluate Signals Now", disabled=not st.session_state["operator_token"]):
            with st.spinner("Evaluating active strategies across instruments..."):
                res = api_client.evaluate_signals({"force_evaluate": True}, token=st.session_state["operator_token"])
                if res is not None:
                    st.success(f"Evaluated! Emitted {len(res)} signals.")
                    st.rerun()

    signals = api_client.get_strategy_signals(limit=50)
    if not signals:
        st.info("No active signals generated yet. Click 'Evaluate Signals Now' or wait for the background scheduler.")
    else:
        for s in signals:
            dir_color = "🟢 LONG" if s["direction"] == "LONG" else "🔴 SHORT"
            status_badge = f"`{s['status']}`"
            with st.expander(f"{dir_color} on **{s['symbol']}** ({s['strategy_id']} v{s['version_number']}) — Reference: ₹{s['reference_price']:,.2f} | Status: {status_badge}", expanded=(s["status"] == "ACTIVE")):
                sc1, sc2, sc3, sc4 = st.columns(4)
                sc1.metric("Suggested Entry", f"₹{s['suggested_entry_price']:,.2f}")
                sc2.metric("Stop Loss", f"₹{s['stop_loss_price']:,.2f}")
                sc3.metric("Target Price", f"₹{s['target_price']:,.2f}")
                sc4.metric("Reward-to-Risk", f"1 : {s['reward_to_risk_ratio']:.2f}")

                st.markdown(f"**Heuristic Conviction Score**: `{s['conviction_score']:.1f} / 100` *(non-statistical heuristic)*")
                st.caption(f"Provenance: `{s['provenance']}` | Freshness: `{s['freshness_status']}` | Timestamp: `{s['signal_timestamp'][:19]}`")

                ev_c1, ev_c2 = st.columns(2)
                with ev_c1:
                    st.markdown("**✅ Conditions Satisfied:**")
                    for c in s.get("conditions_satisfied", []):
                        st.markdown(f"- {c}")
                with ev_c2:
                    st.markdown("**⚠️ Invalidation Rules:**")
                    for inv in s.get("invalidation_conditions", []):
                        st.markdown(f"- {inv}")

                # Quick Submit Order Button
                if s["status"] == "ACTIVE":
                    st.markdown("---")
                    sub_c1, sub_c2 = st.columns([2, 1])
                    with sub_c2:
                        if st.button(f"Submit Simulated {s['direction']} Order", key=f"btn_sub_{s['signal_id']}", disabled=not st.session_state["operator_token"]):
                            lot_size = 25 if "NIFTY" in s["symbol"] and "BANK" not in s["symbol"] else (15 if "BANK" in s["symbol"] else 1)
                            order_payload = {
                                "strategy_id": s["strategy_id"],
                                "signal_id": s["signal_id"],
                                "symbol": s["symbol"],
                                "order_type": "MARKET",
                                "direction": "BUY" if s["direction"] == "LONG" else "SELL",
                                "quantity": lot_size,
                            }
                            res = api_client.submit_simulated_order(order_payload, token=st.session_state["operator_token"])
                            if res:
                                st.success(f"Order submitted: `{res.get('order_id')}` (Status: {res.get('status')})")
                                st.rerun()

# -----------------------------------------------------------------------------
# TAB 3: SIMULATED ORDER BOOK
# -----------------------------------------------------------------------------
with tabs[2]:
    st.subheader("📋 Simulated Order Book")
    st.caption("Order lifecycle management: CREATED -> PENDING -> OPEN -> FILLED / CANCELLED / REJECTED.")

    with st.expander("➕ Submit New Simulated Order"):
        with st.form("manual_order_form"):
            o_col1, o_col2, o_col3, o_col4 = st.columns(4)
            with o_col1:
                o_sym = st.selectbox("Symbol", ["NIFTY 50", "BANK NIFTY", "RELIANCE"])
            with o_col2:
                o_dir = st.selectbox("Direction", ["BUY", "SELL"])
            with o_col3:
                o_type = st.selectbox("Order Type", ["MARKET", "LIMIT", "STOP_MARKET", "STOP_LIMIT"])
            with o_col4:
                o_qty = st.number_input("Quantity (Lot multiple)", value=25, step=25)

            o_col5, o_col6 = st.columns(2)
            with o_col5:
                o_price = st.number_input("Limit Price (for LIMIT / STOP_LIMIT)", value=24200.0, step=0.05)
            with o_col6:
                o_trig = st.number_input("Trigger Price (for STOP orders)", value=24250.0, step=0.05)

            o_submit = st.form_submit_button("Submit Simulated Order", disabled=not st.session_state["operator_token"])
            if o_submit:
                payload = {
                    "symbol": o_sym,
                    "order_type": o_type,
                    "direction": o_dir,
                    "quantity": int(o_qty),
                    "price": o_price if "LIMIT" in o_type else None,
                    "trigger_price": o_trig if "STOP" in o_type else None,
                }
                res = api_client.submit_simulated_order(payload, token=st.session_state["operator_token"])
                if res:
                    st.success(f"Order created: `{res.get('order_id')}` (Status: {res.get('status')})")
                    st.rerun()

    # Filter Orders
    orders = api_client.get_simulated_orders(limit=50)
    if not orders:
        st.info("No simulated orders recorded in database.")
    else:
        df_orders = pd.DataFrame(orders)
        cols_to_show = [
            "order_id", "symbol", "order_type", "direction", "quantity",
            "filled_quantity", "remaining_quantity", "price", "status",
            "average_fill_price", "slippage_incurred", "costs_incurred",
            "submitted_at", "expired_at"
        ]
        available_cols = [c for c in cols_to_show if c in df_orders.columns]
        st.dataframe(df_orders[available_cols], use_container_width=True)

        # Cancel or Expire open orders
        open_orders = [o for o in orders if o["status"] in ("OPEN", "PENDING", "PARTIALLY_FILLED")]
        if open_orders:
            st.markdown("#### Manage Active Orders")
            m_col1, m_col2, m_col3 = st.columns([3, 1, 1])
            with m_col1:
                c_ord_sel = st.selectbox("Select Order", [o["order_id"] for o in open_orders])
            with m_col2:
                if st.button("Cancel Order", disabled=not st.session_state["operator_token"]):
                    res = api_client.cancel_simulated_order(c_ord_sel, token=st.session_state["operator_token"])
                    if res:
                        st.success("Order cancelled and pro-rata risk reservation released!")
                        st.rerun()
            with m_col3:
                if st.button("Expire All Orders", disabled=not st.session_state["operator_token"]):
                    res = api_client.expire_simulated_orders(token=st.session_state["operator_token"])
                    if res:
                        st.success(f"Expired {res.get('orders_expired')} open orders!")
                        st.rerun()

# -----------------------------------------------------------------------------
# TAB 4: OPEN POSITIONS
# -----------------------------------------------------------------------------
with tabs[3]:
    st.subheader("🎯 Open Positions & Dynamic Monitoring")
    st.caption("Real-time Mark-to-Market (MTM), Stop Loss, Target, and Dynamic Trailing Stop tracking.")

    pos_top1, pos_top2 = st.columns([3, 1])
    with pos_top2:
        if st.button("🚨 Square-Off All Positions", disabled=not st.session_state["operator_token"]):
            res = api_client.square_off_all_positions(token=st.session_state["operator_token"])
            if res:
                st.success(f"Squared off {res.get('positions_closed')} positions!")
                st.rerun()

    positions = api_client.get_simulated_positions()
    if not positions:
        st.info("No open simulated positions currently active.")
    else:
        for p in positions:
            p_dir = "🟢 LONG" if p["direction"] == "LONG" else "🔴 SHORT"
            pnl_val = p.get("unrealized_pnl", 0.0)
            pnl_color = "green" if pnl_val >= 0 else "red"

            with st.container():
                st.markdown(f"### {p_dir} **{p['symbol']}** x {p['quantity']} | Position ID: `{p['position_id']}`")
                pc1, pc2, pc3, pc4, pc5 = st.columns(5)
                pc1.metric("Avg Entry", f"₹{p['average_entry_price']:,.2f}")
                pc2.metric("Market Price", f"₹{p['current_market_price']:,.2f}")
                pc3.metric("Stop Loss", f"₹{p['stop_loss_price']:,.2f}")
                pc4.metric("Target", f"₹{p['target_price']:,.2f}")
                pc5.metric("Unrealized MTM", f"₹{pnl_val:,.2f}", delta=f"{pnl_val:+.2f}")

                if p.get("safety_status") in ("STALE_DATA_SUSPENDED", "STALE_DATA_PROTECTED"):
                    st.warning(f"⚠️ **Safety Status**: `{p.get('safety_status')}` | Automated price-based exits are suspended. Trading paused for safety. Last valid price: ₹{p.get('last_valid_market_price', p['current_market_price']):,.2f}")
                elif p.get("trailing_stop_enabled"):
                    st.caption(f"🔄 **Trailing Stop Active**: Trail Price: ₹{p.get('trailing_stop_price', 0.0):,.2f} | Distance: {p.get('trailing_stop_distance')} pts")

                close_c1, close_c2, close_c3 = st.columns([2, 2, 1])
                with close_c2:
                    partial_qty = st.number_input(
                        "Exit Qty (optional)",
                        min_value=0,
                        max_value=int(p["quantity"]),
                        value=0,
                        step=int(p.get("lot_size", 1)),
                        key=f"exit_qty_{p['position_id']}",
                        help="Leave 0 to close full position, or enter partial quantity."
                    )
                with close_c3:
                    if st.button("Close Position", key=f"btn_close_{p['position_id']}", disabled=not st.session_state["operator_token"]):
                        payload = {"exit_reason": "MANUAL"}
                        if partial_qty > 0 and partial_qty < p["quantity"]:
                            payload["exit_quantity"] = int(partial_qty)
                        res = api_client.close_simulated_position(p["position_id"], payload, token=st.session_state["operator_token"])
                        if res:
                            st.success(f"Position executed! Realized P&L: ₹{res.get('net_pnl', 0.0):,.2f}")
                            st.rerun()
                st.markdown("---")

# -----------------------------------------------------------------------------
# TAB 5: PORTFOLIO OVERVIEW
# -----------------------------------------------------------------------------
with tabs[4]:
    st.subheader("💼 Simulated Portfolio & Margin Overview")
    st.caption("Auditable capital allocations, statutory cost deductions, and risk margin utilization.")

    p_col1, p_col2 = st.columns(2)
    with p_col1:
        st.markdown("### Capital & Margin Telemetry")
        p_data = {
            "Metric": ["Total Base Capital", "Allocated Margin", "Available Margin", "Unrealized MTM P&L", "Realized P&L Today", "Daily Loss Gauge", "Drawdown from Peak"],
            "Value": [
                f"₹{capital:,.2f}",
                f"₹{alloc_margin:,.2f}",
                f"₹{avail_margin:,.2f}",
                f"₹{unreal_pnl:,.2f}",
                f"₹{real_pnl:,.2f}",
                f"{portfolio.get('daily_loss_pct', 0.0):.2f}%",
                f"{portfolio.get('drawdown_pct', 0.0):.2f}%",
            ]
        }
        st.table(pd.DataFrame(p_data))

    with p_col2:
        st.markdown("### Risk Limits Utilization (Phase 9)")
        risk_usage = api_client.get_risk_limit_usage() or {}
        st.markdown(f"• **Open Positions**: `{risk_usage.get('current_open_positions_count', 0)} / {risk_usage.get('max_open_positions', 3)}`")
        st.markdown(f"• **Total Exposure**: `₹{risk_usage.get('current_total_exposure', 0.0):,.2f} / ₹{risk_usage.get('max_total_exposure', 500000.0):,.2f}`")
        st.markdown(f"• **Consecutive Losses**: `{risk_usage.get('consecutive_losses', 0)}`")
        st.markdown(f"• **Safety Lockout Active**: `{'🔴 YES' if risk_usage.get('is_lockout_active') else '🟢 NO'}`")
        st.markdown(f"• **Daily Loss Limit Reached**: `{'🔴 YES' if risk_usage.get('is_loss_limit_reached') else '🟢 NO'}`")

# -----------------------------------------------------------------------------
# TAB 6: TRADE HISTORY
# -----------------------------------------------------------------------------
with tabs[5]:
    st.subheader("📜 Historical Closed Simulated Trades")
    st.caption("Closed positions with itemized ESTIMATED_NSE_v2 statutory taxes, brokerage, and net returns.")

    trades = api_client.get_simulated_trades(limit=100)
    if not trades:
        st.info("No closed trades recorded yet.")
    else:
        df_trades = pd.DataFrame(trades)
        t_cols = ["trade_id", "strategy_id", "symbol", "direction", "quantity", "entry_price", "exit_price", "gross_pnl", "total_costs", "net_pnl", "return_pct", "exit_reason", "duration_seconds", "exit_time"]
        show_cols = [c for c in t_cols if c in df_trades.columns]
        st.dataframe(df_trades[show_cols], use_container_width=True)

        # Summary Metrics
        st.markdown("#### Summary Analytics")
        tot_closed = len(trades)
        tot_net = sum(t["net_pnl"] for t in trades)
        tot_costs = sum(t["total_costs"] for t in trades)
        tc1, tc2, tc3 = st.columns(3)
        tc1.metric("Total Closed Trades", tot_closed)
        tc2.metric("Cumulative Net P&L", f"₹{tot_net:,.2f}", delta=f"{tot_net:+.2f}")
        tc3.metric("Total Transaction Costs (ESTIMATED_NSE_v2)", f"₹{tot_costs:,.2f}")

# -----------------------------------------------------------------------------
# TAB 7: STRATEGY PERFORMANCE ANALYTICS
# -----------------------------------------------------------------------------
with tabs[6]:
    st.subheader("📈 Institutional-Grade Strategy Performance Analytics")
    st.caption("Win rates, profit factors, mathematical expectancy, Sharpe/Sortino ratios, and sample size disclosures.")

    perf_strat_id = st.selectbox(
        "Select Strategy for Performance Analysis",
        options=[s["strategy_id"] for s in active_strats] if active_strats else ["MOMENTUM_CPR_BREAKOUT"],
    )

    if perf_strat_id:
        perf = api_client.get_strategy_performance(perf_strat_id)
        if perf:
            if not perf.get("is_sample_sufficient"):
                st.warning(f"⚠️ {perf.get('sample_warning')}")
            else:
                st.success("✅ Statistical sample size verified (N >= 15).")

            r1, r2, r3, r4 = st.columns(4)
            r1.metric("Total Trades", perf.get("total_trades", 0))
            r2.metric("Win Rate", f"{perf.get('win_rate', 0.0):.2f}%")
            r3.metric("Profit Factor", f"{perf.get('profit_factor', 0.0):.2f}")
            r4.metric("Mathematical Expectancy", f"₹{perf.get('expectancy', 0.0):,.2f}")

            r5, r6, r7, r8 = st.columns(4)
            r5.metric("Gross Profit", f"₹{perf.get('gross_profit', 0.0):,.2f}")
            r6.metric("Gross Loss", f"₹{perf.get('gross_loss', 0.0):,.2f}")
            r7.metric("Net P&L", f"₹{perf.get('net_pnl', 0.0):,.2f}")
            r8.metric("Total Costs Deducted", f"₹{perf.get('total_costs', 0.0):,.2f}")

            r9, r10, r11, r12 = st.columns(4)
            r9.metric("Sharpe Ratio (Annualized)", f"{perf.get('sharpe_ratio', 0.0):.2f}")
            r10.metric("Sortino Ratio (Annualized)", f"{perf.get('sortino_ratio', 0.0):.2f}")
            r11.metric("Max Drawdown", f"₹{perf.get('max_drawdown', 0.0):,.2f} ({perf.get('max_drawdown_pct', 0.0):.2f}%)")
            r12.metric("Avg Holding Time", f"{perf.get('avg_holding_time_minutes', 0.0):.1f} mins")

            # Market Regime Breakdown
            st.markdown("### Market Regime Breakdown")
            regimes = perf.get("regime_breakdown", {})
            if regimes:
                st.json(regimes)
            else:
                st.caption("No regime data available yet.")

# -----------------------------------------------------------------------------
# TAB 8: STRATEGY COMPARISON MATRIX
# -----------------------------------------------------------------------------
with tabs[7]:
    st.subheader("⚖️ Strategy Benchmarking & Comparison")
    st.caption("Contrasts multiple strategies side-by-side under identical market conditions and ESTIMATED_NSE_v2 costs.")

    compare_strat_ids = st.multiselect(
        "Select Strategies to Compare",
        options=[s["strategy_id"] for s in active_strats] if active_strats else ["MOMENTUM_CPR_BREAKOUT", "MEAN_REVERSION_WALL_FADE", "VWAP_TREND_PULLBACK"],
        default=[s["strategy_id"] for s in active_strats[:3]] if active_strats else ["MOMENTUM_CPR_BREAKOUT"],
    )

    if st.button("Run Comparison") and compare_strat_ids:
        comp_res = api_client.compare_strategies(compare_strat_ids)
        if comp_res:
            st.info(f"ℹ️ {comp_res.get('disclaimer')}")

            b1, b2, b3 = st.columns(3)
            b1.metric("Best by Net P&L", comp_res.get("best_by_net_pnl") or "N/A")
            b2.metric("Best by Sharpe Ratio", comp_res.get("best_by_sharpe") or "N/A")
            b3.metric("Best by Win Rate", comp_res.get("best_by_win_rate") or "N/A")

            strat_data = []
            for s_perf in comp_res.get("strategies", []):
                strat_data.append({
                    "Strategy": s_perf["strategy_id"],
                    "Trades": s_perf["total_trades"],
                    "Win Rate %": s_perf["win_rate"],
                    "Profit Factor": s_perf["profit_factor"],
                    "Net P&L (₹)": s_perf["net_pnl"],
                    "Max Drawdown (₹)": s_perf["max_drawdown"],
                    "Sharpe Ratio": s_perf["sharpe_ratio"],
                    "Sample Sufficient": "✅ YES" if s_perf["is_sample_sufficient"] else "⚠️ NO",
                })
            st.dataframe(pd.DataFrame(strat_data), use_container_width=True)

# -----------------------------------------------------------------------------
# TAB 9: CONFIGURATION & DISCLOSURES
# -----------------------------------------------------------------------------
with tabs[8]:
    st.subheader("⚙️ Paper Trading Simulation Parameters & Cost Model Disclosures")
    st.markdown("""
    ### Realistic Execution Friction Parameters
    - **Tick Size**: 0.05 NSE standard tick alignment (all prices rounded to nearest multiple).
    - **Half-Spread Model**: 1.5 basis points (0.015%) added to BUY orders and subtracted from SELL orders.
    - **Adverse Slippage Model**: 2.0 basis points (0.02%) modeled market impact friction.
    - **Lot Size Multiples**: Enforced strictly per instrument (NIFTY: 25, BANKNIFTY: 15, Stocks: 1).
    - **Freeze Quantity**: Enforced per exchange limit (NIFTY: 1,800, BANKNIFTY: 900).
    - **Data Health Safety Gate**: Orders automatically rejected if market feed is disconnected or candle data is stale.

    ### Statutory & Regulatory Cost Model: `ESTIMATED_NSE_v2`
    | Cost Item | Statutory Rate | Tax Base |
    | :--- | :--- | :--- |
    | **STT (Securities Transaction Tax)** | 0.025% (Equity Intraday) / 0.02% (Futures) / 0.1% (Options) | Turn / Turnover |
    | **Exchange Transaction Charges** | 0.00297% (NSE Equity) / 0.00173% (Futures) / 0.03503% (Options) | Total Turnover |
    | **SEBI Turnover Fee** | ₹10 / Crore (0.0001%) | Total Turnover |
    | **Stamp Duty** | 0.003% (Buy turn only) | Buy Turnover |
    | **Brokerage** | Flat ₹20 or 0.05% per executed order leg | Per executed turn |
    | **GST (Goods & Services Tax)** | 18.0% | Brokerage + Exchange Charges + SEBI Fees |
    """)
