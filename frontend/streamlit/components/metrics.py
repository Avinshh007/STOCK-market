"""
Metric card renderer components.
"""

from typing import Optional
import streamlit as st


def render_status_pill(status: str) -> str:
    """Formats status with appropriate color tag."""
    color_map = {
        "healthy": "#28a745",
        "operational": "#28a745",
        "ready": "#17a2b8",
        "degraded": "#ffc107",
        "offline": "#dc3545",
        "unhealthy": "#dc3545",
    }
    color = color_map.get(status.lower(), "#6c757d")
    return f"<span style='color: white; background-color: {color}; padding: 3px 8px; border-radius: 12px; font-size: 0.85em; font-weight: 500;'>{status.upper()}</span>"


def render_system_metrics(
    system_status: str,
    active_modules: int,
    total_modules: int,
    db_connected: bool,
    db_latency: Optional[float] = None,
) -> None:
    """Renders top-level KPIs in a 4-column layout."""
    m1, m2, m3, m4 = st.columns(4)

    with m1:
        st.metric(
            label="System Health",
            value=system_status.capitalize(),
            delta="Normal" if system_status == "healthy" else "Alert",
        )

    with m2:
        st.metric(
            label="Module Availability",
            value=f"{active_modules} / {total_modules}",
            delta=f"{round((active_modules / total_modules) * 100)}% Ready" if total_modules else "0%",
        )

    with m3:
        st.metric(
            label="Database Engine",
            value="SQLite (Active)" if db_connected else "Disconnected",
            delta=f"{db_latency} ms" if db_latency is not None and db_latency >= 0 else "Offline",
        )

    with m4:
        st.metric(
            label="Risk Gate Safety",
            value="Armed & Enforced",
            delta="Pre-Trade Guard Active",
            delta_color="normal",
        )
