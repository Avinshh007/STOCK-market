"""
Streamlit Page: Global Market Context & Institutional Flow (FII/DII) Cockpit.
Provides multi-asset international indices, commodities, currencies, volatility,
GIFT Nifty licensing status, EOD institutional flow analysis, and explainable global cues.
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
    page_title=f"{APP_TITLE} — Global Cues & Institutional Flows",
    page_icon="🌐",
    layout="wide",
)

render_header("Global Market Context & Institutional Flow Intelligence")

if not api_client.check_connection():
    st.error("🚨 Backend service is offline. Please start FastAPI.")
    st.stop()

# --- Top Sidebar Controls ---
with st.sidebar:
    st.header("🌐 Global Cues Controls")
    if st.button("🔄 Trigger Global & Flow Sync", use_container_width=True):
        with st.spinner("Synchronizing international benchmarks and institutional flows..."):
            sync_res = api_client.sync_global_market()
            if sync_res:
                st.success(f"Synced {sync_res.get('providers_synced')} providers (+{sync_res.get('instruments_updated')} quotes, +{sync_res.get('flows_updated')} flows)")
            st.rerun()

    st.markdown("---")
    st.markdown("### 📋 Exchange & Data Licensing")
    st.info(
        "**GIFT Nifty**: Requires official NSE IX Market Data Vendor Agreement. "
        "Strictly marked `LICENSE_REQUIRED` until credentials are provided. "
        "No unauthorized scraping or paywall bypass."
    )
    st.caption("🛡️ FII/DII figures reflect official EOD exchange cash market disclosures.")
    st.caption("⚖️ Global cues offer explainable heuristic synthesis; not trading guarantees.")

# --- Mandatory Simulated & Provenance Banner ---
st.markdown(
    """
    <div style="background-color: #1a233a; border-left: 5px solid #3b82f6; padding: 12px 18px; border-radius: 6px; margin-bottom: 16px; color: #e2e8f0;">
        <div style="display: flex; justify-content: space-between; align-items: center;">
            <span style="font-weight: 600; font-size: 1.05em;">🌐 MULTI-ASSET GLOBAL CONTEXT & INSTITUTIONAL FLOW COCKPIT</span>
            <span style="background-color: #1e3a8a; color: #93c5fd; padding: 3px 10px; border-radius: 4px; font-size: 0.8em; font-weight: bold;">PHASE 6 ENGINE</span>
        </div>
        <div style="font-size: 0.88em; color: #94a3b8; margin-top: 4px;">
            Synthesizes US equities, crude oil, USD/INR, India VIX, and FII/DII cash market dynamics into an explainable external risk environment for Indian equities.
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Fetch Data from Backend ---
with st.spinner("Fetching global market summary, institutional flows & cue assessment..."):
    global_status = api_client.get_global_status()
    market_summary = api_client.get_global_summary()
    flow_summary = api_client.get_flow_summary()
    latest_flow = api_client.get_latest_flow()
    flow_history = api_client.get_flow_history(page=1, page_size=25)
    cues_data = api_client.get_global_cues()
    sync_logs = api_client.get_global_sync_logs(page=1, page_size=10)

# --- Render 4 Main Tabs ---
tab1, tab2, tab3, tab4 = st.tabs([
    "📊 Global Market Overview",
    "🏛️ Institutional Flows (FII/DII)",
    "🧭 Global Risk Monitor & Cues",
    "🔌 Data Providers & Telemetry",
])

