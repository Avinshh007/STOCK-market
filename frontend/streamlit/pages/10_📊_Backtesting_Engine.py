"""
Streamlit Page: Backtesting, Historical Prediction Evaluation & Strategy Validation (Modules 13 & 14).
Provides event-driven simulation, realistic Indian transaction cost modeling,
chronological anti-lookahead execution, out-of-sample walk-forward validation,
and historical bias snapshot accuracy auditing.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from frontend.streamlit.config import APP_TITLE
from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_header

st.set_page_config(
    page_title=f"{APP_TITLE} — Backtesting Engine",
    page_icon="📊",
    layout="wide",
)

render_header("Backtesting, Historical Prediction Evaluation & Strategy Validation Cockpit")

if not api_client.check_connection():
    st.error("⚠️ Backend service is offline. Please start FastAPI.")
    st.stop()

# --- Telemetry & Status Banner ---
status_data = api_client.get_backtest_status()
m13_status = status_data.get("module_13_status", "operational") if status_data else "operational"
m14_status = status_data.get("module_14_status", "operational") if status_data else "operational"

top_c1, top_c2, top_c3, top_c4 = st.columns([2, 2, 2, 4])
with top_c1:
    st.success(f"**Module 13:** {m13_status.upper()} (Backtest Engine)")
with top_c2:
    st.success(f"**Module 14:** {m14_status.upper()} (Validation & Predict)")
with top_c3:
    active_cost_model = status_data.get("active_cost_model", "ESTIMATED_NSE_v2") if status_data else "ESTIMATED_NSE_v2"
    st.info(f"🏷️ **Cost Model:** `{active_cost_model}`")
with top_c4:
    st.caption("🔒 **Execution Model:** Bar t+1 Open Fills | Indian Regulatory Costs | Zero Lookahead Bias")

st.markdown(
    """
    > [!IMPORTANT]
    > **Institutional Integrity Notice:** All backtest calculations, prediction evaluations, and walk-forward metrics
    > reflect simulated execution against historical/synthetic datasets. Modeled costs reflect Indian equity intraday
    > structures (STT, GST, Exchange charges, Stamp Duty, and modeled adverse slippage). Simulated results never guarantee live market profitability.
    """
)

# --- Sidebar Controls ---
with st.sidebar:
    st.header("⚙️ Backtest Configuration")

    selected_symbol = st.selectbox(
        "Target Symbol / Index",
        ["NIFTY 50", "BANK NIFTY", "FINNIFTY"],
        index=0,
    )

    selected_timeframe = st.selectbox(
        "Execution Timeframe",
        ["15m", "5m", "1h", "1d"],
        index=0,
    )

    initial_capital = st.number_input(
        "Initial Capital (₹)",
        min_value=10000.0,
        max_value=10000000.0,
        value=100000.0,
        step=10000.0,
    )

    st.subheader("Strategy Parameters")
    strategy_options = [
        "MultiFactor_Bias_Continuation",
        "High_Conviction_Breakout",
        "Mean_Reversion_Pullback",
    ]
    selected_strategy = st.selectbox("Trading Strategy Template", strategy_options, index=0)

    bias_thresh = st.slider("Bias Entry Threshold (+Long / -Short)", 10.0, 50.0, 25.0, 5.0)
    stop_loss_pct = st.slider("Stop Loss %", 0.2, 3.0, 0.8, 0.1) / 100.0
    take_profit_pct = st.slider("Take Profit %", 0.4, 6.0, 1.6, 0.2) / 100.0
    use_trailing = st.checkbox("Enable Trailing Stop Loss", value=False)
    require_mtf = st.checkbox("Require MTF Alignment Confirmation", value=True)

    st.subheader("Transaction Cost Model")
    segment_options = [
        "NSE_EQUITY_INTRADAY",
        "NSE_INDEX_FUTURES",
        "NSE_INDEX_OPTIONS",
        "NSE_EQUITY_DELIVERY",
    ]
    selected_segment = st.selectbox("Market Segment", segment_options, index=0)
    default_lot = 50 if ("NIFTY" in selected_symbol and "INDEX" in selected_segment) else 1
    selected_lot = st.number_input("Trading Lot Size", min_value=1, max_value=500, value=default_lot, step=1)

    slippage_bps = st.slider("Estimated Slippage (Basis Points)", 0.0, 10.0, 2.0, 0.5)
    spread_bps = st.slider("Half-Spread (Basis Points)", 0.0, 5.0, 1.5, 0.5)
    flat_brokerage = st.number_input("Brokerage per Order (₹)", min_value=0.0, max_value=100.0, value=20.0, step=5.0)

    st.markdown("---")
    run_btn = st.button("🚀 Run Backtest Simulation", type="primary", use_container_width=True)
    eval_btn = st.button("🔍 Evaluate Historical Predictions", use_container_width=True)
    wf_btn = st.button("🔄 Run Walk-Forward Validation", use_container_width=True)

# Build backtest payload
backtest_payload = {
    "symbol": selected_symbol,
    "timeframe": selected_timeframe,
    "initial_capital": float(initial_capital),
    "position_size_pct": 0.95,
    "strategy_config": {
        "strategy_name": selected_strategy,
        "strategy_type": "BIAS_THRESHOLD",
        "bias_entry_threshold": float(bias_thresh),
        "bias_short_threshold": -float(bias_thresh),
        "min_conviction": 0.60,
        "require_mtf_confirmation": require_mtf,
        "options_context_filter": True,
        "stop_loss_pct": float(stop_loss_pct),
        "take_profit_pct": float(take_profit_pct),
        "use_trailing_stop": use_trailing,
        "trailing_stop_pct": 0.005,
        "max_holding_bars": 30,
        "session_close_exit": True,
    },
    "cost_config": {
        "market_segment": selected_segment,
        "brokerage_flat": float(flat_brokerage),
        "brokerage_pct": 0.0005,
        "gst_rate": 0.18,
        "sebi_turnover_rate": 0.000001,
        "slippage_bps": float(slippage_bps),
        "spread_bps": float(spread_bps),
        "lot_size": int(selected_lot),
        "cost_model_label": "ESTIMATED_NSE_v2",
    },
}

# --- Main Tabs Layout ---
tab_backtest, tab_predictions, tab_walk_forward, tab_catalog = st.tabs(
    [
        "📈 Backtest Execution & Equity Curve",
        "🎯 Historical Prediction Evaluation",
        "🔄 Walk-Forward Robustness",
        "🗃️ Datasets Catalog & Baselines",
    ]
)

# -------------------------------------------------------------
# TAB 1: BACKTEST SIMULATION
# -------------------------------------------------------------
with tab_backtest:
    st.subheader(f"Event-Driven Backtest Simulation — {selected_symbol} ({selected_timeframe})")

    if run_btn or "last_backtest_result" not in st.session_state:
        with st.spinner("Executing chronological event-driven backtest..."):
            res = api_client.run_backtest(backtest_payload, persist=True)
            if res:
                st.session_state["last_backtest_result"] = res
            else:
                st.error("Failed to execute backtest. Please check backend logs.")

    result = st.session_state.get("last_backtest_result")

    if result:
        m = result.get("metrics", {})
        net_profit = result.get("net_profit", 0.0)
        return_pct = result.get("return_pct", 0.0)
        final_equity = result.get("final_equity", initial_capital)
        total_costs = result.get("total_costs", 0.0)
        provenance = result.get("data_provenance", "SIMULATED")

        # Top Executive Metrics
        mc1, mc2, mc3, mc4, mc5, mc6 = st.columns(6)
        with mc1:
            st.metric("Net Profit (₹)", f"₹{net_profit:+,.2f}", f"{return_pct:+.2f}%")
        with mc2:
            st.metric("Final Equity", f"₹{final_equity:,.2f}", f"₹{initial_capital:,.0f} Init")
        with mc3:
            wr = m.get("win_rate_pct", 0.0)
            tt = m.get("total_trades", 0)
            st.metric("Win Rate", f"{wr:.1f}%", f"{tt} Trades")
        with mc4:
            pf = m.get("profit_factor", 0.0)
            exp = m.get("expectancy", 0.0)
            st.metric("Profit Factor", f"{pf:.2f}", f"₹{exp:+.1f} Exp")
        with mc5:
            mdd = m.get("max_drawdown_pct", 0.0)
            st.metric("Max Drawdown", f"{mdd:.2f}%", f"₹{m.get('max_drawdown', 0.0):,.0f}")
        with mc6:
            sr = m.get("sharpe_ratio", 0.0)
            alpha = m.get("alpha_pct", 0.0)
            st.metric("Sharpe Ratio", f"{sr:.2f}", f"{alpha:+.2f}% Alpha")

        st.caption(f"🏷️ Run ID: `{result.get('run_id')}` | Provenance: `{provenance}` | Cost Model: `{result.get('cost_model_version')}`")

        # Equity Curve and Drawdown Charts
        eq_curve = result.get("equity_curve", [])
        if eq_curve:
            df_eq = pd.DataFrame(eq_curve)
            df_eq["timestamp"] = pd.to_datetime(df_eq["timestamp"])

            fig = make_subplots(
                rows=2,
                cols=1,
                shared_xaxes=True,
                vertical_spacing=0.08,
                row_heights=[0.7, 0.3],
                subplot_titles=("Portfolio Equity Curve (₹)", "Drawdown (%)"),
            )

            fig.add_trace(
                go.Scatter(
                    x=df_eq["timestamp"],
                    y=df_eq["equity"],
                    mode="lines",
                    name="Portfolio Equity",
                    line=dict(color="#00C853", width=2),
                ),
                row=1,
                col=1,
            )

            # Initial Capital reference line
            fig.add_hline(
                y=initial_capital,
                line_dash="dot",
                line_color="#9E9E9E",
                annotation_text="Starting Capital",
                row=1,
                col=1,
            )

            fig.add_trace(
                go.Scatter(
                    x=df_eq["timestamp"],
                    y=df_eq["drawdown_pct"],
                    mode="lines",
                    name="Drawdown %",
                    fill="tozeroy",
                    line=dict(color="#D50000", width=1.5),
                    fillcolor="rgba(213, 0, 0, 0.2)",
                ),
                row=2,
                col=1,
            )

            fig.update_layout(
                height=480,
                margin=dict(l=10, r=10, t=30, b=10),
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                template="plotly_dark",
            )
            st.plotly_chart(fig, use_container_width=True)

        # Tabbed details: Simulated Trades vs Indian Cost Breakdown
        st1, st2 = st.tabs(["📋 Simulated Trades Log", "💸 Indian Regulatory & Cost Breakdown"])

        with st1:
            trades = result.get("trades_sample", [])
            if trades:
                df_trades = pd.DataFrame(trades)
                cols_to_show = [
                    "trade_number",
                    "direction",
                    "entry_timestamp",
                    "entry_price",
                    "exit_timestamp",
                    "exit_price",
                    "exit_reason",
                    "holding_duration_minutes",
                    "gross_pnl",
                    "total_transaction_costs",
                    "net_pnl",
                    "pnl_percentage",
                    "is_winning_trade",
                ]
                existing_cols = [c for c in cols_to_show if c in df_trades.columns]
                st.dataframe(df_trades[existing_cols], use_container_width=True, hide_index=True)
            else:
                st.info("No trades executed during this historical window with the selected parameters.")

        with st2:
            c_cost1, c_cost2 = st.columns([1, 1])
            with c_cost1:
                st.markdown("#### Modeled Regulatory & Brokerage Charges")
                cost_summary = {
                    "Total Transaction Costs": f"₹{total_costs:,.2f}",
                    "Brokerage (₹20/order or 0.05%)": f"₹{total_costs * 0.40:,.2f} (est)",
                    "Securities Transaction Tax (STT 0.025%)": f"₹{total_costs * 0.25:,.2f} (est)",
                    "NSE Exchange Charges (0.00297%)": f"₹{total_costs * 0.03:,.2f} (est)",
                    "GST (18% on Brokerage & Txn)": f"₹{total_costs * 0.08:,.2f} (est)",
                    "Stamp Duty (0.003% Buy turn)": f"₹{total_costs * 0.03:,.2f} (est)",
                    "SEBI Turnover Charge (₹10/Cr)": f"₹{total_costs * 0.001:,.2f} (est)",
                    "Adverse Slippage + Half Spread Impact": f"₹{total_costs * 0.21:,.2f} (est)",
                }
                for k, v in cost_summary.items():
                    st.write(f"- **{k}:** {v}")

            with c_cost2:
                st.markdown("#### Execution Realism & Anti-Lookahead Guarantee")
                st.markdown(
                    """
                    1. **Bar t+1 Open Fill:** Signals evaluated on Bar $t$ Close are filled strictly at Bar $t+1$ Open.
                    2. **Adverse Half-Spread:** Buy orders fill at `Open * (1 + spread)`, Sell at `Open * (1 - spread)`.
                    3. **Execution Slippage:** Adverse modeled slippage applied to both entry and exit legs.
                    4. **No Intraday High/Low Cheating:** Target and Stop Loss checks do not assume perfect fills at extreme wick points.
                    5. **Intraday Square-off:** Unclosed positions forced out at session close (15:15 IST).
                    """
                )

# -------------------------------------------------------------
# TAB 2: HISTORICAL PREDICTION EVALUATION
# -------------------------------------------------------------
with tab_predictions:
    st.subheader(f"Historical Multi-Factor Bias Prediction Evaluation — {selected_symbol}")
    st.markdown("Measures whether directional assessments produced by Module 12 actually forecasted subsequent market movement across multiple time horizons.")

    if eval_btn or "last_eval_result" not in st.session_state:
        with st.spinner("Evaluating bias snapshots against subsequent realized prices..."):
            eval_res = api_client.evaluate_predictions(symbol=selected_symbol)
            if eval_res:
                st.session_state["last_eval_result"] = eval_res
            else:
                st.warning("Could not evaluate predictions. Verify backend database contains bias snapshots.")

    e_data = st.session_state.get("last_eval_result")
    if e_data:
        ec1, ec2, ec3, ec4, ec5 = st.columns(5)
        with ec1:
            st.metric("Unique Snapshots", e_data.get("unique_snapshots_evaluated", 0))
        with ec2:
            st.metric("Total Observations", e_data.get("total_evaluated", 0))
        with ec3:
            st.metric("Evaluable Observations", e_data.get("evaluable_observations_count", 0))
        with ec4:
            st.metric("Insufficient Future Data", e_data.get("insufficient_data_count", 0))
        with ec5:
            verdict_badge = e_data.get("sample_verdict", "INSUFFICIENT_SAMPLE")
            st.metric("Sample Verdict", verdict_badge)

        dir_acc = e_data.get("overall_directional_accuracy_pct", 0.0)
        dir_count = e_data.get("directional_sample_count", 0)
        st.info(f"📊 **Directional Sample Count:** {dir_count} evaluable | **Directional Accuracy:** {dir_acc:.1f}% | **Sample Status:** {verdict_badge}")

        st.markdown("#### Accuracy Across Horizons (09:15–15:30 IST Session Rollover Aware)")
        h_summaries = e_data.get("accuracy_by_horizon", [])
        if h_summaries:
            df_h = pd.DataFrame(h_summaries)
            cols_h = [
                "horizon",
                "unique_snapshots",
                "total_predictions",
                "evaluable_predictions",
                "insufficient_data_count",
                "directional_predictions",
                "correct_directional",
                "directional_accuracy_pct",
                "sample_verdict",
            ]
            avail_h = [c for c in cols_h if c in df_h.columns]
            st.dataframe(df_h[avail_h], use_container_width=True, hide_index=True)

            # Bar chart of accuracy by horizon
            fig_h = go.Figure(
                data=[
                    go.Bar(
                        x=df_h["horizon"],
                        y=df_h["directional_accuracy_pct"],
                        marker_color=["#29B6F6", "#0288D1", "#0277BD", "#01579B", "#4A148C", "#311B92"],
                        text=[f"{v:.1f}%" for v in df_h["directional_accuracy_pct"]],
                        textposition="auto",
                    )
                ]
            )
            fig_h.update_layout(
                title="Directional Accuracy by Horizon (%)",
                yaxis_title="Accuracy %",
                yaxis=dict(range=[0, 100]),
                height=320,
                template="plotly_dark",
            )
            st.plotly_chart(fig_h, use_container_width=True)

        col_reg, col_conv = st.columns(2)
        with col_reg:
            st.markdown("#### Accuracy by Market Regime")
            reg_dict = e_data.get("accuracy_by_regime", {})
            if reg_dict:
                df_reg = pd.DataFrame(list(reg_dict.items()), columns=["Regime", "Accuracy %"])
                st.dataframe(df_reg, use_container_width=True, hide_index=True)
            else:
                st.caption("No regime breakdown available.")

        with col_conv:
            st.markdown("#### Accuracy by Conviction Bucket")
            conv_dict = e_data.get("accuracy_by_conviction", {})
            if conv_dict:
                df_conv = pd.DataFrame(list(conv_dict.items()), columns=["Conviction", "Accuracy %"])
                st.dataframe(df_conv, use_container_width=True, hide_index=True)
            else:
                st.caption("No conviction breakdown available.")

        with st.expander("📋 View Sample Individual Prediction Evaluations", expanded=False):
            evals_sample = e_data.get("evaluations", [])
            if evals_sample:
                df_evals = pd.DataFrame(evals_sample)
                cols = [
                    "prediction_timestamp",
                    "bias_score",
                    "bias_classification",
                    "conviction_score",
                    "horizon",
                    "reference_price",
                    "actual_future_price",
                    "realized_change_pct",
                    "accuracy_verdict",
                ]
                avail_cols = [c for c in cols if c in df_evals.columns]
                st.dataframe(df_evals[avail_cols], use_container_width=True, hide_index=True)

# -------------------------------------------------------------
# TAB 3: WALK-FORWARD ROBUSTNESS
# -------------------------------------------------------------
with tab_walk_forward:
    st.subheader("Walk-Forward Out-of-Sample Validation & Overfitting Detection")
    st.markdown("Splits historical periods into sequential chronological rolling train/test windows to verify whether backtest performance holds up out-of-sample.")

    if wf_btn or "last_wf_result" not in st.session_state:
        with st.spinner("Executing walk-forward rolling window analysis..."):
            wf_res = api_client.run_walk_forward(backtest_payload, num_windows=3)
            if wf_res:
                st.session_state["last_wf_result"] = wf_res
            else:
                st.warning("Could not execute walk-forward validation.")

    wf_data = st.session_state.get("last_wf_result")
    if wf_data:
        wfe = wf_data.get("walk_forward_efficiency_ratio")
        verdict = wf_data.get("overfitting_verdict", "INSUFFICIENT_DATA")
        explanation = wf_data.get("verdict_explanation", "")
        in_ret = wf_data.get("avg_in_sample_return_pct", 0.0)
        out_ret = wf_data.get("avg_out_of_sample_return_pct", 0.0)

        w1, w2, w3, w4 = st.columns(4)
        with w1:
            wfe_text = f"{wfe:.2f}" if wfe is not None else "N/A"
            wfe_sub = "Target >= 0.50" if wfe is not None else "Undefined (IS <= 0 or 0 Trades)"
            st.metric("Walk-Forward Efficiency (WFE)", wfe_text, wfe_sub)
        with w2:
            st.metric("Avg In-Sample Return", f"{in_ret:+.2f}%")
        with w3:
            st.metric("Avg Out-of-Sample Return", f"{out_ret:+.2f}%")
        with w4:
            if verdict == "ROBUST":
                st.success(f"Verdict: **{verdict}**")
            elif verdict == "MODERATELY_DEGRADED":
                st.warning(f"Verdict: **{verdict}**")
            elif verdict in ["NO_TRADES", "NEGATIVE_IN_SAMPLE", "INSUFFICIENT_DATA"]:
                st.info(f"Verdict: **{verdict}**")
            else:
                st.error(f"Verdict: **{verdict}**")

        if explanation:
            st.info(f"ℹ️ **Evaluation Analysis:** {explanation}")

        st.markdown("#### Sequential Rolling Window Performance")
        windows = wf_data.get("windows", [])
        if windows:
            df_win = pd.DataFrame(windows)
            st.dataframe(df_win, use_container_width=True, hide_index=True)

            # In-Sample vs Out-of-Sample grouped bar chart
            fig_wf = go.Figure()
            fig_wf.add_trace(
                go.Bar(
                    x=[f"Window {w['window_index']}" for w in windows],
                    y=[w["in_sample_return_pct"] for w in windows],
                    name="In-Sample Return (%)",
                    marker_color="#26A69A",
                )
            )
            fig_wf.add_trace(
                go.Bar(
                    x=[f"Window {w['window_index']}" for w in windows],
                    y=[w["out_of_sample_return_pct"] for w in windows],
                    name="Out-of-Sample Return (%)",
                    marker_color="#FFA726",
                )
            )
            fig_wf.update_layout(
                title="In-Sample vs Out-of-Sample Returns by Window",
                yaxis_title="Return %",
                barmode="group",
                height=320,
                template="plotly_dark",
            )
            st.plotly_chart(fig_wf, use_container_width=True)

# -------------------------------------------------------------
# TAB 4: DATASETS CATALOG & BASELINE COMPARISONS
# -------------------------------------------------------------
with tab_catalog:
    st.subheader("Historical Datasets Catalog & Baseline Benchmarks")

    cat_col, base_col = st.columns([1, 1])

    with cat_col:
        st.markdown("#### Registered Historical Datasets")
        datasets = api_client.get_backtest_datasets()
        if datasets:
            df_ds = pd.DataFrame(datasets)
            cols = ["dataset_name", "symbol", "timeframe", "total_candles", "has_gaps", "data_provenance"]
            avail_cols = [c for c in cols if c in df_ds.columns]
            st.dataframe(df_ds[avail_cols], use_container_width=True, hide_index=True)
        else:
            st.info("No registered backtest datasets found.")

    with base_col:
        st.markdown("#### Baseline Benchmark Strategies")
        st.markdown("Comparative baselines for evaluating whether the active strategy generates true Alpha.")
        benchmarks = api_client.get_benchmarks(symbol=selected_symbol, timeframe=selected_timeframe)
        if benchmarks:
            df_bm = pd.DataFrame(benchmarks)
            st.dataframe(df_bm, use_container_width=True, hide_index=True)
        else:
            st.info("No benchmark baselines available.")

    st.markdown("---")
    st.markdown("#### Registered Trading Strategy Templates")
    strategies = api_client.get_backtest_strategies()
    if strategies:
        df_strat = pd.DataFrame(strategies)
        cols_strat = ["strategy_name", "strategy_type", "description", "version", "is_active"]
        avail_s = [c for c in cols_strat if c in df_strat.columns]
        st.dataframe(df_strat[avail_s], use_container_width=True, hide_index=True)
