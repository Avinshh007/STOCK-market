"""
Streamlit Page: Market Intelligence Hub, Financial Sentiment & Event Detection Cockpit.
Provides real-time news streaming, domain-specific NLP sentiment scoring,
Market News Sentiment Index, corporate/macro event detection, and source registry health.
"""

from typing import List, Dict, Any, Optional
from datetime import datetime
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px

from frontend.streamlit.config import APP_TITLE
from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_header

st.set_page_config(
    page_title=f"{APP_TITLE} — Market Intelligence & Sentiment Hub",
    page_icon="📰",
    layout="wide",
)

render_header("Market Intelligence Hub — Financial Sentiment & Event Detection")

if not api_client.check_connection():
    st.error("🚨 Backend service is offline. Please start FastAPI.")
    st.stop()

# --- Top Sidebar Controls ---
with st.sidebar:
    st.header("⚙️ News Intelligence Controls")
    time_window = st.selectbox("Sentiment Analysis Window", [12, 24, 48, 72, 168], index=1, format_func=lambda x: f"Last {x} Hours")
    
    st.markdown("---")
    if st.button("🔄 Trigger Feed Ingestion Sync", use_container_width=True):
        with st.spinner("Polling permitted RSS feeds & updating sentiment..."):
            sync_res = api_client.sync_news()
            if sync_res:
                st.success(f"Synced {sync_res.get('sources_synced')} sources (+{sync_res.get('new_articles_ingested')} new items)")
            st.rerun()

    st.markdown("---")
    st.caption("ℹ️ Strictly respects fair-use RSS feeds, official APIs, and anti-bot boundaries.")

# --- Fetch Data from Backend ---
with st.spinner("Loading Market Intelligence, Sentiment Index & Event Radar..."):
    sentiment_data = api_client.get_market_sentiment_summary(time_window_hours=time_window)
    sources_data = api_client.get_news_sources()
    events_data = api_client.get_market_events(limit=25)