# ==============================================================================
# TAB 1: GLOBAL MARKET OVERVIEW
# ==============================================================================
with tab1:
    st.subheader("International Benchmark Asset Classes")

    if not market_summary:
        st.warning("⚠️ No global market summary data available. Click 'Trigger Global & Flow Sync' in the sidebar.")
    else:
        # A. US Equity Indices
        st.markdown("#### 🇺🇸 US Equity Benchmarks")
        us_cols = st.columns(3)
        for idx, item in enumerate(market_summary.get("us_indices", [])):
            with us_cols[idx % 3]:
                sym = item.get("symbol")
                name = item.get("display_name")
                price = item.get("price")
                chg = item.get("change")
                pct = item.get("change_pct")
                is_sim = item.get("is_simulated", False)
                status_lbl = item.get("status_label", "UNKNOWN")

                delta_str = f"{chg:+.2f} ({pct:+.2f}%)" if chg is not None and pct is not None else None
                price_str = f"${price:,.2f}" if price is not None else "N/A"

                st.metric(label=f"{name} ({sym})", value=price_str, delta=delta_str)
                badge_color = "#3b82f6" if not is_sim else "#f59e0b"
                provenance = "REAL FEED" if not is_sim else "SIMULATED TEST"
                st.caption(f"Status: `{status_lbl}` | Source: `{item.get('data_source', 'N/A')}` | `{provenance}`")

        st.markdown("---")

        # B. Commodities & Currencies
        c1, c2 = st.columns(2)

        with c1:
            st.markdown("#### 🛢️ Global Commodities (Indian Transmission)")
            comm_items = market_summary.get("commodities", [])
            comm_cols = st.columns(len(comm_items) if comm_items else 1)
            for idx, item in enumerate(comm_items):
                with comm_cols[idx % len(comm_items)]:
                    sym = item.get("symbol")
                    price = item.get("price")
                    chg = item.get("change")
                    pct = item.get("change_pct")
                    unit = "$/bbl" if "Crude" in item.get("display_name", "") else "$/oz"
                    price_str = f"${price:,.2f} {unit}" if price is not None else "N/A"
                    delta_str = f"{chg:+.2f} ({pct:+.2f}%)" if chg is not None and pct is not None else None
                    st.metric(label=item.get("display_name", sym), value=price_str, delta=delta_str, delta_color="inverse" if "Crude" in item.get("display_name", "") else "normal")
            st.caption("ℹ️ *Note for India*: Crude oil is an inverse indicator (rising crude = fiscal & rupee headwind).")

        with c2:
            st.markdown("#### 💱 Currency & Volatility")
            curr_items = market_summary.get("currencies", [])
            vol_items = market_summary.get("volatility", [])
            other_items = curr_items + vol_items
            other_cols = st.columns(len(other_items) if other_items else 1)
            for idx, item in enumerate(other_items):
                with other_cols[idx % len(other_items)]:
                    sym = item.get("symbol")
                    price = item.get("price")
                    chg = item.get("change")
                    pct = item.get("change_pct")
                    prefix = "₹" if sym == "USDINR" else ""
                    price_str = f"{prefix}{price:.2f}" if price is not None else "N/A"
                    delta_str = f"{chg:+.2f} ({pct:+.2f}%)" if chg is not None and pct is not None else None
                    st.metric(label=item.get("display_name", sym), value=price_str, delta=delta_str, delta_color="inverse")
            st.caption("ℹ️ Higher USD/INR (> ₹84.50) and elevated India VIX (> 17.5) indicate capital risk & high hedging cost.")

        st.markdown("---")

        # C. GIFT Nifty Early Indicator
        st.markdown("#### 🇮🇳 GIFT Nifty Early Indicator")
        gift = market_summary.get("gift_nifty")
        if gift:
            g_cols = st.columns([1, 2])
            with g_cols[0]:
                st.metric(
                    label="GIFT Nifty 50 Futures",
                    value=f"{gift.get('price'):,.1f}" if gift.get("price") else "Unlicensed",
                    delta=f"{gift.get('change'):+.1f} ({gift.get('change_pct'):+.2f}%)" if gift.get("change") else None,
                )
            with g_cols[1]:
                st.warning(
                    "🔒 **NSE IX Market Data Licensing Required**\n\n"
                    "GIFT Nifty trades on the NSE International Exchange at GIFT City, Gandhinagar. "
                    "Accessing real-time feed requires a commercial Market Data Vendor Distributor Agreement. "
                    "The system adheres strictly to exchange intellectual property rules; unlicensed scraping is blocked."
                )

        # D. Overview Chart: Relative Daily Returns
        st.markdown("---")
        st.markdown("#### 📈 Cross-Asset 1-Day Performance Comparison")
        all_items = market_summary.get("us_indices", []) + market_summary.get("commodities", []) + market_summary.get("currencies", []) + market_summary.get("volatility", [])
        if all_items:
            chart_data = []
            for it in all_items:
                if it.get("change_pct") is not None:
                    chart_data.append({
                        "Asset": it.get("display_name"),
                        "Change %": it.get("change_pct"),
                        "Category": it.get("category"),
                    })
            df_chart = pd.DataFrame(chart_data)
            fig_perf = go.Figure(
                data=[
                    go.Bar(
                        x=df_chart["Asset"],
                        y=df_chart["Change %"],
                        marker_color=["#22c55e" if val >= 0 else "#ef4444" for val in df_chart["Change %"]],
                        text=[f"{v:+.2f}%" for v in df_chart["Change %"]],
                        textposition="auto",
                    )
                ]
            )
            fig_perf.update_layout(
                title="1-Day Asset Class Returns (%)",
                xaxis_title="Benchmark",
                yaxis_title="Change %",
                template="plotly_dark",
                height=350,
                margin=dict(l=40, r=40, t=40, b=40),
            )
            st.plotly_chart(fig_perf, use_container_width=True)


