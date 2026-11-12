"""
Streamlit Page: Options Analytics Engine & Derivative Intelligence Cockpit.
Provides real-time normalized option chain, Black-Scholes Greeks, Open Interest
buildup analysis, Put-Call Ratio (PCR), Max Pain settlement projections, and IV skew curves.
"""

from typing import List, Dict, Any, Optional
import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime

from frontend.streamlit.config import APP_TITLE
from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_header

st.set_page_config(
    page_title=f"{APP_TITLE} — Options Analytics",
    page_icon="🎯",
    layout="wide",
)

render_header("Options Analytics Engine & Derivative Intelligence")

if not api_client.check_connection():
    st.error("🚨 Backend service is offline. Please start FastAPI.")
    st.stop()

# MANDATORY SIMULATION BANNER & CONTRACT NOTICE
settlement_type = chain_data.get("settlement_type", "CASH_SETTLED") if 'chain_data' in locals() and chain_data else "CASH_SETTLED"
st.markdown(
    """
    <div style="background-color: #3b2e04; border: 2px solid #ffc107; color: #ffeb85; padding: 12px 18px; border-radius: 6px; margin-bottom: 12px; font-weight: bold; font-size: 1.05em; display: flex; align-items: center; justify-content: space-between;">
        <span>⚠️ SIMULATED OPTIONS DATA — NOT REAL MARKET DATA</span>
        <span style="font-size: 0.8em; font-weight: normal; background-color: #664d03; padding: 4px 10px; border-radius: 4px;">TESTING & DERIVATIVE SIMULATION</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# Supported Underlyings Map
UNDERLYINGS_MAP = {
    "NIFTY 50 (Index)": "NSE_INDEX|Nifty 50",
    "BANK NIFTY (Index)": "NSE_INDEX|Nifty Bank",
    "RELIANCE (Stock)": "NSE_EQ|INE002A01018",
    "TCS (Stock)": "NSE_EQ|INE467B01029",
}

# --- Sidebar Controls ---
with st.sidebar:
    st.header("🎯 Derivative Controls")
    selected_name = st.selectbox("Underlying Asset", list(UNDERLYINGS_MAP.keys()), index=0)
    selected_key = UNDERLYINGS_MAP[selected_name]

    # Query upcoming expiries
    exp_res = api_client.get_option_expiry_analysis(selected_key)
    available_expiries = []
    if exp_res and "expiries" in exp_res:
        for item in exp_res["expiries"]:
            available_expiries.append(item["expiry"][:10])

    if not available_expiries:
        # Fallback default
        available_expiries = [datetime.now().strftime("%Y-%m-%d")]

    selected_expiry = st.selectbox("Expiry Date", available_expiries, index=0)

    st.markdown("---")
    st.subheader("⚙️ Display Options")
    show_greeks_in_chain = st.checkbox("Show Greeks in Chain", value=True)
    show_buildup_tags = st.checkbox("Highlight Buildup", value=True)
    filter_strikes_range = st.slider("Strikes Around ATM", min_value=5, max_value=25, value=12, step=1)

    st.markdown("---")
    if st.button("🔄 Refresh Data", use_container_width=True):
        st.rerun()

# --- Fetch Data from Backend ---
with st.spinner("Computing Option Chain, Greeks & Open Interest Analytics..."):
    chain_data = api_client.get_option_chain(underlying_key=selected_key, expiry=selected_expiry)
    pcr_data = api_client.get_option_pcr(underlying_key=selected_key, expiry=selected_expiry)
    max_pain_data = api_client.get_option_max_pain(underlying_key=selected_key, expiry=selected_expiry)
    oi_data = api_client.get_option_oi_analysis(underlying_key=selected_key, expiry=selected_expiry)
    iv_data = api_client.get_option_iv_analysis(underlying_key=selected_key, expiry=selected_expiry)

if not chain_data or "chain" not in chain_data:
    st.error(f"Failed to load options chain for {selected_name}.")
    st.stop()

spot_price = chain_data.get("underlying_price", 0.0)
atm_strike = chain_data.get("atm_strike", 0.0)
max_pain = chain_data.get("max_pain", 0.0)
pcr_oi = chain_data.get("pcr_oi", 1.0)
pcr_vol = chain_data.get("pcr_volume", 1.0)
days_to_exp = chain_data.get("days_to_expiry", 0.0)
call_wall = chain_data.get("call_wall_strike", 0.0)
put_wall = chain_data.get("put_wall_strike", 0.0)
lot_size = chain_data.get("lot_size", 25)
exercise_style = chain_data.get("exercise_style", "European (CE/PE)")
settlement_type = chain_data.get("settlement_type", "CASH_SETTLED")

# Contract Specification & Settlement Notice
if settlement_type == "PHYSICAL_DELIVERY":
    settlement_badge = '<span style="background-color: #5c2509; color: #ffb74d; padding: 2px 8px; border-radius: 4px; font-size: 0.8em; margin-left: 8px;">PHYSICAL SETTLEMENT ON EXPIRY</span>'
else:
    settlement_badge = '<span style="background-color: #0d3c61; color: #81d4fa; padding: 2px 8px; border-radius: 4px; font-size: 0.8em; margin-left: 8px;">CASH SETTLED</span>'

st.markdown(
    f"""
    <div style="background-color: #1a1e29; border: 1px solid #2d3748; padding: 8px 14px; border-radius: 6px; margin-bottom: 16px; font-size: 0.85em; display: flex; align-items: center; justify-content: space-between;">
        <div>
            <b>Contract Specs:</b> Lot Size: <code>{lot_size}</code> | Style: <code>{exercise_style}</code> {settlement_badge}
        </div>
        <div style="color: #a0aec0;">
            📅 Calendar: <b>NSE Tuesday Expiry</b> (holiday-shifted to preceding trading day)
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

pcr_interp = pcr_data.get("interpretation", "Neutral") if pcr_data else "Neutral"
pcr_color = "#28a745" if "Bullish" in pcr_interp else ("#dc3545" if "Bearish" in pcr_interp else "#ffc107")

# --- Top KPI Metrics Cards ---
m1, m2, m3, m4, m5, m6 = st.columns(6)

with m1:
    st.metric(
        label=f"{chain_data.get('underlying_symbol')} Spot",
        value=f"₹{spot_price:,.2f}",
        delta=f"ATM: ₹{atm_strike:,.0f}",
    )

with m2:
    pain_diff = max_pain - spot_price
    st.metric(
        label="Max Pain Strike",
        value=f"₹{max_pain:,.0f}",
        delta=f"{pain_diff:+.1f} pts vs Spot",
    )

with m3:
    st.markdown(
        f"""
        <div style="background-color: #1e222d; padding: 8px 12px; border-radius: 6px; text-align: center; border-left: 4px solid {pcr_color};">
            <span style="font-size: 0.75em; color: #848e9c;">PCR (OI / VOL)</span><br/>
            <span style="font-size: 1.25em; font-weight: bold; color: {pcr_color};">{pcr_oi:.2f}</span>
            <span style="font-size: 0.85em; color: #a0aec0;"> / {pcr_vol:.2f}</span><br/>
            <span style="font-size: 0.7em; color: #cbd5e0;">{pcr_interp}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

with m4:
    st.metric(
        label="Call Wall (Major Res)",
        value=f"₹{call_wall:,.0f}",
        delta=f"{chain_data.get('call_wall_oi', 0):,} OI",
        delta_color="inverse",
    )

with m5:
    st.metric(
        label="Put Wall (Major Sup)",
        value=f"₹{put_wall:,.0f}",
        delta=f"{chain_data.get('put_wall_oi', 0):,} OI",
    )

with m6:
    atm_iv_val = iv_data.get("atm_iv") if iv_data else 15.0
    ivp_val = iv_data.get("iv_percentile") if iv_data else None
    ivp_disp = f"IVP: {ivp_val:.0f}%" if ivp_val is not None else "IVP: N/A (<5 days)"
    st.metric(
        label="ATM Implied Vol",
        value=f"{atm_iv_val:.1f}%",
        delta=ivp_disp,
    )

st.markdown("<br/>", unsafe_allow_html=True)

# --- Navigation Tabs ---
tab_chain, tab_oi, tab_pain, tab_skew, tab_greeks, tab_expiries = st.tabs([
    "📋 Option Chain Matrix",
    "📊 Open Interest & Buildup",
    "⚡ Max Pain Settlement",
    "🌊 IV Skew & Smile",
    "📐 Option Greeks",
    "📅 Expiry Comparison",
])

# Filter strikes around ATM based on user slider
raw_chain = chain_data.get("chain", [])
atm_idx = next((i for i, r in enumerate(raw_chain) if r.get("is_atm")), len(raw_chain) // 2)
start_idx = max(0, atm_idx - filter_strikes_range)
end_idx = min(len(raw_chain), atm_idx + filter_strikes_range + 1)
filtered_chain = raw_chain[start_idx:end_idx]

# --- 1. Option Chain Matrix ---
with tab_chain:
    st.subheader(f"Option Chain: {selected_name} | Expiry: {selected_expiry} ({days_to_exp:.1f} days)")
    st.caption("Call options displayed on left, Put options on right. Highlighted row indicates At-The-Money (ATM).")

    rows = []
    for r in filtered_chain:
        c = r["call"]
        p = r["put"]
        strike = r["strike"]
        is_atm_row = r["is_atm"]

        prefix = "👉 " if is_atm_row else ""
        row_dict = {
            "C_Buildup": c["buildup"].replace("_", " "),
            "C_OI": f"{c['open_interest']:,}",
            "C_ChgOI": f"{c['change_oi']:+,}",
            "C_Vol": f"{c['volume']:,}",
            "C_IV": f"{c['iv']:.1f}%" if c.get("iv") else "-",
            "C_Delta": f"{c.get('delta', 0.0):.2f}",
            "C_LTP": f"₹{c['ltp']:,.2f}",
            "STRIKE": f"{prefix}₹{strike:,.0f}",
            "P_LTP": f"₹{p['ltp']:,.2f}",
            "P_Delta": f"{p.get('delta', 0.0):.2f}",
            "P_IV": f"{p['iv']:.1f}%" if p.get("iv") else "-",
            "P_Vol": f"{p['volume']:,}",
            "P_ChgOI": f"{p['change_oi']:+,}",
            "P_OI": f"{p['open_interest']:,}",
            "P_Buildup": p["buildup"].replace("_", " "),
        }
        rows.append(row_dict)

    df_chain = pd.DataFrame(rows)
    st.dataframe(df_chain, use_container_width=True, hide_index=True)

# --- 2. Open Interest & Buildup ---
with tab_oi:
    st.subheader("Open Interest Distribution & Strike-Wise Accumulation")

    # Dual Bar Chart: Call OI vs Put OI across strikes
    strikes_list = [r["strike"] for r in filtered_chain]
    call_ois = [r["call"]["open_interest"] for r in filtered_chain]
    put_ois = [r["put"]["open_interest"] for r in filtered_chain]
    call_chg = [r["call"]["change_oi"] for r in filtered_chain]
    put_chg = [r["put"]["change_oi"] for r in filtered_chain]

    fig_oi = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        subplot_titles=["Total Open Interest (Calls vs Puts)", "Change in Open Interest (ΔOI)"],
        vertical_spacing=0.12,
    )

    # Row 1: Total OI
    fig_oi.add_trace(
        go.Bar(x=strikes_list, y=call_ois, name="Call OI", marker_color="#ef5350"),
        row=1, col=1,
    )
    fig_oi.add_trace(
        go.Bar(x=strikes_list, y=put_ois, name="Put OI", marker_color="#26a69a"),
        row=1, col=1,
    )

    # Spot Price vertical indicator
    fig_oi.add_vline(x=spot_price, line_dash="dash", line_color="#ffd600", annotation_text=f"Spot: ₹{spot_price:,.0f}", row=1, col=1)

    # Row 2: Change in OI
    fig_oi.add_trace(
        go.Bar(x=strikes_list, y=call_chg, name="Call ΔOI", marker_color="rgba(239, 83, 80, 0.6)"),
        row=2, col=1,
    )
    fig_oi.add_trace(
        go.Bar(x=strikes_list, y=put_chg, name="Put ΔOI", marker_color="rgba(38, 166, 154, 0.6)"),
        row=2, col=1,
    )

    fig_oi.update_layout(
        height=650,
        barmode="group",
        template="plotly_dark",
        margin=dict(l=20, r=20, t=40, b=20),
        legend=dict(orientation="h", y=1.05, x=0.5, xanchor="center"),
    )
    st.plotly_chart(fig_oi, use_container_width=True)

    # Buildup Breakdown Cards
    if oi_data and "buildup_summary" in oi_data:
        st.subheader("Derivative Buildup Classification (Neutral Heuristic)")
        st.caption("Classifies strikes by joint price & Open Interest direction. Buildup patterns are heuristic indicators of positioning, not guaranteed directional signals.")
        bs = oi_data["buildup_summary"]
        b1, b2, b3, b4 = st.columns(4)
        with b1:
            st.metric("Long Buildup", f"{bs.get('LONG_BUILDUP', 0)} strikes", delta="Price ↑ & OI ↑")
        with b2:
            st.metric("Short Buildup", f"{bs.get('SHORT_BUILDUP', 0)} strikes", delta="Price ↓ & OI ↑", delta_color="inverse")
        with b3:
            st.metric("Short Covering", f"{bs.get('SHORT_COVERING', 0)} strikes", delta="Price ↑ & OI ↓")
        with b4:
            st.metric("Long Unwinding", f"{bs.get('LONG_UNWINDING', 0)} strikes", delta="Price ↓ & OI ↓", delta_color="inverse")

# --- 3. Max Pain Settlement ---
with tab_pain:
    st.subheader("Max Pain Theory & Settlement Loss Distribution")
    st.info(
        f"""
        **Theoretical Intrinsic Payout Model**: Max Pain calculates aggregate intrinsic cash payout across hypothetical 
        settlement strikes based on open interest ($Q = \\text{{OI}} \\times {lot_size}$). 
        It is a theoretical positioning model indicating where aggregate option intrinsic value is minimized, **not a guaranteed price target or market forecast**.
        """
    )

    if max_pain_data and "payout_table" in max_pain_data:
        pt = max_pain_data["payout_table"]
        df_pt = pd.DataFrame(pt)

        # Plot Max Pain Loss Curve
        fig_pain = go.Figure()
        fig_pain.add_trace(go.Scatter(
            x=df_pt["strike"], y=df_pt["call_loss"] / 1e7,
            name="Call Writer Loss (₹ Cr)",
            line=dict(color="#ef5350", width=1.5, dash="dash"),
        ))
        fig_pain.add_trace(go.Scatter(
            x=df_pt["strike"], y=df_pt["put_loss"] / 1e7,
            name="Put Writer Loss (₹ Cr)",
            line=dict(color="#26a69a", width=1.5, dash="dash"),
        ))
        fig_pain.add_trace(go.Scatter(
            x=df_pt["strike"], y=df_pt["total_loss"] / 1e7,
            name="Total Writer Loss (₹ Cr)",
            line=dict(color="#ffd600", width=3),
            fill="tozeroy",
            fillcolor="rgba(255, 214, 0, 0.08)",
        ))

        # Mark Max Pain strike
        fig_pain.add_vline(
            x=max_pain,
            line_dash="dot",
            line_color="#00e676",
            line_width=2,
            annotation_text=f"Max Pain: ₹{max_pain:,.0f}",
            annotation_position="top left",
        )
        fig_pain.add_vline(
            x=spot_price,
            line_dash="dash",
            line_color="#29b6f6",
            line_width=1.5,
            annotation_text=f"Current Spot: ₹{spot_price:,.0f}",
            annotation_position="bottom right",
        )

        fig_pain.update_layout(
            title=f"Theoretical Option Writer Aggregate Payout vs Settlement Strike ({chain_data.get('underlying_symbol')})",
            xaxis_title="Hypothetical Expiry Settlement Strike (₹)",
            yaxis_title="Aggregate Payout Loss (₹ Crores)",
            template="plotly_dark",
            height=500,
            margin=dict(l=20, r=20, t=50, b=20),
            legend=dict(orientation="h", y=1.05, x=0.5, xanchor="center"),
        )
        st.plotly_chart(fig_pain, use_container_width=True)

# --- 4. IV Skew & Smile ---
with tab_skew:
    st.subheader("Implied Volatility Smile & Volatility Skew")
    st.caption("Illustrates the volatility smirk across strikes. OTM puts typically trade at a volatility premium due to tail risk hedging.")

    if iv_data and "skew_curve" in iv_data:
        skew_df = pd.DataFrame(iv_data["skew_curve"])

        fig_skew = go.Figure()
        fig_skew.add_trace(go.Scatter(
            x=skew_df["strike"], y=skew_df["call_iv"],
            name="Call IV (%)",
            line=dict(color="#2962ff", width=2),
            mode="lines+markers",
        ))
        fig_skew.add_trace(go.Scatter(
            x=skew_df["strike"], y=skew_df["put_iv"],
            name="Put IV (%)",
            line=dict(color="#ff6d00", width=2),
            mode="lines+markers",
        ))

        fig_skew.add_vline(
            x=spot_price,
            line_dash="dash",
            line_color="#ffd600",
            annotation_text=f"Spot: ₹{spot_price:,.0f}",
        )

        fig_skew.update_layout(
            xaxis_title="Strike Price (₹)",
            yaxis_title="Implied Volatility (%)",
            template="plotly_dark",
            height=480,
            margin=dict(l=20, r=20, t=30, b=20),
            legend=dict(orientation="h", y=1.05, x=0.5, xanchor="center"),
        )
        st.plotly_chart(fig_skew, use_container_width=True)

        col_sk1, col_sk2 = st.columns(2)
        with col_sk1:
            st.markdown(f"- **ATM Implied Volatility:** `{atm_iv_val:.2f}%`")
            st.markdown(f"- **25-Delta Put-Call Skew:** `{iv_data.get('iv_skew'):+.2f}%`")
        with col_sk2:
            st.markdown(f"- **Pricing Model:** `Black-Scholes-Merton (European)`")
            st.markdown(f"- **Risk-Free Rate Proxy:** `7.00% (G-Sec 91D)`")

# --- 5. Option Greeks ---
with tab_greeks:
    st.subheader("First-Order & Second-Order Option Greeks")
    st.caption("Delta, Gamma, Theta (per calendar day), Vega (per 1% IV change), and Rho (per 1% interest rate change).")

    greek_rows = []
    for r in filtered_chain:
        c = r["call"]
        p = r["put"]
        greek_rows.append({
            "Strike": f"₹{r['strike']:,.0f}",
            "Type": "ATM" if r["is_atm"] else ("ITM" if r["strike"] < spot_price else "OTM"),
            "CE Delta": f"{c.get('delta', 0.0):.4f}",
            "PE Delta": f"{p.get('delta', 0.0):.4f}",
            "Gamma (Γ)": f"{c.get('gamma', 0.0):.6f}",
            "CE Theta (₹/day)": f"₹{c.get('theta', 0.0):.2f}",
            "PE Theta (₹/day)": f"₹{p.get('theta', 0.0):.2f}",
            "Vega (₹/1% IV)": f"₹{c.get('vega', 0.0):.2f}",
            "CE Rho": f"{c.get('rho', 0.0):.4f}",
            "PE Rho": f"{p.get('rho', 0.0):.4f}",
        })
    st.dataframe(pd.DataFrame(greek_rows), use_container_width=True, hide_index=True)

# --- 6. Expiry Comparison ---
with tab_expiries:
    st.subheader("Multi-Expiry Derivative Comparison")
    st.caption("Overview of upcoming weekly and monthly options series for structural liquidity & sentiment comparison.")

    if exp_res and "expiries" in exp_res:
        exp_table = []
        for e in exp_res["expiries"]:
            exp_table.append({
                "Expiry Date": e["expiry"][:10],
                "Days to Expiry": f"{e['days_to_expiry']:.1f} days",
                "Total Call OI": f"{e['total_call_oi']:,}",
                "Total Put OI": f"{e['total_put_oi']:,}",
                "PCR (OI)": f"{e['pcr_oi']:.2f}",
                "Max Pain": f"₹{e['max_pain']:,.0f}",
                "ATM IV": f"{e['atm_iv']:.1f}%",
            })
        st.dataframe(pd.DataFrame(exp_table), use_container_width=True, hide_index=True)
