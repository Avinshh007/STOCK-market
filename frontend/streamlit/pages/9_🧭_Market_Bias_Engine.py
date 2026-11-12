"""
Streamlit Page: Multi-Factor Market Bias & Decision Intelligence Cockpit (Module 12).
Synthesizes Technical Analysis (M5), Options Analytics (M6), Market Structure (M7),
Market Regime (M8), News Sentiment (M9), Global Cues (M10), and Institutional Flows (M11)
into an explainable directional assessment, multi-timeframe alignment, and conditional scenarios.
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
    page_title=f"{APP_TITLE} — Market Bias Engine",
    page_icon="🧭",
    layout="wide",
)

render_header("Multi-Factor Market Bias & Decision Intelligence Cockpit")

if not api_client.check_connection():
    st.error("🚨 Backend service is offline. Please start FastAPI.")
    st.stop()

# --- Top Sidebar Controls ---
with st.sidebar:
    st.header("🧭 Market Bias Controls")
    selected_symbol = st.selectbox(
        "Target Index Benchmark",
        ["NIFTY 50", "BANK NIFTY", "FINNIFTY"],
        index=0,
    )

    if st.button("⚡ Recalculate Multi-Factor Bias", use_container_width=True):
        with st.spinner("Synthesizing 7 analytical modules and re-evaluating bias..."):
            eval_res = api_client.evaluate_market_bias(symbol=selected_symbol)
            if eval_res:
                st.success(f"Evaluated {selected_symbol}: {eval_res.get('bias_classification')} ({eval_res.get('combined_score'):+.1f})")
            st.rerun()

    st.markdown("---")
    st.markdown("### ⚖️ Factor Weight Profile (v1.0.0)")
    st.caption("• **Technical Analysis**: 20%")
    st.caption("• **Market Structure**: 20%")
    st.caption("• **Options Analytics**: 15%")
    st.caption("• **Institutional Flows**: 15%")
    st.caption("• **Market Regime**: 10%")
    st.caption("• **News Intelligence**: 10%")
    st.caption("• **Global Cues**: 10%")
    st.info(
        "🛡️ **Dynamic Renormalization**: If any factor is missing or stale, "
        "it is not assigned a 0.0 neutral score; remaining active factor weights are renormalized."
    )
    st.caption("⚠️ Heuristic conviction reflects cross-factor agreement; not an empirical probability.")

# --- Mandatory Simulation & Provenance Notice ---
st.markdown(
    """
    <div style="background-color: #1e1b4b; border-left: 5px solid #818cf8; padding: 12px 18px; border-radius: 6px; margin-bottom: 16px; color: #e0e7ff;">
        <div style="display: flex; justify-content: space-between; align-items: center;">
            <span style="font-weight: 600; font-size: 1.05em;">🧭 MULTI-FACTOR DIRECTIONAL SYNTHESIS — MODULE 12 ACTIVE</span>
            <span style="background-color: #3730a3; color: #c7d2fe; padding: 3px 10px; border-radius: 4px; font-size: 0.8em; font-weight: bold;">PHASE 7 ENGINE</span>
        </div>
        <div style="font-size: 0.88em; color: #a5b4fc; margin-top: 4px;">
            Deterministic multi-indicator synthesis across Technicals (M5), Options (M6), Structure (M7), Regime (M8), News (M9), Global (M10), and FII/DII (M11).
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# --- Fetch Data from Backend ---
with st.spinner("Loading Multi-Factor Bias evaluation, multi-timeframe trends, and scenarios..."):
    bias_data = api_client.get_latest_bias(symbol=selected_symbol)
    bias_status = api_client.get_bias_status()
    bias_history = api_client.get_bias_history(symbol=selected_symbol, page=1, page_size=15)

if not bias_data:
    st.warning("⚠️ No bias evaluation data available. Click 'Recalculate Multi-Factor Bias' in the sidebar.")
    st.stop()

# ==============================================================================
# SECTION A: MARKET BIAS OVERVIEW
# ==============================================================================
st.subheader(f"📊 Market Bias Assessment: {selected_symbol}")

