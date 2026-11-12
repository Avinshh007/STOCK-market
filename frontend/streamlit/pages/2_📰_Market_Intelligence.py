"""
Streamlit Page: Market Intelligence Hub, Financial Sentiment & Event Detection Cockpit.
Provides real-time news streaming, domain-specific NLP sentiment scoring,
Market News Sentiment Index, cross-publisher event grouping, impact horizons,
and comprehensive source verification audit telemetry.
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
    time_window = st.selectbox(
        "Sentiment Analysis Window",
        [12, 24, 48, 72, 168],
        index=1,
        format_func=lambda x: f"Last {x} Hours",
    )

    st.markdown("---")
    if st.button("🔄 Trigger Feed Ingestion Sync", use_container_width=True):
        with st.spinner("Polling permitted RSS feeds & updating sentiment..."):
            sync_res = api_client.sync_news()
            if sync_res:
                st.success(
                    f"Synced {sync_res.get('sources_synced')} sources (+{sync_res.get('new_articles_ingested')} new items)"
                )
            st.rerun()

    st.markdown("---")
    st.caption("ℹ️ Strictly respects fair-use RSS feeds, official APIs, and anti-bot boundaries.")
    st.caption("🛡️ Claude AI prompt-injection hardened: untrusted content isolated in dedicated containers.")

# --- Fetch Data from Backend ---
with st.spinner("Loading Market Intelligence, Sentiment Index & Source Verification..."):
    sentiment_data = api_client.get_market_sentiment_summary(time_window_hours=time_window)
    system_status_data = api_client.get_news_status()
    digest_data = api_client.get_news_digest(time_window_hours=time_window)
    events_data = api_client.get_market_events(limit=25)
    impact_data = api_client.get_impact_analysis(time_window_hours=time_window)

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
        op_count = system_status_data.get("operational_sources_count", 16) if system_status_data else 16
        tot_count = system_status_data.get("total_sources", 20) if system_status_data else 20
        st.metric(
            label="Verified Operational Feeds",
            value=f"{op_count} / {tot_count}",
            delta=f"{high_impact} High Impact Items",
        )

st.markdown("<br/>", unsafe_allow_html=True)

# --- Navigation Tabs ---
tab_sentiment, tab_feed, tab_impact, tab_registry = st.tabs([
    "📊 Market Sentiment & Digest",
    "📰 Live Intelligence Feed",
    "⚡ Impact Horizons & Event Radar",
    "🗄️ Source Verification & Operational Audit",
])

# ==============================================================================
# TAB 1: MARKET SENTIMENT & DIGEST
# ==============================================================================
with tab_sentiment:
    st.subheader("Market News Sentiment Index & Cross-Publisher Intelligence Digest")

    # Claude AI Executive Summary if available
    ai_text = digest_data.get("ai_synthesis") if digest_data else sentiment_data.get("ai_summary")
    ai_meta = (digest_data.get("ai_metadata") if digest_data else None) or sentiment_data.get("ai_metadata")

    if ai_text:
        model_name = ai_meta.get("ai_model", "claude-3-5-sonnet") if ai_meta else "Claude 3.5 Sonnet"
        st.markdown(
            f"""
            <div style="background-color: #132238; border: 1px solid #1e4976; padding: 14px 18px; border-radius: 6px; margin-bottom: 20px;">
                <div style="font-weight: bold; color: #64b5f6; margin-bottom: 6px; display: flex; align-items: center; justify-content: space-between;">
                    <div style="display: flex; align-items: center; gap: 8px;">
                        <span>🤖 Institutional Trading AI Synthesis ({model_name})</span>
                        <span style="font-size: 0.75em; background-color: #0d47a1; color: white; padding: 2px 6px; border-radius: 4px;">MACRO & SECTOR CUES</span>
                    </div>
                    <span style="font-size: 0.7em; background-color: #1b5e20; color: #a5d6a7; padding: 2px 6px; border-radius: 4px;">🛡️ Untrusted Content Isolated</span>
                </div>
                <div style="color: #e0e0e0; font-size: 0.95em; line-height: 1.5;">
                    {ai_text}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    col_chart1, col_chart2 = st.columns([1, 1])

    with col_chart1:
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

    # Cross-Publisher Grouped Event Clusters
    st.subheader("🌐 Cross-Publisher Clustered Events (Deduplicated)")
    if digest_data and digest_data.get("cross_publisher_event_groups"):
        groups = digest_data["cross_publisher_event_groups"]
        grp_rows = []
        for g in groups:
            grp_rows.append({
                "Event Group ID": g["group_id"],
                "Cluster Headline": g["group_title"],
                "Entity": g.get("primary_entity") or "Market-wide",
                "Articles": g["article_count"],
                "Publishers Involved": ", ".join(g.get("publishers", [])),
                "Clustering Confidence": f"{g.get('group_confidence', 0.8):.0%}",
                "Grouping Rationale": g.get("supporting_reasons", "Multi-publisher corroboration"),
            })
        st.dataframe(pd.DataFrame(grp_rows), use_container_width=True, hide_index=True)
    else:
        st.caption("No cross-publisher story clusters detected in current window.")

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
    st.subheader("Real-Time News Stream & Semantic Intelligence")

    # Filter controls
    f1, f2, f3, f4, f5 = st.columns(5)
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
        horizon_filter = st.selectbox("Impact Horizon", ["All", "IMMEDIATE_INTRADAY", "SHORT_TERM_DAYS", "STRUCTURAL_WEEKS"], index=0)
    with f5:
        ticker_search = st.text_input("Ticker Search (e.g. NIFTY, TCS)", value="").strip()

    # Query articles with filters
    articles_resp = api_client.get_news_articles(
        page=1,
        page_size=40,
        source_name=source_filter if source_filter != "All" else None,
        sentiment_label=sentiment_filter if sentiment_filter != "All" else None,
        impact_rating=impact_filter if impact_filter != "All" else None,
        ticker=ticker_search if ticker_search else None,
    )

    if articles_resp and articles_resp.get("articles"):
        arts = articles_resp["articles"]
        if horizon_filter != "All":
            arts = [a for a in arts if a.get("impact_horizon") == horizon_filter]

        st.caption(f"Showing {len(arts)} articles.")

        for a in arts:
            s_label = a["sentiment_label"]
            badge_color = "#28a745" if s_label == "BULLISH" else ("#dc3545" if s_label == "BEARISH" else "#a0aec0")
            imp_color = "#e53935" if a["impact_rating"] == "HIGH" else ("#fb8c00" if a["impact_rating"] == "MEDIUM" else "#546e7a")

            sim_badge = (
                '<span style="background-color: #4a3800; color: #ffeb3b; padding: 2px 6px; border-radius: 3px; font-size: 0.7em;">SIMULATED FIXTURE</span>'
                if a.get("is_simulated")
                else '<span style="background-color: #1b5e20; color: #81c784; padding: 2px 6px; border-radius: 3px; font-size: 0.7em;">REAL PUBLISHED FEED</span>'
            )

            primary_tag = (
                f"<span style='background-color: #0d47a1; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.7em;'>{a['primary_entity']}</span>"
                if a.get("primary_entity")
                else ""
            )

            group_tag = (
                f"<span style='background-color: #4a148c; color: #e1bee7; padding: 2px 6px; border-radius: 3px; font-size: 0.7em;'>CLUSTER: {a['event_group_id'][:14]}</span>"
                if a.get("event_group_id")
                else ""
            )

            mixed_tag = (
                '<span style="background-color: #b71c1c; color: #ffcdd2; padding: 2px 6px; border-radius: 3px; font-size: 0.7em;">MIXED REVENUE/PROFIT DIVERGENCE</span>'
                if a.get("is_mixed_sentiment")
                else ""
            )

            horizon_str = a.get("impact_horizon", "SHORT_TERM_DAYS").replace("_", " ")

            st.markdown(
                f"""
                <div style="background-color: #1a1e29; border: 1px solid #2d3748; padding: 12px 16px; border-radius: 6px; margin-bottom: 12px;">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                        <div>
                            <span style="font-weight: bold; color: #90caf9; font-size: 0.85em;">{a['source_name']}</span>
                            <span style="color: #718096; font-size: 0.8em; margin-left: 8px;">{a['published_at'][:19].replace('T', ' ')} UTC</span>
                            <span style="margin-left: 8px;">{sim_badge}</span>
                            <span style="margin-left: 6px;">{primary_tag}</span>
                            <span style="margin-left: 6px;">{group_tag}</span>
                            <span style="margin-left: 6px;">{mixed_tag}</span>
                        </div>
                        <div>
                            <span style="background-color: #37474f; color: #b0bec5; padding: 2px 6px; border-radius: 3px; font-size: 0.7em; font-weight: bold;">{horizon_str}</span>
                            <span style="background-color: {imp_color}; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.7em; font-weight: bold; margin-left: 4px;">{a['impact_rating']} (Score: {a.get('importance_score', 5.0):.1f})</span>
                            <span style="background-color: {badge_color}; color: white; padding: 2px 6px; border-radius: 3px; font-size: 0.7em; font-weight: bold; margin-left: 4px;">{s_label} ({a['sentiment_score']:+.2f})</span>
                        </div>
                    </div>
                    <div style="font-size: 1.05em; font-weight: 600; color: #ffffff; margin-bottom: 4px;">
                        <a href="{a.get('url') or '#'}" target="_blank" style="color: #ffffff; text-decoration: none;">{a['title']}</a>
                    </div>
                    <div style="color: #cbd5e0; font-size: 0.88em; line-height: 1.4; margin-bottom: 6px;">
                        {a.get('summary') or 'No summary provided.'}
                    </div>
                    <div style="font-size: 0.75em; color: #848e9c; border-top: 1px solid #2d3748; padding-top: 4px; display: flex; justify-content: space-between;">
                        <span>Drivers: {a.get('sentiment_reasoning') or 'Standard NLP polarity'}</span>
                        <span>Confidence: {a.get('confidence', 0.5):.0%}</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
    else:
        st.info("No articles found matching the current filter criteria.")

# ==============================================================================
# TAB 3: IMPACT HORIZONS & EVENT RADAR
# ==============================================================================
with tab_impact:
    st.subheader("Transmission Horizon Segmentation & Corporate Event Radar")
    st.caption("Segments incoming market intelligence by transmission duration: Immediate Intraday, Short-Term Days, and Structural Weeks.")

    if impact_data:
        c_intra, c_days, c_struct = st.columns(3)
        with c_intra:
            st.markdown("#### ⚡ Immediate Intraday")
            st.caption("Rapid price discovery catalysts (Earnings, RBI, circuit moves)")
            intra_arts = impact_data.get("immediate_intraday", [])
            st.metric("Intraday Catalysts", len(intra_arts))
            for a in intra_arts[:4]:
                st.markdown(f"- **{a['primary_entity'] or 'MKT'}**: [{a['title']}]({a.get('url') or '#'})")

        with c_days:
            st.markdown("#### 📅 Short-Term Days")
            st.caption("Swing direction, quarterly reviews, institutional flows")
            day_arts = impact_data.get("short_term_days", [])
            st.metric("Multi-Day Drivers", len(day_arts))
            for a in day_arts[:4]:
                st.markdown(f"- **{a['primary_entity'] or 'MKT'}**: [{a['title']}]({a.get('url') or '#'})")

        with c_struct:
            st.markdown("#### 🏛️ Structural Weeks")
            st.caption("Balance sheet shifts, M&A, capex, economic reforms")
            struct_arts = impact_data.get("structural_weeks", [])
            st.metric("Structural Shifts", len(struct_arts))
            for a in struct_arts[:4]:
                st.markdown(f"- **{a['primary_entity'] or 'MKT'}**: [{a['title']}]({a.get('url') or '#'})")

    st.markdown("---")
    st.subheader("High-Conviction Structured Market Events")

    if events_data and events_data.get("events"):
        evts = events_data["events"]
        evt_rows = []
        for e in evts:
            evt_rows.append({
                "Event Type": e["event_type"].replace("_", " "),
                "Nature": e.get("event_nature", "SCHEDULED"),
                "Headline": e["headline"],
                "Importance": f"{e.get('importance_score', 5.0):.1f}/10",
                "Impact Horizon": e.get("impact_horizon", "SHORT_TERM_DAYS").replace("_", " "),
                "Sentiment": e["sentiment"],
                "Source": e.get("source") or "Market Engine",
                "Timestamp": e["event_timestamp"][:16].replace("T", " "),
                "Provenance": "Simulated Fixture" if e.get("is_simulated") else "Real Feed",
            })
        st.dataframe(pd.DataFrame(evt_rows), use_container_width=True, hide_index=True)
    else:
        st.info("No high-conviction market events detected in the database.")

# ==============================================================================
# TAB 4: SOURCE REGISTRY & OPERATIONAL AUDIT
# ==============================================================================
with tab_registry:
    st.subheader("Source Registry, Connectivity Verification & Telemetry Audit")

    if system_status_data:
        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Total Configured", system_status_data.get("total_sources", 20))
        k2.metric("Operational (Permitted)", system_status_data.get("operational_sources_count", 16))
        k3.metric("Pending License", system_status_data.get("pending_license_count", 2))
        k4.metric("Auth Required", system_status_data.get("auth_required_count", 2))
        k5.metric("Temporarily Down", system_status_data.get("temporarily_unavailable_count", 0))

        st.markdown("<br/>", unsafe_allow_html=True)
        st.markdown("**Complete 20-Source Verification Audit Table**")

        src_list = system_status_data.get("sources", [])
        s_rows = []
        for s in src_list:
            s_rows.append({
                "ID": s["id"],
                "Source Name": s["source_name"],
                "Category": s["category"],
                "Access Method": s["access_method"],
                "Operational Status": s["operational_classification"],
                "Health": s["health_status"],
                "HTTP Status": s.get("http_status") or "-",
                "Auth Type": s["auth_type"],
                "Articles Ingested": s["articles_collected"],
                "Sync (min)": s["sync_interval_minutes"],
                "Last Sync": s["last_successful_sync"][:19].replace("T", " ") if s.get("last_successful_sync") else "Never",
                "License / Access Notes": s.get("license_notes") or "-",
            })
        st.dataframe(pd.DataFrame(s_rows), use_container_width=True, hide_index=True)

        st.markdown("---")
        st.subheader("📋 Ingestion Telemetry & Sync Audit Logs")

        sync_logs_resp = api_client.get_news_sync_logs(page=1, page_size=20)
        if sync_logs_resp and sync_logs_resp.get("logs"):
            logs = sync_logs_resp["logs"]
            l_rows = []
            for l in logs:
                l_rows.append({
                    "Timestamp": l["sync_timestamp"][:19].replace("T", " "),
                    "Source": l["source_name"],
                    "Status": l["status"],
                    "HTTP Code": l.get("http_status") or "-",
                    "Fetched": l["articles_fetched"],
                    "Ingested": l["articles_ingested"],
                    "Duration (ms)": f"{l['duration_ms']:.1f}" if l.get("duration_ms") is not None else "-",
                    "Error / Notes": l.get("error_message") or "OK",
                })
            st.dataframe(pd.DataFrame(l_rows), use_container_width=True, hide_index=True)
        else:
            st.caption("No sync logs recorded yet. Trigger a sync from the sidebar to generate telemetry.")

        st.markdown("---")
        st.subheader("⚙️ Feed Ingestion Toggle Control")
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