# ==============================================================================
# TAB 2: INSTITUTIONAL FLOWS (FII / DII)
# ==============================================================================
with tab2:
    st.subheader("Institutional Investment Activity (NSE Cash Segment)")

    if not flow_summary or not latest_flow:
        st.warning("⚠️ No institutional flow data available. Click 'Trigger Global & Flow Sync' in the sidebar.")
    else:
        # Latest Trading Session Cards
        latest_date = flow_summary.get("latest_trading_date", "N/A")
        st.markdown(f"#### 📅 Latest Session Summary: `{latest_date}` (EOD Official Cash Figures)")

        f_cols = st.columns(4)
        with f_cols[0]:
            fii_net = flow_summary.get("latest_fii_net", 0.0)
            st.metric(
                label="FII / FPI Net Flow",
                value=f"₹{fii_net:+,.1f} Cr",
                delta=f"{'NET BUY' if fii_net >= 0 else 'NET SELL'}",
                delta_color="normal" if fii_net >= 0 else "inverse",
            )
        with f_cols[1]:
            dii_net = flow_summary.get("latest_dii_net", 0.0)
            st.metric(
                label="DII Net Flow",
                value=f"₹{dii_net:+,.1f} Cr",
                delta=f"{'NET BUY' if dii_net >= 0 else 'NET SELL'}",
                delta_color="normal" if dii_net >= 0 else "inverse",
            )
        with f_cols[2]:
            comb_net = flow_summary.get("latest_combined_net", 0.0)
            st.metric(
                label="Combined Institutional Net",
                value=f"₹{comb_net:+,.1f} Cr",
                delta=f"{'NET INFLOW' if comb_net >= 0 else 'NET OUTFLOW'}",
                delta_color="normal" if comb_net >= 0 else "inverse",
            )
        with f_cols[3]:
            st.metric(
                label="Institutional Trend",
                value=flow_summary.get("fii_trend", "NEUTRAL"),
                delta=flow_summary.get("dii_trend", "NEUTRAL"),
            )

        # Multi-Day Cumulative Tracking
        st.markdown("---")
        st.markdown("#### ⏳ Multi-Day Cumulative Cash Flow Tracking (₹ Crores)")
        cum_cols = st.columns(3)
        with cum_cols[0]:
            st.markdown("**5-Day Cumulative**")
            st.write(f"• FII Net: **₹{flow_summary.get('cum_5d_fii_net', 0.0):+,.1f} Cr**")
            st.write(f"• DII Net: **₹{flow_summary.get('cum_5d_dii_net', 0.0):+,.1f} Cr**")
            st.write(f"• Combined: **₹{flow_summary.get('cum_5d_combined_net', 0.0):+,.1f} Cr**")
        with cum_cols[1]:
            st.markdown("**10-Day Cumulative**")
            st.write(f"• FII Net: **₹{flow_summary.get('cum_10d_fii_net', 0.0):+,.1f} Cr**")
            st.write(f"• DII Net: **₹{flow_summary.get('cum_10d_dii_net', 0.0):+,.1f} Cr**")
            st.write(f"• Combined: **₹{flow_summary.get('cum_10d_combined_net', 0.0):+,.1f} Cr**")
        with cum_cols[2]:
            st.markdown("**20-Day Cumulative**")
            st.write(f"• FII Net: **₹{flow_summary.get('cum_20d_fii_net', 0.0):+,.1f} Cr**")
            st.write(f"• DII Net: **₹{flow_summary.get('cum_20d_dii_net', 0.0):+,.1f} Cr**")
            st.write(f"• Combined: **₹{flow_summary.get('cum_20d_combined_net', 0.0):+,.1f} Cr**")

        # Flow Divergence / Absorption Analysis Box
        divergence_text = flow_summary.get("flow_divergence", "Balanced")
        st.info(f"🔎 **Institutional Flow Divergence Analysis**: {divergence_text}")

        # Historical Trend Chart
        if flow_history and "flows" in flow_history and flow_history["flows"]:
            st.markdown("---")
            st.markdown("#### 📊 Historical Daily FII vs DII Net Cash Flows")
            flow_df = pd.DataFrame(flow_history["flows"])
            flow_df["trading_date"] = pd.to_datetime(flow_df["trading_date"])
            flow_df = flow_df.sort_values("trading_date")

            fig_flows = go.Figure()
            fig_flows.add_trace(
                go.Bar(
                    x=flow_df["trading_date"].dt.strftime("%d-%b"),
                    y=flow_df["fii_net_value"],
                    name="FII Net",
                    marker_color=["#ef4444" if val < 0 else "#22c55e" for val in flow_df["fii_net_value"]],
                )
            )
            fig_flows.add_trace(
                go.Bar(
                    x=flow_df["trading_date"].dt.strftime("%d-%b"),
                    y=flow_df["dii_net_value"],
                    name="DII Net",
                    marker_color=["#3b82f6" if val >= 0 else "#f97316" for val in flow_df["dii_net_value"]],
                )
            )
            fig_flows.add_trace(
                go.Scatter(
                    x=flow_df["trading_date"].dt.strftime("%d-%b"),
                    y=flow_df["combined_net_value"],
                    name="Combined Net Flow",
                    line=dict(color="#fbbf24", width=3, dash="dot"),
                )
            )
            fig_flows.update_layout(
                title="Daily FII & DII Cash Net Flows (₹ Crores)",
                barmode="group",
                xaxis_title="Session Date",
                yaxis_title="₹ Crores",
                template="plotly_dark",
                height=420,
                legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
                margin=dict(l=40, r=40, t=50, b=40),
            )
            st.plotly_chart(fig_flows, use_container_width=True)

            # Tabular breakdown
            with st.expander("📋 View Daily Flow Records Table"):
                display_cols = [
                    "trading_date",
                    "fii_buy_value",
                    "fii_sell_value",
                    "fii_net_value",
                    "dii_buy_value",
                    "dii_sell_value",
                    "dii_net_value",
                    "combined_net_value",
                    "market_segment",
                    "source_name",
                    "is_simulated",
                ]
                st.dataframe(flow_df[display_cols], use_container_width=True)


