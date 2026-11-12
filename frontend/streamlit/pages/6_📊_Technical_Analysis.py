"""
Streamlit Page: Technical Analysis & Market Structure Cockpit.
Institutional-grade charting, technical indicators, swing S/R zones,
daily pivot points, opening range breakout, and candlestick pattern recognition.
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
    page_title=f"{APP_TITLE} — Technical Analysis",
    page_icon="📊",
    layout="wide",
)

render_header("Technical Indicators & Market Structure Cockpit")

if not api_client.check_connection():
    st.error("🚨 Backend service is offline. Please start FastAPI.")
    st.stop()

# MANDATORY SIMULATION BANNER
st.markdown(
    """
    <div style="background-color: #3b2e04; border: 2px solid #ffc107; color: #ffeb85; padding: 10px 16px; border-radius: 6px; margin-bottom: 20px; font-weight: bold; font-size: 1.05em; display: flex; align-items: center; justify-content: space-between;">
        <span>⚠️ SIMULATED TEST DATA — NOT REAL MARKET PRICES</span>
        <span style="font-size: 0.8em; font-weight: normal; background-color: #664d03; padding: 3px 8px; border-radius: 4px;">TESTING & SIMULATION ENVIRONMENT</span>
    </div>
    """,
    unsafe_allow_html=True,
)

# Instrument and Timeframe Mapping
INSTRUMENTS_MAP = {
    "NIFTY 50 (Index)": "NSE_INDEX|Nifty 50",
    "BANK NIFTY (Index)": "NSE_INDEX|Nifty Bank",
    "RELIANCE (Stock)": "NSE_EQ|INE002A01018",
    "TCS (Stock)": "NSE_EQ|INE467B01029",
    "HDFC BANK (Stock)": "NSE_EQ|INE040A01034",
    "INFOSYS (Stock)": "NSE_EQ|INE009A01021",
}

# --- Sidebar Controls ---
with st.sidebar:
    st.header("🎯 Chart & Analytics Settings")
    selected_name = st.selectbox("Select Instrument", list(INSTRUMENTS_MAP.keys()), index=0)
    selected_key = INSTRUMENTS_MAP[selected_name]

    timeframe = st.select_slider(
        "Timeframe",
        options=["1m", "5m", "15m", "30m", "1h", "1d"],
        value="5m",
    )

    candle_limit = st.slider("Candles Count", min_value=30, max_value=300, value=120, step=10)

    st.markdown("---")
    st.subheader("📈 Moving Averages")
    show_ema9 = st.checkbox("EMA 9", value=True)
    show_ema20 = st.checkbox("EMA 20", value=True)
    show_ema50 = st.checkbox("EMA 50", value=False)
    show_ema200 = st.checkbox("EMA 200", value=False)
    show_sma20 = st.checkbox("SMA 20", value=False)
    show_sma50 = st.checkbox("SMA 50", value=False)
    show_sma200 = st.checkbox("SMA 200", value=False)

    st.markdown("---")
    st.subheader("🌊 Volatility & Trend Overlays")
    show_vwap = st.checkbox("VWAP (Intraday)", value=True)
    show_bb = st.checkbox("Bollinger Bands (20, 2)", value=False)
    show_supertrend = st.checkbox("Supertrend (10, 3.0)", value=True)
    show_sr = st.checkbox("S/R Zones (Swing Levels)", value=True)
    show_pivots = st.checkbox("Daily Pivot Points", value=False)

    st.markdown("---")
    st.subheader("📊 Subplot Indicators")
    show_rsi = st.checkbox("RSI (14)", value=True)
    show_macd = st.checkbox("MACD (12, 26, 9)", value=True)
    show_volume = st.checkbox("Volume & RVOL", value=True)

    st.markdown("---")
    if st.button("🔄 Refresh Data", use_container_width=True):
        st.rerun()

# --- Fetch Data from Backend ---
with st.spinner("Computing technical indicators and structure..."):
    indicators_res = api_client.get_indicators(
        instrument_key=selected_key,
        timeframe=timeframe,
        limit=candle_limit,
    )
    structure_res = api_client.get_market_structure(
        instrument_key=selected_key,
        timeframe=timeframe,
    )

if not indicators_res or "candles" not in indicators_res or not indicators_res["candles"]:
    st.warning(f"No candle data available for {selected_name} at timeframe {timeframe}.")
    st.stop()

candles = indicators_res["candles"]
df = pd.DataFrame(candles)
df["timestamp"] = pd.to_datetime(df["timestamp"])
df = df.sort_values("timestamp").reset_index(drop=True)

latest_candle = df.iloc[-1]
prev_candle = df.iloc[-2] if len(df) > 1 else latest_candle
price_change = latest_candle["close"] - prev_candle["close"]
price_pct_change = (price_change / prev_candle["close"]) * 100.0 if prev_candle["close"] else 0.0

trend_info = structure_res.get("trend") if structure_res else {}
trend_label = trend_info.get("trend", "SIDEWAYS") if trend_info else "SIDEWAYS"
conviction = trend_info.get("conviction", 0.0) if trend_info else 0.0

trend_color_map = {
    "BULLISH": "#28a745",
    "BEARISH": "#dc3545",
    "SIDEWAYS": "#ffc107",
}
badge_color = trend_color_map.get(trend_label, "#6c757d")

# --- KPI Metric Cards ---
k1, k2, k3, k4, k5, k6 = st.columns(6)

with k1:
    st.markdown(
        f"""
        <div style="background-color: #1e222d; padding: 10px; border-radius: 6px; text-align: center; border-left: 4px solid {badge_color};">
            <span style="font-size: 0.8em; color: #848e9c;">TREND VERDICT</span><br/>
            <span style="font-size: 1.2em; font-weight: bold; color: {badge_color};">{trend_label}</span><br/>
            <span style="font-size: 0.75em; color: #a0aec0;">Conviction: {conviction:.0f}%</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

