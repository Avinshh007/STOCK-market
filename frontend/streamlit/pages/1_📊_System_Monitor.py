"""
Streamlit Page: System Diagnostics & Module Monitoring.
"""

import streamlit as st
import pandas as pd
from frontend.streamlit.config import APP_TITLE, PAGE_ICON
from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_header

st.set_page_config(
    page_title=f"{APP_TITLE} — System Monitor",
    page_icon="📊",
    layout="wide",
)

render_header("System Health & Subsystem Diagnostics")

# Connection check
if not api_client.check_connection():
    st.error("Backend service is offline. Please start FastAPI.")
    st.stop()

detailed = api_client.get_detailed_health()
if detailed:
    col1, col2, col3, col4 = st.columns(4)
    db = detailed.get("database", {})

    with col1:
        st.metric("System Uptime", f"{detailed.get('uptime_seconds', 0):.1f} s")
    with col2:
        st.metric("DB Latency", f"{db.get('latency_ms', 0):.2f} ms")
    with col3:
        st.metric("DB Dialect", str(db.get("dialect", "sqlite")).upper())
    with col4:
        st.metric("Active Modules", str(detailed.get("active_modules_count", 22)))

    st.markdown("### 🔌 Subsystem Diagnostics")
    details = detailed.get("details", {})
    st.json(
        {
            "environment": detailed.get("environment"),
            "version": detailed.get("version"),
            "database_connected": db.get("connected"),
            "database_name": db.get("database_name"),
            "flags": details,
        }
    )

st.markdown("### 📋 Module Registry & Heartbeats")
modules = api_client.get_modules()
if modules:
    categories = sorted(list(set(m["category"] for m in modules)))
    selected_cat = st.selectbox("Filter by Category", ["All"] + categories)

    filtered_modules = (
        modules if selected_cat == "All" else [m for m in modules if m["category"] == selected_cat]
    )

    df = pd.DataFrame(filtered_modules)
    st.dataframe(
        df[["module_number", "module_name", "category", "status", "version", "last_heartbeat"]],
        use_container_width=True,
        hide_index=True,
    )
