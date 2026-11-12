"""
Reusable Streamlit UI header component.
"""

import streamlit as st
from frontend.streamlit.config import APP_TITLE, PAGE_ICON


def render_header(subtitle: str = "Trading Intelligence Platform") -> None:
    """Renders the top branding header with navigation and environment cues."""
    col1, col2 = st.columns([4, 1])

    with col1:
        st.title(f"{PAGE_ICON} {APP_TITLE}")
        st.caption(f"**Professional Personal Intelligence** | {subtitle}")

    with col2:
        st.markdown(
            """
            <div style="text-align: right; padding-top: 15px;">
                <span style="background-color: #0f5132; color: #d1e7dd; padding: 4px 8px; border-radius: 4px; font-size: 0.8em; font-weight: bold;">
                    v0.1.0-DEV
                </span>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.divider()