with k2:
    st.metric(
        label="Close Price",
        value=f"₹{latest_candle['close']:,.2f}",
        delta=f"{price_change:+.2f} ({price_pct_change:+.2f}%)",
    )

with k3:
    latest_atr = latest_candle.get("atr_14") if "atr_14" in latest_candle else latest_candle.get("atr14")
    atr_display = f"₹{latest_atr:.2f}" if latest_atr and not pd.isna(latest_atr) else "N/A"
    st.metric(label="ATR (14)", value=atr_display, delta="Volatility Range")

with k4:
    latest_rvol = latest_candle.get("rvol")
    rvol_val = f"{latest_rvol:.2f}x" if latest_rvol and not pd.isna(latest_rvol) else "1.00x"
    rvol_delta = "High Volume" if latest_rvol and latest_rvol > 1.5 else "Normal"
    st.metric(label="Relative Vol (RVOL)", value=rvol_val, delta=rvol_delta)

with k5:
    latest_st_dir = latest_candle.get("supertrend_direction")
    latest_st_val = latest_candle.get("supertrend")
    st_status = "BULLISH" if latest_st_dir == 1 else ("BEARISH" if latest_st_dir == -1 else "NEUTRAL")
    st_val_disp = f"₹{latest_st_val:.2f}" if latest_st_val and not pd.isna(latest_st_val) else "N/A"
    st.metric(label=f"Supertrend ({st_status})", value=st_val_disp, delta="Trailing Stop")

with k6:
    latest_rsi = latest_candle.get("rsi_14") if "rsi_14" in latest_candle else latest_candle.get("rsi14")
    rsi_disp = f"{latest_rsi:.1f}" if latest_rsi and not pd.isna(latest_rsi) else "N/A"
    rsi_state = "Overbought" if latest_rsi and latest_rsi >= 70 else ("Oversold" if latest_rsi and latest_rsi <= 30 else "Neutral")
    st.metric(label="RSI (14)", value=rsi_disp, delta=rsi_state)

st.markdown("<br/>", unsafe_allow_html=True)

# --- Dynamic Multi-Panel Plotly Chart ---
# Calculate row heights and specs depending on active subplots
subplots_active = []
if show_rsi:
    subplots_active.append("RSI")
if show_macd:
    subplots_active.append("MACD")
if show_volume:
    subplots_active.append("Volume")

total_rows = 1 + len(subplots_active)

# Determine row heights
if total_rows == 1:
    row_heights = [1.0]
elif total_rows == 2:
    row_heights = [0.75, 0.25]
elif total_rows == 3:
    row_heights = [0.60, 0.20, 0.20]
else:  # 4 rows
    row_heights = [0.55, 0.15, 0.15, 0.15]

subplot_titles = [f"{selected_name} ({timeframe.upper()})"] + subplots_active
fig = make_subplots(
    rows=total_rows,
    cols=1,
    shared_xaxes=True,
    vertical_spacing=0.03,
    row_heights=row_heights,
    subplot_titles=subplot_titles,
)

# Row 1: Candlesticks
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

