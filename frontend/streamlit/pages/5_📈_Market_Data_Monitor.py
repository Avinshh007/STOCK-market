"""
Streamlit Page: Market Data Monitor & Simulated Live Feed Cockpit.
Displays multi-timeframe candlestick & volume charts, live price quotes,
data quality diagnostics, and simulation controls.
"""

import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from datetime import datetime, timezone

from frontend.streamlit.config import APP_TITLE
from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_header

st.set_page_config(
    page_title=f"{APP_TITLE} — Market Data Monitor",
    page_icon="📈",
    layout="wide",
)

render_header("Market Data Monitor & Live Feed Infrastructure")

if not api_client.check_connection():
    st.error("Backend service is offline. Please start FastAPI.")
    st.stop()

# MANDATORY SIMULATION BANNER
st.markdown(
    """
    <div style="background-color: #3b2e04; border: 2px solid #ffc107; color: #ffeb85; padding: 10px 16px; border-radius: 6px; margin-bottom: 20px; font-weight: bold; font-size: 1.05em; display: flex; align-items: center; justify-content: space-between;">
        <span>⚠️ SIMULATED DATA — NOT REAL MARKET PRICES</span>
        <span style="font-size: 0.8em; font-weight: normal; background-color: #664d03; padding: 3px 8px; border-radius: 4px;">TESTING & SIMULATION ENVIRONMENT</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# Fetch Feed Status
feed_status = api_client.get_market_feed_status()
is_simulating = feed_status.get("is_simulating", False) if feed_status else False
conn_status = feed_status.get("connection_status", "disconnected") if feed_status else "disconnected"
is_stale = feed_status.get("is_stale", False) if feed_status else False
stale_secs = feed_status.get("stale_seconds", 0.0) if feed_status else 0.0

# Sidebar controls & Simulation toggles
with st.sidebar:
    st.header("⚡ Feed Controls")
    st.markdown(f"**Connection:** `{conn_status.upper()}`")
    st.markdown(f"**Live Engine:** `{'ACTIVE' if is_simulating else 'STANDBY'}`")

    if is_simulating:
        if st.button("⏹️ Stop Simulation", type="secondary", use_container_width=True):
            if api_client.stop_market_simulation():
                st.success("Simulation stopped.")
                st.rerun()
    else:
        if st.button("▶️ Start Live Simulation", type="primary", use_container_width=True):
            if api_client.start_market_simulation():
                st.success("Simulation started.")
                st.rerun()

    st.markdown("---")
    auto_refresh = st.checkbox("Auto-refresh data (5s)", value=False)
    if auto_refresh:
        st.caption("Auto-refreshing enabled")
        # In modern Streamlit we can use st.rerun after timeout or manual button
        if st.button("🔄 Refresh Now", use_container_width=True):
            st.rerun()

# Instrument and Timeframe Mapping
INSTRUMENTS_MAP = {
    "NIFTY 50 (Index)": "NSE_INDEX|Nifty 50",
    "BANK NIFTY (Index)": "NSE_INDEX|Nifty Bank",
    "RELIANCE (Stock)": "NSE_EQ|INE002A01018",
    "TCS (Stock)": "NSE_EQ|INE467B01029",
    "HDFC BANK (Stock)": "NSE_EQ|INE040A01034",
    "INFOSYS (Stock)": "NSE_EQ|INE009A01021",
}

col_ctrl1, col_ctrl2 = st.columns([3, 2])
with col_ctrl1:
    selected_name = st.selectbox("Select Instrument", list(INSTRUMENTS_MAP.keys()), index=0)
    selected_key = INSTRUMENTS_MAP[selected_name]

with col_ctrl2:
    timeframe = st.select_slider(
        "Select Timeframe",
        options=["1m", "5m", "15m", "30m", "1h", "1d"],
        value="1m",
    )

# Fetch Latest Quote for Selected Instrument
latest_quotes = api_client.get_market_latest(selected_key)
quote = latest_quotes[0] if latest_quotes else None

# KPI Metrics Bar
k1, k2, k3, k4, k5, k6 = st.columns(6)

with k1:
    ltp = quote.get("last_price", 0.0) if quote else 0.0
    chg = quote.get("change", 0.0) if quote else 0.0
    st.metric("Latest Price (LTP)", f"₹{ltp:,.2f}", delta=f"{chg:+.2f}")

with k2:
    chg_pct = quote.get("change_percent", 0.0) if quote else 0.0
    st.metric("Change %", f"{chg_pct:+.2f}%", delta="Up" if chg_pct >= 0 else "Down")

with k3:
    high_px = quote.get("high", ltp) if quote else ltp
    st.metric("High", f"₹{high_px:,.2f}")

with k4:
    low_px = quote.get("low", ltp) if quote else ltp
    st.metric("Low", f"₹{low_px:,.2f}")

with k5:
    vol = quote.get("volume", 0.0) if quote else 0.0
    st.metric("Volume", f"{int(vol):,}")

with k6:
    freshness_label = "STALE" if is_stale else "LIVE"
    st.metric("Feed Freshness", freshness_label, delta=f"{stale_secs:.1f}s lag" if is_stale else "Active", delta_color="inverse" if is_stale else "normal")

st.markdown("---")

# Query Historical Candles
candle_response = api_client.get_market_candles(
    instrument_key=selected_key,
    timeframe=timeframe,
    page=1,
    page_size=250,
)

candles_list = candle_response.get("candles", []) if candle_response else []

if candles_list:
    df = pd.DataFrame(candles_list)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df = df.sort_values("timestamp")

    # Build Candlestick and Volume Subplots with Plotly
    fig = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.03,
        subplot_titles=(f"{selected_name} — {timeframe.upper()} Candlesticks", "Volume"),
        row_heights=[0.75, 0.25],
    )

    # Candlestick Trace
    fig.add_trace(
        go.Candlestick(
            x=df["timestamp"],
            open=df["open"],
            high=df["high"],
            low=df["low"],
            close=df["close"],
            name="OHLC",
            increasing_line_color="#26a69a",
            decreasing_line_color="#ef5350",
        ),
        row=1,
        col=1,
    )

    # 20-period Moving Average
    if len(df) >= 20:
        df["ma20"] = df["close"].rolling(20).mean()
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df["ma20"],
                mode="lines",
                name="20 MA",
                line=dict(color="#f39c12", width=1.5),
            ),
            row=1,
            col=1,
        )

    # Volume Bar Trace
    colors = ["#26a69a" if c >= o else "#ef5350" for c, o in zip(df["close"], df["open"])]
    fig.add_trace(
        go.Bar(
            x=df["timestamp"],
            y=df["volume"],
            name="Volume",
            marker_color=colors,
            opacity=0.8,
        ),
        row=2,
        col=1,
    )

    fig.update_layout(
        xaxis_rangeslider_visible=False,
        height=580,
        margin=dict(l=40, r=40, t=40, b=20),
        template="plotly_dark",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    st.plotly_chart(fig, use_container_width=True)

    # Bottom Sections: Data Quality & Historical Table
    tab_data, tab_quality = st.tabs(["📊 Historical Candle Records", "🛡️ Data Quality Diagnostics"])

    with tab_data:
        st.caption(f"Showing {len(df)} candles for `{selected_key}` ({timeframe}):")
        display_df = df[["timestamp", "open", "high", "low", "close", "volume", "source", "is_simulated"]].copy()
        display_df.columns = ["Timestamp (UTC)", "Open", "High", "Low", "Close", "Volume", "Source", "Simulated"]
        st.dataframe(display_df.sort_values("Timestamp (UTC)", ascending=False), use_container_width=True, hide_index=True)

    with tab_quality:
        st.subheader("🛡️ Data Quality Audit")
        quality_summary = api_client.get_market_data_quality(selected_key)
        if quality_summary:
            q_col1, q_col2, q_col3 = st.columns(3)
            with q_col1:
                st.metric("Total Anomalies Detected", quality_summary.get("total_anomalies", 0))
            with q_col2:
                st.metric("Data Freshness Status", quality_summary.get("freshness_status", "HEALTHY"))
            with q_col3:
                st.metric("Feed Stale Flag", "FLAGGED" if is_stale else "NORMAL")

            anomalies_map = quality_summary.get("anomalies_by_type", {})
            if anomalies_map:
                st.markdown("**Anomalies by Classification:**")
                st.json(anomalies_map)

            recent_logs = quality_summary.get("recent_logs", [])
            if recent_logs:
                st.markdown("**Recent Audit Trail:**")
                qdf = pd.DataFrame(recent_logs)
                st.dataframe(qdf[["created_at", "anomaly_type", "severity", "action_taken", "details"]], use_container_width=True, hide_index=True)
            else:
                st.success("✅ Zero anomalies detected. All OHLC and timestamp validations passed.")
        else:
            st.info("No data quality anomalies recorded.")

else:
    st.warning("No candle data available for this timeframe. Generating synthetic bars...")
