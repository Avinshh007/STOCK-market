"""
Market Analyzer — Streamlit Frontend Application.
Main dashboard and landing page.
"""

import streamlit as st
import pandas as pd
from frontend.streamlit.config import APP_TITLE, PAGE_ICON, BACKEND_API_BASE_URL
from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_header
from frontend.streamlit.components.metrics import render_system_metrics, render_status_pill

# Streamlit Page Setup
st.set_page_config(
    page_title=f"{APP_TITLE} — Dashboard",
    page_icon=PAGE_ICON,
    layout="wide",
    initial_sidebar_state="expanded",
)

# Render Global Header
render_header("Executive Trading Intelligence Cockpit")

# Sidebar
with st.sidebar:
    st.header("⚙️ Control Panel")
    st.info(f"**Backend API URL**\n`{BACKEND_API_BASE_URL}`")
    
    if st.button("🔄 Refresh Data", use_container_width=True):
        st.rerun()

    st.markdown("---")
    st.markdown("### 📋 Navigation Guide")
    st.markdown(
        """
        - **Overview**: System state & module registry
        - **📊 System Monitor**: Latency, DB, heartbeats
        - **📰 Market Intelligence**: News & source feeds
        - **🔑 Upstox Authentication**: OAuth session & status
        - **🎯 Instrument Master**: Equities, F&O search
        - **📈 Market Data Monitor**: Multi-timeframe charts & live feed
        - **📊 Technical Analysis**: Indicators, S/R, Pivots & Patterns
        - **🎯 Options Analytics**: Option Chain, Greeks, OI & Max Pain
        """
    )
    st.markdown("---")
    st.caption("AntiGravity Trading Platform v0.1.0")

# Fetch Backend Data
is_connected = api_client.check_connection()

if not is_connected:
    st.error(
        f"""
        🚨 **Backend Service Disconnected!**
        
        Unable to communicate with the FastAPI backend at `{BACKEND_API_BASE_URL}`.
        Please verify that the backend server is running:
        ```bash
        python -m uvicorn backend.app.main:app --host localhost --port 8000 --reload
        ```
        Or configure `BACKEND_API_BASE_URL` in your `.env` or shell environment.
        """
    )
    st.stop()

# Query Detailed Health and Overview
detailed_health = api_client.get_detailed_health()
overview = api_client.get_system_overview()

if overview and detailed_health:
    db_info = detailed_health.get("database", {})
    render_system_metrics(
        system_status=overview.get("system_status", "healthy"),
        active_modules=overview.get("operational_modules", 22),
        total_modules=overview.get("total_modules", 22),
        db_connected=db_info.get("connected", False),
        db_latency=db_info.get("latency_ms", 0.0),
    )

    st.markdown("### 🏛️ 22 Core Architecture Modules")
    st.caption("Modular, decoupled architecture ready for institutional trading intelligence.")

    modules = overview.get("modules", [])
    if modules:
        df = pd.DataFrame(modules)
        # Select and format columns
        display_df = df[["module_number", "module_name", "category", "status", "version", "description"]]
        display_df.columns = ["#", "Module Name", "Category", "Status", "Version", "Description"]
        st.dataframe(
            display_df,
            use_container_width=True,
            hide_index=True,
        )

    # Architectural Blueprint Breakdown
    st.markdown("---")
    col_a, col_b = st.columns(2)

    with col_a:
        st.subheader("🛡️ Trading Safety & Order Gate")
        st.markdown(
            """
            - **Strict Separation**: Order execution is isolated from research and dashboard analytics.
            - **Pre-Trade Risk Gate**: All future real and paper orders pass through an independent risk verification gate.
            - **Data Integrity**: Real and simulated data are strictly partitioned. No mock data is presented as real.
            """
        )

    with col_b:
        st.subheader("🌐 Market Intelligence Hub")
        st.markdown(
            """
            - **Multi-Source Ingestion**: Indian News, International News, Global Cues, and Official NSE Feeds.
            - **Source Registry**: All feeds respect paywalls, rate limits, and access controls with automated error tracking.
            - **AI Summarization**: Claude API integration for verified fact synthesis without halluncination.
            """
        )

else:
    st.warning("Awaiting system telemetry from backend...")