# Moving Average Overlays
ma_config = [
    ("ema_9", "ema9", "EMA 9", "#2962ff", show_ema9),
    ("ema_20", "ema20", "EMA 20", "#ff6d00", show_ema20),
    ("ema_50", "ema50", "EMA 50", "#ab47bc", show_ema50),
    ("ema_200", "ema200", "EMA 200", "#e91e63", show_ema200),
    ("sma_20", "sma20", "SMA 20", "#ffd600", show_sma20),
    ("sma_50", "sma50", "SMA 50", "#00b0ff", show_sma50),
    ("sma_200", "sma200", "SMA 200", "#ffffff", show_sma200),
]

for col_name, alt_name, label_name, color, is_active in ma_config:
    active_col = col_name if col_name in df.columns else (alt_name if alt_name in df.columns else None)
    if is_active and active_col:
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df[active_col],
                name=label_name,
                line=dict(color=color, width=1.5),
            ),
            row=1,
            col=1,
        )

# VWAP Overlay
if show_vwap and "vwap" in df.columns:
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["vwap"],
            name="VWAP",
            line=dict(color="#00e676", width=2, dash="dash"),
        ),
        row=1,
        col=1,
    )

# Bollinger Bands
if show_bb and "bb_upper" in df.columns and "bb_lower" in df.columns:
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["bb_upper"],
            name="BB Upper",
            line=dict(color="rgba(144, 202, 249, 0.7)", width=1),
        ),
        row=1,
        col=1,
    )
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["bb_lower"],
            name="BB Lower",
            line=dict(color="rgba(144, 202, 249, 0.7)", width=1),
            fill="tonexty",
            fillcolor="rgba(144, 202, 249, 0.08)",
        ),
        row=1,
        col=1,
    )
    if "bb_middle" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df["bb_middle"],
                name="BB Middle (20)",
                line=dict(color="rgba(144, 202, 249, 0.4)", width=1, dash="dot"),
            ),
            row=1,
            col=1,
        )

# Supertrend Overlay
if show_supertrend and "supertrend" in df.columns and "supertrend_direction" in df.columns:
    # Color supertrend segments based on direction
    fig.add_trace(
        go.Scatter(
            x=df["timestamp"],
            y=df["supertrend"],
            name="Supertrend",
            line=dict(color="#29b6f6", width=2),
        ),
        row=1,
        col=1,
    )

# S/R Zones Overlays
if show_sr and structure_res and "support_resistance" in structure_res:
    sr_zones = structure_res["support_resistance"].get("zones", [])
    for zone in sr_zones[:6]:  # Show top 6 confirmed zones
        zone_type = zone.get("zone_type", "SUPPORT")
        zone_mid = zone.get("mid_price", 0.0)
        color = "rgba(40, 167, 69, 0.8)" if zone_type == "SUPPORT" else "rgba(220, 53, 69, 0.8)"
        fig.add_hline(
            y=zone_mid,
            line_dash="dot",
            line_color=color,
            annotation_text=f"{zone_type} ({zone_mid:.1f})",
            annotation_position="bottom right",
            row=1,
            col=1,
        )

# Daily Pivot Overlays
if show_pivots and structure_res and "pivots" in structure_res:
    pivots_data = structure_res["pivots"].get("classic", {})
    pivot_levels = [
        ("P", pivots_data.get("pivot"), "#ffeb3b"),
        ("R1", pivots_data.get("r1"), "#f44336"),
        ("S1", pivots_data.get("s1"), "#4caf50"),
    ]
    for p_name, p_val, p_color in pivot_levels:
        if p_val:
            fig.add_hline(
                y=p_val,
                line_dash="dash",
                line_color=p_color,
                annotation_text=f"Pivot {p_name}: {p_val:.1f}",
                annotation_position="top left",
                row=1,
                col=1,
            )

# Dynamic Subplots
current_row = 2

# Subplot: RSI (14)
if show_rsi:
    rsi_col = "rsi_14" if "rsi_14" in df.columns else ("rsi14" if "rsi14" in df.columns else None)
    if rsi_col:
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df[rsi_col],
                name="RSI (14)",
                line=dict(color="#ab47bc", width=2),
            ),
            row=current_row,
            col=1,
        )
        # Overbought / Oversold threshold lines
        fig.add_hline(y=70, line_dash="dash", line_color="rgba(244, 67, 54, 0.6)", row=current_row, col=1)
        fig.add_hline(y=30, line_dash="dash", line_color="rgba(76, 175, 80, 0.6)", row=current_row, col=1)
        fig.update_yaxes(range=[0, 100], row=current_row, col=1)
    current_row += 1