# ==============================================================================
# TAB 3: GLOBAL RISK MONITOR & CUES
# ==============================================================================
with tab3:
    st.subheader("Multi-Factor Global Risk Environment & Directional Bias")

    if not cues_data:
        st.warning("⚠️ Global cue synthesis unavailable. Please ensure snapshots are loaded.")
    else:
        # High-level Risk Environment & Bias Cards
        risk_env = cues_data.get("risk_environment", "MIXED")
        ext_bias = cues_data.get("external_bias", "MIXED")
        conf_score = cues_data.get("confidence_score", 0.5)

        env_color = "#22c55e" if risk_env == "RISK_ON" else ("#ef4444" if risk_env == "RISK_OFF" else "#f59e0b")
        bias_color = "#22c55e" if ext_bias == "POSITIVE" else ("#ef4444" if ext_bias == "NEGATIVE" else "#f59e0b")

        kpi_cols = st.columns(3)
        with kpi_cols[0]:
            st.markdown(
                f"""
                <div style="background-color: #1e293b; padding: 16px; border-radius: 8px; border-left: 6px solid {env_color};">
                    <div style="font-size: 0.85em; color: #94a3b8; text-transform: uppercase;">Global Risk Environment</div>
                    <div style="font-size: 1.8em; font-weight: bold; color: {env_color}; margin-top: 4px;">{risk_env}</div>
                    <div style="font-size: 0.8em; color: #cbd5e1; margin-top: 4px;">Multi-asset risk appetite synthesis</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with kpi_cols[1]:
            st.markdown(
                f"""
                <div style="background-color: #1e293b; padding: 16px; border-radius: 8px; border-left: 6px solid {bias_color};">
                    <div style="font-size: 0.85em; color: #94a3b8; text-transform: uppercase;">Indian Market External Bias</div>
                    <div style="font-size: 1.8em; font-weight: bold; color: {bias_color}; margin-top: 4px;">{ext_bias}</div>
                    <div style="font-size: 0.8em; color: #cbd5e1; margin-top: 4px;">Overnight handover & external tailwind</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        with kpi_cols[2]:
            st.markdown(
                f"""
                <div style="background-color: #1e293b; padding: 16px; border-radius: 8px; border-left: 6px solid #38bdf8;">
                    <div style="font-size: 0.85em; color: #94a3b8; text-transform: uppercase;">Heuristic Conviction Score</div>
                    <div style="font-size: 1.8em; font-weight: bold; color: #38bdf8; margin-top: 4px;">{conf_score * 100:.0f}%</div>
                    <div style="font-size: 0.8em; color: #cbd5e1; margin-top: 4px;">Cross-driver alignment level (not probability)</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.caption("ℹ️ *Conviction note*: Reflects heuristic agreement across multi-asset drivers. It does not express an empirical market probability or buy/sell execution command.")

        # Supporting vs Conflicting Observations Accordions
        st.markdown("---")
        obs_c1, obs_c2 = st.columns(2)

        with obs_c1:
            st.markdown("#### ✅ Supporting Drivers & Tailwinds")
            supporting = cues_data.get("supporting_observations", [])
            if supporting:
                for item in supporting:
                    st.success(f"• {item}")
            else:
                st.info("No strongly positive external drivers identified.")

        with obs_c2:
            st.markdown("#### ⚠️ Conflicting Evidence & Friction")
            conflicting = cues_data.get("conflicting_observations", [])
            if conflicting:
                for item in conflicting:
                    st.warning(f"• {item}")
            else:
                st.info("No significant conflicting headwinds detected.")

        # Asset Class Component Biases
        st.markdown("---")
        st.markdown("#### 🧩 Asset-by-Asset Driver Classification")
        asset_biases = cues_data.get("asset_biases", {})
        if asset_biases:
            bias_items = []
            for k, v in asset_biases.items():
                bias_items.append({"Asset Class / Factor": k.replace("_", " ").title(), "Directional Bias for India": v})
            st.table(pd.DataFrame(bias_items))

        # Stale Warnings
        stale_warnings = cues_data.get("stale_warnings", [])
        if stale_warnings:
            st.markdown("---")
            st.markdown("#### ⏳ Freshness & Operational Notices")
            for w in stale_warnings:
                st.warning(f"🔔 {w}")


# ==============================================================================
# TAB 4: DATA PROVIDERS & TELEMETRY
# ==============================================================================
with tab4:
    st.subheader("Subsystem Health & Provider Telemetry Audit")

    if not global_status:
        st.warning("⚠️ Telemetry data unavailable.")
    else:
        st.markdown("#### 📦 Module Operational Status")
        m_cols = st.columns(4)
        with m_cols[0]:
            st.metric(
                label="Module 10: Global Cues",
                value=global_status.get("module_10_status", "ready").upper(),
                delta="OPERATIONAL",
                delta_color="normal",
            )
        with m_cols[1]:
            st.metric(
                label="Module 11: FII/DII Analysis",
                value=global_status.get("module_11_status", "ready").upper(),
                delta="OPERATIONAL",
                delta_color="normal",
            )
        with m_cols[2]:
            st.metric(
                label="Tracked Global Assets",
                value=global_status.get("total_instruments", 9),
            )
        with m_cols[3]:
            st.metric(
                label="Overall Freshness",
                value=global_status.get("freshness_verdict", "FRESH"),
                delta="VERIFIED",
                delta_color="normal",
            )

        st.markdown("---")
        st.markdown("#### 🛰️ Active Providers & Exchange Agreements")
        provider_data = [
            {
                "Provider": "YAHOO_FINANCE_GLOBAL",
                "Coverage": "US Indices (S&P 500, Nasdaq, Dow), Commodities (Brent, WTI, Gold), USD/INR",
                "Access Mode": "Permitted Public Query",
                "Licensing": "Free / Public",
                "Status": "OPERATIONAL",
            },
            {
                "Provider": "GIFT_NIFTY_PROVIDER",
                "Coverage": "GIFT Nifty 50 Index Futures",
                "Access Mode": "Authorized Vendor Distributor API",
                "Licensing": "LICENSE_REQUIRED (NSE IX Agreement)",
                "Status": "LICENSE_REQUIRED",
            },
            {
                "Provider": "NSE_OFFICIAL_FLOWS",
                "Coverage": "FII / DII Daily Cash Market Turnover & Net Inflow/Outflow",
                "Access Mode": "Official EOD Disclosures",
                "Licensing": "Official Exchange Data",
                "Status": "OPERATIONAL",
            },
            {
                "Provider": "SIMULATED_GLOBAL_FEED",
                "Coverage": "All 9 global benchmarks & 25-day institutional flow history",
                "Access Mode": "Offline Test Fixture Fallback",
                "Licensing": "Synthetic / Sandbox",
                "Status": "STANDBY / ACTIVE",
            },
        ]
        st.table(pd.DataFrame(provider_data))

        # Sync Logs Audit Table
        st.markdown("---")
        st.markdown("#### 📋 Provider Ingestion Audit Logs")
        if sync_logs and "logs" in sync_logs and sync_logs["logs"]:
            logs_df = pd.DataFrame(sync_logs["logs"])
            st.dataframe(logs_df, use_container_width=True)
        else:
            st.info("No provider sync logs recorded yet. Click 'Trigger Global & Flow Sync' to record telemetry.")
