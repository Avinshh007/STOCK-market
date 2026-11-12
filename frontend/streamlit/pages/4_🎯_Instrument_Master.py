"""
Streamlit Page: Instrument Master Catalog & Search.
"""

import streamlit as st
import pandas as pd
from frontend.streamlit.config import APP_TITLE
from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_header

st.set_page_config(
    page_title=f"{APP_TITLE} — Instrument Master",
    page_icon="🎯",
    layout="wide",
)

render_header("Instrument Master — Equities, Indices, Futures & Options")

if not api_client.check_connection():
    st.error("Backend service is offline. Please start FastAPI.")
    st.stop()

# Query Instrument Status
status_data = api_client.get_instrument_status()

# Metrics Row
if status_data:
    m1, m2, m3, m4, m5 = st.columns(5)
    with m1:
        st.metric("Total Instruments", f"{status_data.get('total_instruments', 0):,}")
    with m2:
        st.metric("Stocks (EQ)", f"{status_data.get('stocks_count', 0):,}")
    with m3:
        st.metric("Indices", f"{status_data.get('indices_count', 0):,}")
    with m4:
        st.metric("Futures", f"{status_data.get('futures_count', 0):,}")
    with m5:
        st.metric("Options", f"{status_data.get('options_count', 0):,}")

    last_sync = status_data.get("last_refreshed_at")
    last_sync_str = last_sync[:19].replace("T", " ") if last_sync else "Baseline Loaded"
    st.caption(f"**Sync Status:** `{status_data.get('status', 'idle').upper()}` | **Last Refreshed:** `{last_sync_str}`")

st.markdown("---")

# Refresh Controls & Search Filters
col_search, col_refresh = st.columns([3, 1])

with col_refresh:
    st.subheader("🔄 Refresh Master")
    if st.button("Download & Sync Upstox Master", type="secondary", use_container_width=True):
        with st.spinner("Downloading and indexing Upstox instrument master..."):
            refresh_res = api_client.refresh_instruments()
            if refresh_res and refresh_res.get("success"):
                st.success(f"{refresh_res.get('message')}")
                st.rerun()
            elif refresh_res:
                st.warning(f"{refresh_res.get('message')}")
                st.rerun()
            else:
                st.error("Failed to trigger instrument master refresh.")

with col_search:
    st.subheader("🔍 Search Tradable Instruments")
    q_col, t_col, e_col = st.columns([3, 1, 1])

    with q_col:
        search_query = st.text_input("Symbol or Company Name", placeholder="e.g. NIFTY, RELIANCE, TCS")
    with t_col:
        asset_filter = st.selectbox("Asset Type", ["All", "STOCK", "INDEX", "FUTURE", "OPTION"])
    with e_col:
        exchange_filter = st.selectbox("Exchange", ["All", "NSE", "BSE", "MCX"])

# Execute Query
if search_query and search_query.strip():
    search_results = api_client.search_instruments(
        query=search_query.strip(),
        asset_type=asset_filter,
        exchange=exchange_filter,
        limit=100,
    )
    if search_results and search_results.get("instruments"):
        instruments = search_results["instruments"]
        st.success(f"Found {len(instruments)} matching instrument(s)")

        df = pd.DataFrame(instruments)
        cols_to_show = [
            "tradingsymbol",
            "name",
            "asset_type",
            "exchange",
            "instrument_key",
            "lot_size",
            "tick_size",
            "strike",
            "expiry",
        ]
        display_df = df[cols_to_show].rename(
            columns={
                "tradingsymbol": "Symbol",
                "name": "Company / Underlying",
                "asset_type": "Type",
                "exchange": "Exchange",
                "instrument_key": "Instrument Key",
                "lot_size": "Lot Size",
                "tick_size": "Tick Size",
                "strike": "Strike",
                "expiry": "Expiry",
            }
        )
        st.dataframe(display_df, use_container_width=True, hide_index=True)

        # Instrument details inspector
        with st.expander("🔬 View Detailed Instrument Specification"):
            selected_sym = st.selectbox("Select Instrument to Inspect", [i["tradingsymbol"] for i in instruments])
            selected_inst = next((i for i in instruments if i["tradingsymbol"] == selected_sym), None)
            if selected_inst:
                st.json(selected_inst)
    else:
        st.info(f"No instruments found matching '{search_query}'.")
else:
    # Show paginated default catalog
    paginated = api_client.get_instruments(
        page=1,
        page_size=25,
        asset_type=asset_filter,
        exchange=exchange_filter,
    )
    if paginated and paginated.get("instruments"):
        st.caption(f"Showing first {len(paginated['instruments'])} of {paginated.get('total', 0)} total instruments:")
        df = pd.DataFrame(paginated["instruments"])
        cols_to_show = ["tradingsymbol", "name", "asset_type", "exchange", "instrument_key", "lot_size", "tick_size"]
        st.dataframe(df[cols_to_show], use_container_width=True, hide_index=True)