# Subplot: MACD (12, 26, 9)
if show_macd:
    if "macd" in df.columns and "macd_signal" in df.columns and "macd_hist" in df.columns:
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df["macd"],
                name="MACD",
                line=dict(color="#2962ff", width=1.5),
            ),
            row=current_row,
            col=1,
        )
        fig.add_trace(
            go.Scatter(
                x=df["timestamp"],
                y=df["macd_signal"],
                name="Signal",
                line=dict(color="#ff6d00", width=1.5),
            ),
            row=current_row,
            col=1,
        )
        # Histogram
        colors = ["#26a69a" if val >= 0 else "#ef5350" for val in df["macd_hist"].fillna(0)]
        fig.add_trace(
            go.Bar(
                x=df["timestamp"],
                y=df["macd_hist"],
                name="Histogram",
                marker_color=colors,
            ),
            row=current_row,
            col=1,
        )
    current_row += 1

# Subplot: Volume & RVOL
if show_volume:
    if "volume" in df.columns:
        vol_colors = [
            "#26a69a" if c >= o else "#ef5350"
            for c, o in zip(df["close"], df["open"])
        ]
        fig.add_trace(
            go.Bar(
                x=df["timestamp"],
                y=df["volume"],
                name="Volume",
                marker_color=vol_colors,
            ),
            row=current_row,
            col=1,
        )
        vol_sma_col = "volume_sma_20" if "volume_sma_20" in df.columns else ("volume_sma20" if "volume_sma20" in df.columns else None)
        if vol_sma_col:
            fig.add_trace(
                go.Scatter(
                    x=df["timestamp"],
                    y=df[vol_sma_col],
                    name="Vol SMA (20)",
                    line=dict(color="#ffeb3b", width=1.5),
                ),
                row=current_row,
                col=1,
            )
    current_row += 1

# Layout updates
fig.update_layout(
    height=800 if total_rows > 2 else 600,
    margin=dict(l=20, r=20, t=40, b=20),
    xaxis_rangeslider_visible=False,
    template="plotly_dark",
    legend=dict(
        orientation="h",
        yanchor="bottom",
        y=1.02,
        xanchor="right",
        x=1,
    ),
)

st.plotly_chart(fig, use_container_width=True)

# --- Detailed Market Structure & Analytics Tabs ---
tab_structure, tab_sr, tab_patterns = st.tabs([
    "🏛️ Market Structure & Levels",
    "🛡️ Support & Resistance Zones",
    "🕯️ Detected Candlestick Patterns",
])

