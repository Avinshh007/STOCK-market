"""
Streamlit Page: Market Intelligence Hub & Source Registry.
"""

import streamlit as st
import pandas as pd
from frontend.streamlit.config import APP_TITLE
from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_header

st.set_page_config(
    page_title=f"{APP_TITLE} — Market Intelligence Hub",
    page_icon="📰",
    layout="wide",
)

render_header("Market Intelligence Hub — Permitted Source Registry")

if not api_client.check_connection():
    st.error("Backend service is offline. Please start FastAPI.")
    st.stop()

st.markdown(
    """
    The **Market Intelligence Hub** coordinates multi-source news collection, duplicate story detection,
    sector and instrument matching, and AI headline summarization using Claude API.
    
    *All sources strictly respect access methods, licensing terms, and anti-bot boundaries.*
    """
)

# Fetch Source Registry
registry_data = api_client.get_intelligence_sources()

if registry_data:
    sources = registry_data.get("sources", [])
    categories = registry_data.get("categories", [])
    total_sources = registry_data.get("total_sources", 0)
    enabled_sources = registry_data.get("enabled_sources", 0)

    # Top metrics
    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Total Configured Sources", total_sources)
    with c2:
        st.metric("Active / Enabled Sources", enabled_sources)
    with c3:
        st.metric("Covered Categories", len(categories))

    st.markdown("---")

    col_filter, col_toggle = st.columns([2, 2])
    with col_filter:
        selected_category = st.selectbox("Filter Sources by Category", ["All"] + categories)

    filtered = (
        sources
        if selected_category == "All"
        else [s for s in sources if s["category"] == selected_category]
    )

    if filtered:
        df = pd.DataFrame(filtered)
        display_df = df[
            [
                "id",
                "source_name",
                "category",
                "access_method",
                "is_enabled",
                "sync_interval_minutes",
                "reliability_score",
                "notes",
            ]
        ]
        display_df.columns = [
            "ID",
            "Source Name",
            "Category",
            "Access Method",
            "Enabled",
            "Sync (min)",
            "Reliability",
            "Description",
        ]
        st.dataframe(display_df, use_container_width=True, hide_index=True)

    # Source Toggle Control
    st.markdown("### ⚙️ Source Configuration Control")
    with st.expander("Toggle Source Status (Enable / Disable)"):
        source_options = {f"[{s['id']}] {s['source_name']} ({s['category']})": s for s in sources}
        choice = st.selectbox("Select Source", list(source_options.keys()))
        if choice:
            selected_source = source_options[choice]
            current_status = selected_source["is_enabled"]
            new_status = st.toggle("Enable Source in Scheduler", value=current_status)
            if new_status != current_status:
                if st.button("Apply Status Change"):
                    success = api_client.toggle_source(selected_source["id"], new_status)
                    if success:
                        st.success(f"Source '{selected_source['source_name']}' updated to {'Enabled' if new_status else 'Disabled'}!")
                        st.rerun()
                    else:
                        st.error("Failed to update source state.")
else:
    st.info("No sources registered or unable to query backend.")