# --- Top KPI Metrics Cards ---
if sentiment_data:
    sent_idx = sentiment_data.get("market_sentiment_index", 0.0)
    verdict = sentiment_data.get("sentiment_verdict", "NEUTRAL")
    total_arts = sentiment_data.get("total_articles_analyzed", 0)
    bull_pct = sentiment_data.get("bullish_pct", 0.0)
    bear_pct = sentiment_data.get("bearish_pct", 0.0)
    high_impact = sentiment_data.get("high_impact_news_count", 0)

    verdict_color = "#28a745" if verdict == "BULLISH" else ("#dc3545" if verdict == "BEARISH" else "#ffc107")

    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        st.markdown(
            f"""
            <div style="background-color: #1e222d; padding: 10px 14px; border-radius: 6px; text-align: center; border-left: 4px solid {verdict_color};">
                <span style="font-size: 0.75em; color: #848e9c;">MARKET SENTIMENT INDEX</span><br/>
                <span style="font-size: 1.5em; font-weight: bold; color: {verdict_color};">{sent_idx:+.1f}</span>
                <span style="font-size: 0.85em; font-weight: bold; color: {verdict_color};">({verdict})</span>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with m2:
        st.metric(
            label="Analyzed Articles",
            value=f"{total_arts:,}",
            delta=f"Window: {time_window}h",
        )
    with m3:
        st.metric(
            label="Bullish Sentiment",
            value=f"{bull_pct:.1f}%",
            delta=f"{sentiment_data.get('neutral_pct', 0.0):.1f}% Neutral",
        )
    with m4:
        st.metric(
            label="Bearish Sentiment",
            value=f"{bear_pct:.1f}%",
            delta_color="inverse",
            delta=f"Net: {bull_pct - bear_pct:+.1f}%",
        )
    with m5:
        total_src = sources_data.get("total_sources", 20) if sources_data else 20
        op_src = sources_data.get("operational_sources", 16) if sources_data else 16
        st.metric(
            label="Operational Feeds",
            value=f"{op_src} / {total_src}",
            delta=f"{high_impact} High Impact",
        )

st.markdown("<br/>", unsafe_allow_html=True)

# --- Navigation Tabs ---
tab_sentiment, tab_feed, tab_events, tab_registry = st.tabs([
    "📊 Market Sentiment Radar",
    "📰 Live News & Intelligence Feed",
    "⚡ Event Detection Radar",
    "🗄️ Source Registry & Operational Health",
])

# ==============================================================================
# TAB 1: MARKET SENTIMENT RADAR
# ==============================================================================
with tab_sentiment:
    st.subheader("Market News Sentiment Index & Entity Leadership")

    # Claude AI Executive Summary if available
    if sentiment_data and sentiment_data.get("ai_summary"):
        st.markdown(
            f"""
            <div style="background-color: #132238; border: 1px solid #1e4976; padding: 14px 18px; border-radius: 6px; margin-bottom: 20px;">
                <div style="font-weight: bold; color: #64b5f6; margin-bottom: 6px; display: flex; align-items: center; gap: 8px;">
                    <span>🤖 Claude AI Financial Intelligence Synthesis</span>
                    <span style="font-size: 0.75em; background-color: #0d47a1; color: white; padding: 2px 6px; border-radius: 4px;">MACRO & SECTOR CUES</span>
                </div>
                <div style="color: #e0e0e0; font-size: 0.95em; line-height: 1.5;">
                    {sentiment_data.get('ai_summary')}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    col_chart1, col_chart2 = st.columns([1, 1])

    with col_chart1:
        # Donut Chart of Sentiment Breakdown
        if sentiment_data:
            fig_donut = go.Figure(
                data=[
                    go.Pie(
                        labels=["Bullish", "Bearish", "Neutral"],
                        values=[
                            sentiment_data.get("bullish_pct", 0),
                            sentiment_data.get("bearish_pct", 0),
                            sentiment_data.get("neutral_pct", 0),
                        ],
                        hole=0.55,
                        marker_colors=["#28a745", "#dc3545", "#a0aec0"],
                        textinfo="label+percent",
                    )
                ]
            )
            fig_donut.update_layout(
                title="Sentiment Distribution Across Financial News",
                template="plotly_dark",
                height=320,
                margin=dict(l=20, r=20, t=40, b=20),
            )
            st.plotly_chart(fig_donut, use_container_width=True)

    with col_chart2:
        # Sentiment Index Gauge
        if sentiment_data:
            idx_val = sentiment_data.get("market_sentiment_index", 0.0)
            fig_gauge = go.Figure(
                go.Indicator(
                    mode="gauge+number",
                    value=idx_val,
                    domain={"x": [0, 1], "y": [0, 1]},
                    title={"text": "Market News Sentiment Index (-100 to +100)", "font": {"size": 15}},
                    gauge={
                        "axis": {"range": [-100, 100], "tickwidth": 1},
                        "bar": {"color": "#ffd600"},
                        "steps": [
                            {"range": [-100, -25], "color": "rgba(220, 53, 69, 0.4)"},
                            {"range": [-25, 25], "color": "rgba(160, 174, 192, 0.2)"},
                            {"range": [25, 100], "color": "rgba(40, 167, 69, 0.4)"},
                        ],
                        "threshold": {
                            "line": {"color": "white", "width": 3},
                            "thickness": 0.75,
                            "value": idx_val,
                        },
                    },
                )
            )
            fig_gauge.update_layout(
                template="plotly_dark",
                height=320,
                margin=dict(l=30, r=30, t=40, b=20),
            )
            st.plotly_chart(fig_gauge, use_container_width=True)

    # Ticker Sentiment Leaderboard
    st.subheader("🎯 Ticker & Entity Sentiment Breakdown")
    col_bull, col_bear = st.columns(2)

    with col_bull:
        st.markdown("**🟢 Leading Bullish Entities (Positive Catalyst)**")
        top_bull = sentiment_data.get("top_bullish_tickers", []) if sentiment_data else []
        if top_bull:
            bull_rows = []
            for t in top_bull:
                bull_rows.append({
                    "Symbol": t["ticker"],
                    "Mentions": t["mention_count"],
                    "Sentiment Score": f"{t['avg_sentiment_score']:+.2f}",
                    "Bullish Stories": t["bullish_articles"],
                    "Bearish Stories": t["bearish_articles"],
                })
            st.dataframe(pd.DataFrame(bull_rows), use_container_width=True, hide_index=True)
        else:
            st.caption("No distinctly bullish tickers in selected time window.")

    with col_bear:
        st.markdown("**🔴 Leading Bearish Entities (Headwinds / Selling Watch)**")
        top_bear = sentiment_data.get("top_bearish_tickers", []) if sentiment_data else []
        if top_bear:
            bear_rows = []
            for t in top_bear:
                bear_rows.append({
                    "Symbol": t["ticker"],
                    "Mentions": t["mention_count"],
                    "Sentiment Score": f"{t['avg_sentiment_score']:+.2f}",
                    "Bullish Stories": t["bullish_articles"],
                    "Bearish Stories": t["bearish_articles"],
                })
            st.dataframe(pd.DataFrame(bear_rows), use_container_width=True, hide_index=True)
        else:
            st.caption("No distinctly bearish tickers in selected time window.")

# ==============================================================================
# TAB 2: LIVE NEWS & INTELLIGENCE FEED
# ==============================================================================
with tab_feed:
    st.subheader("Real-Time News Stream & Semantic Classification")

    # Filter controls
    f1, f2, f3, f4 = st.columns(4)
    with f1:
        source_filter = st.selectbox(
            "Filter Publisher",
            ["All", "Moneycontrol", "Economic Times Markets", "Business Standard", "Mint / Livemint", "CNBC-TV18", "NDTV Profit", "Financial Express", "Reuters India"],
            index=0,
        )
    with f2:
        sentiment_filter = st.selectbox("Sentiment Filter", ["All", "BULLISH", "BEARISH", "NEUTRAL"], index=0)
    with f3:
        impact_filter = st.selectbox("Impact Filter", ["All", "HIGH", "MEDIUM", "LOW"], index=0)
    with f4:
        ticker_search = st.text_input("Ticker Search (e.g. NIFTY, TCS)", value="").strip()

    # Query articles with filters
    articles_resp = api_client.get_news_articles(
        page=1,
        page_size=30,
        source_name=source_filter if source_filter != "All" else None,
        sentiment_label=sentiment_filter if sentiment_filter != "All" else None,
        impact_rating=impact_filter if impact_filter != "All" else None,
        ticker=ticker_search if ticker_search else None,
    )

    if articles_resp and articles_resp.get("articles"):
        arts = articles_resp["articles"]
        st.caption(f"Showing {len(arts)} of {articles_resp.get('total_articles', 0)} matching articles.")

        for a in arts:
            # Color and badges
            s_label = a["sentiment_label"]
            badge_color = "#28a745" if s_label == "BULLISH" else ("#dc3545" if s_label == "BEARISH" else "#a0aec0")
            imp_color = "#e53935" if a["impact_rating"] == "HIGH" else ("#fb8c00" if a["impact_rating"] == "MEDIUM" else "#546e7a")
            
            sim_badge = (
                '<span style="background-color: #4a3800; color: #ffeb3b; padding: 2px 6px; border-radius: 3px; font-size: 0.7em;">SIMULATED FIXTURE</span>'
                if a.get("is_simulated")
                else '<span style="background-color: #1b5e20; color: #81c784; padding: 2px 6px; border-radius: 3px; font-size: 0.7em;">PUBLISHED FEED</span>'
            )

            primary_tag = f"<span style='background-color: #0d47a1; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.7em;'>{a['primary_entity']}</span>" if a.get("primary_entity") else ""

            # Card container
            st.markdown(
                f"""
                <div style="background-color: #1a1e29; border: 1px solid #2d3748; padding: 12px 16px; border-radius: 6px; margin-bottom: 12px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                        <div>
                            <span style="font-weight: bold; color: #90caf9; font-size: 0.85em;">{a['source_name']}</span>
                            <span style="color: #718096; font-size: 0.8em; margin-left: 8px;">{a['published_at'][:19].replace('T', ' ')} UTC</span>
                            <span style="margin-left: 8px;">{sim_badge}</span>
                            <span style="margin-left: 6px;">{primary_tag}</span>
                        </div>
                        <div>
                            <span style="background-color: {imp_color}; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.7em; font-weight: bold;">{a['impact_rating']} IMPACT</span>
                            <span style="background-color: {badge_color}; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.7em; font-weight: bold; margin-left: 6px;">{s_label} ({a['sentiment_score']:+.2f})</span>
                        </div>
                    </div>
                    <div style="font-size: 1.05em; font-weight: 600; color: #ffffff; margin-bottom: 4px;">
                        <a href="{a.get('url') or '#'}" target="_blank" style="color: #ffffff; text-decoration: none;">{a['title']}</a>
                    </div>
                    <div style="color: #cbd5e0; font-size: 0.88em; line-height: 1.4;">
                        {a.get('summary') or 'No summary provided.'}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.info("No articles found matching the current filter criteria.")

# ==============================================================================
# TAB 3: EVENT DETECTION RADAR
# ==============================================================================
with tab_events:
    st.subheader("Structured Corporate & Macroeconomic Event Radar")
    st.caption("Identifies high-impact market catalysts: corporate earnings releases, central bank decisions, SEBI circulars, and institutional bulk deals.")

    if events_data and events_data.get("events"):
        evts = events_data["events"]
        evt_rows = []
        for e in evts:
            evt_rows.append({
                "Event Type": e["event_type"].replace("_", " "),
                "Headline": e["headline"],
                "Impact": e["impact_level"],
                "Sentiment": e["sentiment"],
                "Source": e.get("source") or "Market Engine",
                "Timestamp": e["event_timestamp"][:16].replace("T", " "),
                "Simulated": "Yes (Fixture)" if e.get("is_simulated") else "No (Live)",
            })
        st.dataframe(pd.DataFrame(evt_rows), use_container_width=True, hide_index=True)
    else:
        st.info("No high-conviction market events detected in the database.")

# ==============================================================================
# TAB 4: SOURCE REGISTRY & OPERATIONAL HEALTH
# ==============================================================================
with tab_registry:
    st.subheader("Market Intelligence Source Registry & Actual Operational Status")
    st.info(
        """
        **Operational Transparency**: A source's entry in the registry reflects configuration and technical metadata. 
        Its **Operational Status** reflects true real-time connection state (`OPERATIONAL` for public RSS/APIs, `PENDING_LICENSE` 
        for exchange feeds requiring commercial vendor contracts, or `AUTH_REQUIRED` for subscription endpoints).
        """
    )

    if sources_data and sources_data.get("sources"):
        src_list = sources_data["sources"]
        s_rows = []
        for s in src_list:
            s_rows.append({
                "ID": s["id"],
                "Source Name": s["source_name"],
                "Category": s["category"],
                "Access Method": s["access_method"],
                "Operational Status": s.get("operational_status", "DISCONNECTED"),
                "Health": s.get("health_status", "IDLE"),
                "Auth Required": "Yes" if s.get("auth_required") else "No",
                "Auth Type": s.get("auth_type", "None"),
                "Articles": s.get("articles_count", 0),
                "Sync (min)": s["sync_interval_minutes"],
                "License / Access Notes": s.get("license_notes") or s.get("notes") or "-",
            })
        st.dataframe(pd.DataFrame(s_rows), use_container_width=True, hide_index=True)

        st.markdown("---")
        st.subheader("⚙️ Source Ingestion Toggle Control")
        with st.expander("Enable / Disable Feed Ingestion"):
            source_map = {f"[{s['id']}] {s['source_name']} ({s['category']})": s for s in src_list}
            selected_choice = st.selectbox("Select Intelligence Source", list(source_map.keys()))
            if selected_choice:
                target_src = source_map[selected_choice]
                current_state = target_src["is_enabled"]
                new_state = st.toggle("Enable Feed Polling", value=current_state)
                if new_state != current_state:
                    if st.button("Apply Status Change"):
                        ok = api_client.toggle_news_source(target_src["id"], new_state)
                        if ok:
                            st.success(f"Source '{target_src['source_name']}' updated to {'Enabled' if new_state else 'Disabled'}!")
                            st.rerun()
                        else:
                            st.error("Failed to update source state.")
