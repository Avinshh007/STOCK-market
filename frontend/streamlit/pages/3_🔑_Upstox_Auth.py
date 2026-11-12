"""
Streamlit Page: Upstox Authentication & Session Management.
"""

import streamlit as st
from datetime import datetime, timezone
from frontend.streamlit.config import APP_TITLE
from frontend.streamlit.api_client import api_client
from frontend.streamlit.components.header import render_header

st.set_page_config(
    page_title=f"{APP_TITLE} — Upstox Authentication",
    page_icon="🔑",
    layout="wide",
)

render_header("Upstox Broker Authentication & OAuth2 Session")

if not api_client.check_connection():
    st.error("Backend service is offline. Please start FastAPI.")
    st.stop()

# Query Upstox Auth Status
auth_status = api_client.get_upstox_status()
auth_url_data = api_client.get_upstox_auth_url()

st.markdown(
    """
    **Market Analyzer** connects securely to your Upstox account via the official Upstox OAuth2 flow.
    *Access tokens are encrypted at rest using AES-256 Fernet cryptography and never displayed in plaintext.*
    """
)

# Status Cards
col1, col2, col3, col4 = st.columns(4)

is_auth = auth_status.get("is_authenticated", False) if auth_status else False
is_exp = auth_status.get("is_expired", True) if auth_status else True
user_id = auth_status.get("user_id", "Not Connected") if auth_status else "Not Connected"
user_name = auth_status.get("user_name", "") if auth_status else ""
secs_remaining = auth_status.get("seconds_remaining", 0) if auth_status else 0
masked_token = auth_status.get("token_masked", "None") if auth_status else "None"

with col1:
    st.metric(
        "Connection Status",
        "Active" if (is_auth and not is_exp) else "Disconnected",
        delta="Authenticated" if (is_auth and not is_exp) else "Offline",
        delta_color="normal" if (is_auth and not is_exp) else "inverse",
    )

with col2:
    st.metric("User ID", user_id or "N/A")

with col3:
    hours_left = round(secs_remaining / 3600, 1)
    st.metric("Token Validity", f"{hours_left} hrs" if (is_auth and not is_exp) else "Expired")

with col4:
    st.metric("Token Mask", masked_token)

st.markdown("---")

col_actions, col_guide = st.columns([3, 2])

with col_actions:
    st.subheader("🔐 Session Controls")

    if is_auth and not is_exp:
        st.success(f"Connected as **{user_name or user_id}** ({auth_status.get('email', '')})")
        st.info(f"**Expires at:** {auth_status.get('expires_at', 'End of Day')}")

        if st.button("🚪 Terminate Session (Logout)", type="secondary", use_container_width=True):
            if api_client.upstox_logout():
                st.success("Upstox session terminated successfully.")
                st.rerun()
            else:
                st.error("Failed to terminate session.")
    else:
        st.warning("No active Upstox session. Authenticate to enable market data feeds.")

        if auth_url_data:
            auth_url = auth_url_data.get("auth_url")
            configured = auth_url_data.get("client_id_configured", False)
            redirect_uri = auth_url_data.get("redirect_uri", "")

            if not configured:
                st.error("⚠️ `UPSTOX_API_KEY` is not set in `.env`.")

            st.link_button(
                "🚀 Connect to Upstox (Login via Upstox)",
                auth_url,
                type="primary",
                use_container_width=True,
            )

            st.caption(f"**Configured Redirect URI:** `{redirect_uri}`")

    # Manual Callback Code Input
    st.markdown("---")
    st.markdown("#### 🔄 Complete Authorization via Code")
    st.caption("If your browser redirected with an authorization code, paste it below:")
    auth_code_input = st.text_input("Authorization Code (?code=...)", type="password")
    if st.button("Exchange Code for Token"):
        if auth_code_input.strip():
            # Call callback via direct request
            try:
                import requests
                from frontend.streamlit.config import BACKEND_API_BASE_URL
                cb_res = requests.get(f"{BACKEND_API_BASE_URL}/upstox/auth/callback?code={auth_code_input.strip()}")
                if cb_res.status_code == 200:
                    st.success("Authentication successful! Token saved securely.")
                    st.rerun()
                else:
                    st.error(f"Exchange failed: {cb_res.text}")
            except Exception as e:
                st.error(f"Error during exchange: {e}")
        else:
            st.warning("Please enter the code from the redirect URL.")

with col_guide:
    st.subheader("📖 Setup Instructions")
    st.markdown(
        """
        1. Log in to the [Upstox Developer Console](https://account.upstox.com/developer/apps).
        2. Create an App or edit your existing app.
        3. Set the **Redirect URL** to:
           `http://localhost:8000/api/v1/upstox/auth/callback` (or `http://127.0.0.1:8000/api/v1/upstox/auth/callback`)
        4. Copy your **API Key** and **API Secret**.
        5. Populate your `.env` file:
           ```env
           UPSTOX_API_KEY="your-api-key"
           UPSTOX_API_SECRET="your-api-secret"
           UPSTOX_REDIRECT_URI="http://localhost:8000/api/v1/upstox/auth/callback"
           ```
        6. Click **Connect to Upstox** to complete the daily authentication.
        """
    )