with tab_structure:
    col_s1, col_s2, col_s3 = st.columns(3)

    # Previous Session Levels
    with col_s1:
        st.subheader("Previous Session Key Levels")
        prev_levels = structure_res.get("previous_session", {}) if structure_res else {}
        levels_table = [
            {"Level": "Previous Day High (PDH)", "Price (₹)": f"{prev_levels.get('pdh', 0.0) or 0.0:,.2f}"},
            {"Level": "Previous Day Low (PDL)", "Price (₹)": f"{prev_levels.get('pdl', 0.0) or 0.0:,.2f}"},
            {"Level": "Previous Day Open (PDO)", "Price (₹)": f"{prev_levels.get('pdo', 0.0) or 0.0:,.2f}"},
            {"Level": "Previous Day Close (PDC)", "Price (₹)": f"{prev_levels.get('pdc', 0.0) or 0.0:,.2f}"},
            {"Level": "Previous Week High (PWH)", "Price (₹)": f"{prev_levels.get('pwh', 0.0) or 0.0:,.2f}"},
            {"Level": "Previous Week Low (PWL)", "Price (₹)": f"{prev_levels.get('pwl', 0.0) or 0.0:,.2f}"},
            {"Level": "Previous Week Close (PWC)", "Price (₹)": f"{prev_levels.get('pwc', 0.0) or 0.0:,.2f}"},
        ]
        st.dataframe(pd.DataFrame(levels_table), use_container_width=True, hide_index=True)

    # Opening Range & Overnight Gap
    with col_s2:
        st.subheader("Opening Range & Gap Analysis")
        or_data = structure_res.get("opening_range", {}) if structure_res else {}
        gap_data = structure_res.get("gap_analysis", {}) if structure_res else {}

        st.markdown(
            f"""
            - **Opening Range High (ORH):** `₹{or_data.get('orh', 0.0) or 0.0:,.2f}`
            - **Opening Range Low (ORL):** `₹{or_data.get('orl', 0.0) or 0.0:,.2f}`
            - **Range Size:** `{(or_data.get('orh', 0.0) or 0.0) - (or_data.get('orl', 0.0) or 0.0):.2f} pts`
            - **Breakout Status:** `{or_data.get('breakout_status', 'INSIDE_RANGE')}`
            ---
            - **Gap Classification:** `{gap_data.get('classification', 'FLAT')}`
            - **Gap Size:** `{gap_data.get('gap_points', 0.0):+.2f} pts ({gap_data.get('gap_pct', 0.0):+.2f}%)`
            - **Reference Close:** `₹{gap_data.get('reference_close', 0.0):,.2f}`
            - **Today Open:** `₹{gap_data.get('today_open', 0.0):,.2f}`
            """
        )

    # Daily Pivots (Classic & Fibonacci)
    with col_s3:
        st.subheader("Daily Pivot Points")
        pivots = structure_res.get("pivots", {}) if structure_res else {}
        classic = pivots.get("classic", {})
        fib = pivots.get("fibonacci", {})

        piv_df = pd.DataFrame([
            {"Level": "R3", "Classic (₹)": f"{classic.get('r3', 0.0):,.2f}", "Fibonacci (₹)": f"{fib.get('r3', 0.0):,.2f}"},
            {"Level": "R2", "Classic (₹)": f"{classic.get('r2', 0.0):,.2f}", "Fibonacci (₹)": f"{fib.get('r2', 0.0):,.2f}"},
            {"Level": "R1", "Classic (₹)": f"{classic.get('r1', 0.0):,.2f}", "Fibonacci (₹)": f"{fib.get('r1', 0.0):,.2f}"},
            {"Level": "PIVOT (P)", "Classic (₹)": f"{classic.get('pivot', 0.0):,.2f}", "Fibonacci (₹)": f"{fib.get('pivot', 0.0):,.2f}"},
            {"Level": "S1", "Classic (₹)": f"{classic.get('s1', 0.0):,.2f}", "Fibonacci (₹)": f"{fib.get('s1', 0.0):,.2f}"},
            {"Level": "S2", "Classic (₹)": f"{classic.get('s2', 0.0):,.2f}", "Fibonacci (₹)": f"{fib.get('s2', 0.0):,.2f}"},
            {"Level": "S3", "Classic (₹)": f"{classic.get('s3', 0.0):,.2f}", "Fibonacci (₹)": f"{fib.get('s3', 0.0):,.2f}"},
        ])
        st.dataframe(piv_df, use_container_width=True, hide_index=True)

with tab_sr:
    st.subheader("Confirmed Support & Resistance Zones (Swing Highs & Lows)")
    st.caption("Swing points are strictly confirmed at bar i + N after subsequent confirmation candles close (Zero look-ahead bias).")

    sr_data = structure_res.get("support_resistance", {}) if structure_res else {}
    zones = sr_data.get("zones", [])

    if zones:
        zone_rows = []
        for z in zones:
            zone_rows.append({
                "Zone Type": z.get("zone_type"),
                "Price Range (₹)": f"₹{z.get('price_low', 0.0):,.2f} – ₹{z.get('price_high', 0.0):,.2f}",
                "Mid Price (₹)": f"₹{z.get('mid_price', 0.0):,.2f}",
                "Touches / Strength": f"{z.get('strength', 1)} touches",
                "Last Touched": z.get("last_tested_at", "N/A"),
            })
        st.dataframe(pd.DataFrame(zone_rows), use_container_width=True, hide_index=True)
    else:
        st.info("No confirmed swing zones detected in the current candle lookback.")

with tab_patterns:
    st.subheader("Real-Time Candlestick Pattern Recognition")
    st.caption("Detects reversal and continuation signals: Doji, Hammer, Shooting Star, Bullish/Bearish Engulfing, Morning/Evening Star.")

    patterns_res = api_client.get_candle_patterns(
        instrument_key=selected_key,
        timeframe=timeframe,
        limit=100,
    )
    patterns = patterns_res.get("patterns", []) if patterns_res else []

    if patterns:
        pat_rows = []
        for p in patterns:
            pat_rows.append({
                "Timestamp": p.get("candle_timestamp"),
                "Pattern Name": p.get("pattern_name"),
                "Type": p.get("pattern_type"),
                "Reliability": p.get("reliability"),
                "Prior Trend": p.get("prior_trend"),
                "Description": p.get("description"),
            })
        st.dataframe(pd.DataFrame(pat_rows), use_container_width=True, hide_index=True)
    else:
        st.info("No candlestick patterns detected in the current window.")