score = bias_data.get("combined_score", 0.0)
verdict = bias_data.get("bias_classification", "NEUTRAL")
conviction = bias_data.get("heuristic_conviction", 0.5)
coverage = bias_data.get("coverage_pct", 100.0)
ref_price = bias_data.get("reference_price", 0.0)
session_name = bias_data.get("market_session", "REGULAR")
is_sim = bias_data.get("is_simulated", True)

# Color coding
if "STRONG_BULLISH" in verdict:
    v_color = "#22c55e"
    v_badge = "STRONG BULLISH"
elif "BULLISH" in verdict:
    v_color = "#4ade80"
    v_badge = "BULLISH"
elif "STRONG_BEARISH" in verdict:
    v_color = "#ef4444"
    v_badge = "STRONG BEARISH"
elif "BEARISH" in verdict:
    v_color = "#f87171"
    v_badge = "BEARISH"
elif "INSUFFICIENT" in verdict:
    v_color = "#94a3b8"
    v_badge = "INSUFFICIENT DATA"
else:
    v_color = "#fbbf24"
    v_badge = "NEUTRAL"

# Top KPI Metric Cards
k_cols = st.columns(5)
with k_cols[0]:
    st.markdown(
        f"""
        <div style="background-color: #1e293b; padding: 14px; border-radius: 8px; border-left: 5px solid {v_color};">
            <div style="font-size: 0.8em; color: #94a3b8; text-transform: uppercase;">Directional Bias</div>
            <div style="font-size: 1.5em; font-weight: bold; color: {v_color}; margin-top: 4px;">{v_badge}</div>
            <div style="font-size: 0.8em; color: #cbd5e1; margin-top: 2px;">Score: {score:+.1f} / 100</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k_cols[1]:
    st.markdown(
        f"""
        <div style="background-color: #1e293b; padding: 14px; border-radius: 8px; border-left: 5px solid #38bdf8;">
            <div style="font-size: 0.8em; color: #94a3b8; text-transform: uppercase;">Heuristic Conviction</div>
            <div style="font-size: 1.5em; font-weight: bold; color: #38bdf8; margin-top: 4px;">{conviction * 100:.0f}%</div>
            <div style="font-size: 0.8em; color: #cbd5e1; margin-top: 2px;">Cross-driver alignment</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k_cols[2]:
    cov_color = "#22c55e" if coverage >= 70.0 else "#f59e0b"
    st.markdown(
        f"""
        <div style="background-color: #1e293b; padding: 14px; border-radius: 8px; border-left: 5px solid {cov_color};">
            <div style="font-size: 0.8em; color: #94a3b8; text-transform: uppercase;">Factor Coverage</div>
            <div style="font-size: 1.5em; font-weight: bold; color: {cov_color}; margin-top: 4px;">{coverage:.0f}%</div>
            <div style="font-size: 0.8em; color: #cbd5e1; margin-top: 2px;">Eligible input weights</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k_cols[3]:
    st.markdown(
        f"""
        <div style="background-color: #1e293b; padding: 14px; border-radius: 8px; border-left: 5px solid #a855f7;">
            <div style="font-size: 0.8em; color: #94a3b8; text-transform: uppercase;">Reference Price</div>
            <div style="font-size: 1.5em; font-weight: bold; color: #f8fafc; margin-top: 4px;">₹{ref_price:,.1f}</div>
            <div style="font-size: 0.8em; color: #cbd5e1; margin-top: 2px;">Session: {session_name}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k_cols[4]:
    prov_badge = "SIMULATED TEST" if is_sim else "REAL DATA"
    prov_color = "#f59e0b" if is_sim else "#3b82f6"
    st.markdown(
        f"""
        <div style="background-color: #1e293b; padding: 14px; border-radius: 8px; border-left: 5px solid {prov_color};">
            <div style="font-size: 0.8em; color: #94a3b8; text-transform: uppercase;">Data Provenance</div>
            <div style="font-size: 1.25em; font-weight: bold; color: {prov_color}; margin-top: 4px;">{prov_badge}</div>
            <div style="font-size: 0.8em; color: #cbd5e1; margin-top: 2px;">Profile: v{bias_data.get('config_version', '1.0.0')}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

# Visual Directional Gauge / Score Bar
fig_gauge = go.Figure()
fig_gauge.add_trace(
    go.Indicator(
        mode="gauge+number",
        value=score,
        domain={"x": [0, 1], "y": [0, 1]},
        title={"text": "Directional Score (-100 to +100)", "font": {"size": 16, "color": "#cbd5e1"}},
        number={"font": {"size": 36, "color": v_color}},
        gauge={
            "axis": {"range": [-100, 100], "tickwidth": 1, "tickcolor": "#94a3b8"},
            "bar": {"color": v_color, "thickness": 0.3},
            "bgcolor": "#1e293b",
            "borderwidth": 1,
            "bordercolor": "#475569",
            "steps": [
                {"range": [-100, -50], "color": "rgba(239, 68, 68, 0.3)"},
                {"range": [-50, -15], "color": "rgba(248, 113, 113, 0.2)"},
                {"range": [-15, 15], "color": "rgba(251, 191, 36, 0.15)"},
                {"range": [15, 50], "color": "rgba(74, 222, 128, 0.2)"},
                {"range": [50, 100], "color": "rgba(34, 197, 94, 0.3)"},
            ],
            "threshold": {
                "line": {"color": "#f8fafc", "width": 3},
                "thickness": 0.75,
                "value": score,
            },
        },
    )
)
fig_gauge.update_layout(
    height=240,
    margin=dict(l=30, r=30, t=40, b=20),
    paper_bgcolor="rgba(0,0,0,0)",
    font={"color": "#f8fafc"},
)
st.plotly_chart(fig_gauge, use_container_width=True)

# 4 Interactive Tabs
tab1, tab2, tab3, tab4 = st.tabs([
    "🧩 Factor Contributions",
    "⏳ Multi-Timeframe Alignment",
    "🎯 Conditional Scenarios",
    "📋 Evidence & Historical Logs",
])

# ==============================================================================
# TAB 1: FACTOR CONTRIBUTIONS
# ==============================================================================
with tab1:
    st.subheader("Factor Contribution & Dynamic Weight Breakdown")

    factors = bias_data.get("factors", [])
    if factors:
        df_factors = pd.DataFrame(factors)

        # Horizontal Bar Chart of Weighted Contributions
        fig_contrib = go.Figure()
        fig_contrib.add_trace(
            go.Bar(
                y=df_factors["display_name"],
                x=df_factors["weighted_contribution"],
                orientation="h",
                marker_color=["#22c55e" if val >= 0 else "#ef4444" for val in df_factors["weighted_contribution"]],
                text=[f"{val:+.1f} pts" for val in df_factors["weighted_contribution"]],
                textposition="auto",
            )
        )
        fig_contrib.update_layout(
            title="Weighted Contribution to Combined Score (pts)",
            xaxis_title="Points Contributed",
            yaxis_title="Intelligence Factor",
            template="plotly_dark",
            height=320,
            margin=dict(l=40, r=40, t=40, b=40),
        )
        st.plotly_chart(fig_contrib, use_container_width=True)

        # Individual Factor Metric Cards Grid
        st.markdown("#### 🔍 Detailed Factor Breakdown")
        f_cols = st.columns(len(factors) if len(factors) <= 4 else 4)
        for idx, f in enumerate(factors):
            with f_cols[idx % 4]:
                f_name = f.get("display_name")
                f_score = f.get("score")
                f_raw_w = f.get("raw_weight", 0.0) * 100.0
                f_norm_w = f.get("normalized_weight", 0.0) * 100.0
                f_avail = f.get("is_available", True)
                f_color = "#22c55e" if f_score > 10 else ("#ef4444" if f_score < -10 else "#fbbf24")

                st.markdown(
                    f"""
                    <div style="background-color: #1e293b; padding: 12px; border-radius: 6px; border-top: 4px solid {f_color}; margin-bottom: 12px;">
                        <div style="font-weight: bold; font-size: 0.95em; color: #f8fafc;">{f_name}</div>
                        <div style="font-size: 1.4em; font-weight: bold; color: {f_color}; margin-top: 2px;">{f_score:+.1f}</div>
                        <div style="font-size: 0.75em; color: #94a3b8; margin-top: 2px;">Weight: {f_raw_w:.0f}% (Norm: {f_norm_w:.1f}%)</div>
                        <div style="font-size: 0.75em; color: #cbd5e1;">Freshness: <code>{f.get('freshness')}</code></div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )
                with st.expander(f"Inspect {f_name} Evidence"):
                    if f.get("supporting_observations"):
                        st.markdown("**Supporting Drivers:**")
                        for s in f.get("supporting_observations"):
                            st.write(f"• {s}")
                    if f.get("conflicting_observations"):
                        st.markdown("**Conflicting Friction:**")
                        for c in f.get("conflicting_observations"):
                            st.write(f"• {c}")
                    if not f_avail:
                        st.warning(f"Unavailable: {f.get('missing_reason')}")


# ==============================================================================
# TAB 2: MULTI-TIMEFRAME ALIGNMENT
# ==============================================================================
with tab2:
    st.subheader("Multi-Timeframe Trend & Momentum Confluence")

    alignment_str = bias_data.get("htf_ltf_alignment", "MIXED_CONFLICT")
    align_color = "#22c55e" if "FULL_BULLISH" in alignment_str else ("#ef4444" if "FULL_BEARISH" in alignment_str else "#f59e0b")

    st.markdown(
        f"""
        <div style="background-color: #1e293b; padding: 12px 18px; border-radius: 6px; border-left: 5px solid {align_color}; margin-bottom: 16px;">
            <div style="font-weight: 600; font-size: 1.05em; color: {align_color};">CONFLUENCE VERDICT: {alignment_str}</div>
            <div style="font-size: 0.85em; color: #cbd5e1; margin-top: 4px;">
                Evaluates structural harmony between higher-timeframe trend anchors (1d, 1h) and lower-timeframe execution momentum (5m, 15m, 30m).
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    exhaustion = bias_data.get("trend_exhaustion_warning")
    if exhaustion:
        st.warning(f"⚠️ **Trend Exhaustion Alert**: {exhaustion}")

    mtf_list = bias_data.get("multi_timeframe_analysis", [])
    if mtf_list:
        mtf_df = pd.DataFrame(mtf_list)
        st.table(mtf_df[["timeframe", "bias", "score", "conviction", "summary"]])

    # Support / Resistance Proximity Metrics
    sr_prox = bias_data.get("support_resistance_proximity", {})
    if sr_prox:
        st.markdown("#### 📏 Key Level Proximity")
        sr_c1, sr_c2 = st.columns(2)
        with sr_c1:
            res_val = sr_prox.get("nearest_resistance")
            dist_res = sr_prox.get("dist_resistance_pct")
            st.metric(
                label="Nearest Resistance Level",
                value=f"₹{res_val:,.1f}" if res_val else "N/A",
                delta=f"{dist_res:+.2f}% away" if dist_res else None,
                delta_color="inverse",
            )
        with sr_c2:
            sup_val = sr_prox.get("nearest_support")
            dist_sup = sr_prox.get("dist_support_pct")
            st.metric(
                label="Nearest Support Level",
                value=f"₹{sup_val:,.1f}" if sup_val else "N/A",
                delta=f"{dist_sup:+.2f}% away" if dist_sup else None,
                delta_color="normal",
            )


# ==============================================================================
# TAB 3: CONDITIONAL SCENARIOS
# ==============================================================================
with tab3:
    st.subheader("Explainable Conditional Market Scenarios")
    st.caption("Conditional IF-THEN market pathways for planning and risk framing. Not guaranteed predictions.")

    scenarios = bias_data.get("scenarios", {})
    s_cols = st.columns(3)

    # Bullish Scenario
    with s_cols[0]:
        bull = scenarios.get("BULLISH", {})
        st.markdown(
            f"""
            <div style="background-color: #064e3b; padding: 14px; border-radius: 6px; border-top: 4px solid #22c55e; margin-bottom: 12px; color: #ecfdf5;">
                <div style="font-weight: bold; font-size: 1.1em; color: #6ee7b7;">🟢 BULLISH SCENARIO</div>
                <div style="font-size: 0.9em; margin-top: 4px;">{bull.get('title', 'Upside Breakout Path')}</div>
                <div style="font-size: 0.85em; margin-top: 4px;"><strong>Breakout Level:</strong> ₹{bull.get('breakout_level', 0.0):,.1f}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("**Trigger Conditions:**")
        for t in bull.get("trigger_conditions", []):
            st.write(f"• {t}")
        st.markdown("**Confirmation Requirements:**")
        for c in bull.get("confirmation_requirements", []):
            st.write(f"• {c}")
        st.markdown("**Invalidating Criteria:**")
        for inv in bull.get("invalidating_conditions", []):
            st.write(f"• {inv}")

    # Bearish Scenario
    with s_cols[1]:
        bear = scenarios.get("BEARISH", {})
        st.markdown(
            f"""
            <div style="background-color: #7f1d1d; padding: 14px; border-radius: 6px; border-top: 4px solid #ef4444; margin-bottom: 12px; color: #fef2f2;">
                <div style="font-weight: bold; font-size: 1.1em; color: #fca5a5;">🔴 BEARISH SCENARIO</div>
                <div style="font-size: 0.9em; margin-top: 4px;">{bear.get('title', 'Downside Breakdown Path')}</div>
                <div style="font-size: 0.85em; margin-top: 4px;"><strong>Breakdown Level:</strong> ₹{bear.get('breakdown_level', 0.0):,.1f}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("**Trigger Conditions:**")
        for t in bear.get("trigger_conditions", []):
            st.write(f"• {t}")
        st.markdown("**Confirmation Requirements:**")
        for c in bear.get("confirmation_requirements", []):
            st.write(f"• {c}")
        st.markdown("**Invalidating Criteria:**")
        for inv in bear.get("invalidating_conditions", []):
            st.write(f"• {inv}")

    # Neutral Scenario
    with s_cols[2]:
        neut = scenarios.get("NEUTRAL", {})
        bounds = neut.get("range_bounds", {})
        st.markdown(
            f"""
            <div style="background-color: #78350f; padding: 14px; border-radius: 6px; border-top: 4px solid #f59e0b; margin-bottom: 12px; color: #fffbeb;">
                <div style="font-weight: bold; font-size: 1.1em; color: #fde68a;">🟡 NEUTRAL / RANGE SCENARIO</div>
                <div style="font-size: 0.9em; margin-top: 4px;">{neut.get('title', 'Consolidation & Theta Decay')}</div>
                <div style="font-size: 0.85em; margin-top: 4px;"><strong>Bounds:</strong> ₹{bounds.get('lower_bound', 0.0):,.0f} - ₹{bounds.get('upper_bound', 0.0):,.0f}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        st.markdown("**Trigger Conditions:**")
        for t in neut.get("trigger_conditions", []):
            st.write(f"• {t}")
        st.markdown("**Confirmation Requirements:**")
        for c in neut.get("confirmation_requirements", []):
            st.write(f"• {c}")
        st.markdown("**Invalidating Criteria:**")
        for inv in neut.get("invalidating_conditions", []):
            st.write(f"• {inv}")


# ==============================================================================
# TAB 4: EVIDENCE & HISTORICAL LOGS
# ==============================================================================
with tab4:
    st.subheader("Explainable Evidence & Historical Prediction Logs")

    ev_c1, ev_c2 = st.columns(2)
    with ev_c1:
        st.markdown("#### 🟢 Bullish Evidence Confluence")
        bull_ev = bias_data.get("bullish_evidence", [])
        if bull_ev:
            for b in bull_ev:
                st.success(f"• {b}")
        else:
            st.info("No strong bullish evidence detected.")

    with ev_c2:
        st.markdown("#### 🔴 Bearish & Conflicting Signals")
        bear_ev = bias_data.get("bearish_evidence", [])
        conf_ev = bias_data.get("conflicting_evidence", [])
        all_bear = bear_ev + conf_ev
        if all_bear:
            for b in all_bear:
                st.warning(f"• {b}")
        else:
            st.info("No significant bearish friction identified.")

    st.markdown("---")
    st.markdown("#### 📜 Historical Bias Snapshots & Prediction Audit")
    if bias_history and "snapshots" in bias_history and bias_history["snapshots"]:
        hist_df = pd.DataFrame(bias_history["snapshots"])
        st.dataframe(
            hist_df[[
                "id",
                "symbol",
                "timeframe",
                "bias_classification",
                "combined_score",
                "heuristic_conviction",
                "coverage_pct",
                "reference_price",
                "evaluation_timestamp",
            ]],
            use_container_width=True,
        )
    else:
        st.info("No previous historical bias records found in database.")
