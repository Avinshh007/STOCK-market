"""
Phase 12A — Operational Monitoring & Observability Dashboard.
Aggregates and visualizes the 14 operational dimensions for production readiness:
System Health, Database WAL & Backups, Scheduler Jobs, Risk Safety, and Network Telemetry.
"""

import streamlit as st
import pandas as pd
from datetime import datetime
from frontend.streamlit.api_client import api_client

st.set_page_config(
    page_title="Operational Monitoring & Observability",
    page_icon="🔭",
    layout="wide",
)

st.title("🔭 Operational Monitoring & Observability")
st.caption("Phase 12A Production Readiness — System Telemetry, Database Backups & Operational Reliability")

# Top controls
col_ctl1, col_ctl2 = st.columns([6, 1])
with col_ctl2:
    if st.button("🔄 Refresh Data", use_container_width=True):
        st.rerun()

# Fetch Monitoring Dashboard Data
dash = api_client.get_monitoring_dashboard()

if not dash:
    st.error("⚠️ Unable to connect to the backend monitoring dashboard service. Ensure FastAPI is running on `http://127.0.0.1:8000`.")
    st.stop()

overall_status = dash.get("overall_status", "UNKNOWN")
warnings = dash.get("warnings", [])

# Overall Status Banner
if overall_status == "OPERATIONAL":
    st.success(f"✅ **SYSTEM STATUS: OPERATIONAL** — All subsystems running normally within safety parameters. ({dash.get('timestamp')[:19]})")
elif overall_status == "DEGRADED":
    st.warning(f"⚠️ **SYSTEM STATUS: DEGRADED** — System operational with non-critical warnings or scheduled job alerts. ({dash.get('timestamp')[:19]})")
else:
    st.error(f"🚨 **SYSTEM STATUS: CRITICAL** — Critical safety controls tripped or subsystem disconnected. ({dash.get('timestamp')[:19]})")

if warnings:
    with st.expander(f"⚠️ Active Operational Notices ({len(warnings)})", expanded=True):
        for w in warnings:
            st.warning(f"• {w}")

# Top Metric Cards
db_info = dash.get("database", {})
sched_info = dash.get("scheduler", {})
risk_info = dash.get("risk_and_safety", {})
disk_info = dash.get("host_disk_usage", {})
backups_info = dash.get("database_backups", {})

m1, m2, m3, m4, m5 = st.columns(5)
with m1:
    st.metric(
        "Engine & Journal",
        f"{db_info.get('engine', 'sqlite').upper()} / {db_info.get('journal_mode', 'WAL')}",
        delta=f"{db_info.get('latency_ms', 0.0)} ms latency",
        delta_color="normal",
    )
with m2:
    st.metric(
        "DB Size & Disk Free",
        f"{db_info.get('size_mb', 0.0)} MB",
        delta=f"{disk_info.get('free_gb', 0.0)} GB disk free",
        delta_color="normal",
    )
with m3:
    sched_run = "RUNNING" if sched_info.get("is_running") else "STOPPED"
    st.metric(
        "Operational Scheduler",
        sched_run,
        delta=f"{sched_info.get('registered_jobs_count', 0)} Active Jobs",
        delta_color="normal",
    )
with m4:
    st.metric(
        "Exposure Utilization",
        f"{risk_info.get('exposure_utilization_pct', 0.0)}%",
        delta=f"₹{risk_info.get('current_total_exposure', 0.0):,.0f} open",
        delta_color="inverse" if risk_info.get('exposure_utilization_pct', 0.0) > 80 else "normal",
    )
with m5:
    kill_eng = "ENGAGED" if risk_info.get("kill_switch_active") else "NORMAL"
    st.metric(
        "Kill Switch Guardrail",
        kill_eng,
        delta="SAFE" if not risk_info.get("kill_switch_active") else "TRIPPED",
        delta_color="normal" if not risk_info.get("kill_switch_active") else "inverse",
    )

st.divider()

# Tab Navigation
tab1, tab2, tab3, tab4 = st.tabs([
    "🗄️ Database & Backups",
    "⚙️ System & Network Telemetry",
    "⏰ Scheduler & Background Jobs",
    "📊 Market Feeds & Provenance",
])

# =========================================================================
# TAB 1: DATABASE & BACKUPS
# =========================================================================
with tab1:
    st.subheader("Database Reliability & Automated Backup Management")
    st.caption("SQLite Write-Ahead Logging (WAL) Mode, PRAGMA Integrity Checks & Online Disaster Recovery")

    col_db1, col_db2 = st.columns([1, 1])
    with col_db1:
        st.markdown("##### 🗄️ Database Architecture & PRAGMAs")
        db_details = {
            "Storage Engine": db_info.get("engine", "sqlite"),
            "Journal Mode": db_info.get("journal_mode", "WAL"),
            "Synchronous Mode": db_info.get("synchronous", 1),
            "Busy Timeout": f"{db_info.get('busy_timeout_ms', 5000)} ms",
            "Foreign Keys Enforced": "Enabled" if db_info.get("foreign_keys") else "Disabled",
            "Database File": db_info.get("file_path", "data/market_analyzer.db"),
            "Database Size": f"{db_info.get('size_mb', 0.0)} MB ({db_info.get('size_bytes', 0):,} bytes)",
            "WAL File Active": "Yes" if db_info.get("wal_exists") else "No (Merged)",
        }
        st.table(pd.DataFrame(list(db_details.items()), columns=["Property", "Value"]))

    with col_db2:
        st.markdown("##### 📦 Automated Backup Policy & Controls")
        st.info(
            f"**Scheduled Backup Policy:** Every trading day at 17:00 IST (Mon-Fri).\n\n"
            f"• **Retention Days:** {backups_info.get('retention_days', 30)} days\n\n"
            f"• **Max Backups Retained:** {backups_info.get('max_count', 50)} snapshots\n\n"
            f"• **Online Backup Method:** Atomic SQLite page copy (`sqlite3.backup`)\n\n"
            f"• **Integrity Verification:** Automated SHA-256 hash & `PRAGMA integrity_check;`"
        )

        with st.form("manual_backup_form"):
            backup_label = st.text_input("Manual Backup Label (Optional)", placeholder="e.g. pre_migration")
            op_token = st.text_input("Operator Session Token (Required for Backup Trigger)", type="password")
            submit_backup = st.form_submit_button("💾 Create Database Backup Now")

            if submit_backup:
                if not op_token.strip():
                    st.error("Operator session token is required to create a backup.")
                else:
                    with st.spinner("Generating atomic database backup..."):
                        b_res = api_client.create_database_backup(label=backup_label, token=op_token.strip())
                        if b_res and b_res.get("status") == "success":
                            st.success(f"✅ Backup created successfully: `{b_res.get('backup_filename')}` ({b_res.get('size_mb')} MB). Integrity check: {b_res.get('integrity_check')}")
                        else:
                            st.error(f"Failed to create backup: {b_res}")

    st.markdown("##### 📋 Backup Inventory & Disaster Recovery")
    backups_list = api_client.list_database_backups()
    if backups_list:
        df_backups = pd.DataFrame(backups_list)
        df_backups["size_mb"] = df_backups["size_bytes"].apply(lambda s: f"{round(s / (1024*1024), 2)} MB")
        st.dataframe(
            df_backups[["filename", "size_mb", "created_at"]],
            use_container_width=True,
            hide_index=True,
        )

        col_v1, col_v2 = st.columns([1, 1])
        with col_v1:
            st.markdown("###### 🔍 Verify Backup File Integrity")
            sel_backup_v = st.selectbox("Select Backup to Verify", options=[b["filename"] for b in backups_list], key="v_sel")
            if st.button("Verify Integrity", key="btn_verify"):
                with st.spinner("Executing PRAGMA integrity_check..."):
                    v_res = api_client.verify_backup_integrity(sel_backup_v)
                    if v_res and v_res.get("is_healthy"):
                        st.success(f"✅ Backup `{sel_backup_v}` is valid and uncorrupted! SHA-256: `{v_res.get('sha256')}`")
                    else:
                        st.error(f"❌ Backup verification failed: {v_res}")

        with col_v2:
            st.markdown("###### 🔄 Restore Database from Backup (ADMIN Only)")
            sel_backup_r = st.selectbox("Select Backup to Restore", options=[b["filename"] for b in backups_list], key="r_sel")
            admin_token = st.text_input("ADMIN Operator Token", type="password", key="admin_restore_tok")
            confirm_restore = st.checkbox("I understand this will replace active database tables with this backup snapshot.")
            if st.button("⚠️ Restore Selected Backup", key="btn_restore", type="primary"):
                if not confirm_restore:
                    st.error("Please check the confirmation box before restoring.")
                elif not admin_token.strip():
                    st.error("ADMIN token is required for restoration.")
                else:
                    with st.spinner("Restoring database and performing post-restore integrity check..."):
                        r_res = api_client.restore_database_backup(sel_backup_r, token=admin_token.strip())
                        if r_res and r_res.get("status") == "restored":
                            st.success(f"✅ Database successfully restored from `{sel_backup_r}`! Pre-restore snapshot created: `{r_res.get('pre_restore_snapshot')}`.")
                        else:
                            st.error(f"Restore failed: {r_res}")
    else:
        st.info("No backups found in the backup directory yet. Click 'Create Database Backup Now' above to generate one.")

# =========================================================================
# TAB 2: SYSTEM & NETWORK TELEMETRY
# =========================================================================
with tab2:
    st.subheader("System Architecture & Network Independence")
    st.caption("Verifies network flexibility, CORS security, WebSocket pipelines, and host resource utilization.")

    col_n1, col_n2 = st.columns([1, 1])
    with col_n1:
        st.markdown("##### 🌐 Network Configuration & Binding")
        backend_info = dash.get("backend", {})
        frontend_info = dash.get("frontend", {})
        net_details = {
            "Environment": backend_info.get("environment", "development").upper(),
            "Backend Version": backend_info.get("version", "0.1.0"),
            "Backend Host Binding": backend_info.get("host", "127.0.0.1"),
            "Backend Port": backend_info.get("port", 8000),
            "Frontend Port": frontend_info.get("port", 8501),
            "Frontend API Base URL": frontend_info.get("api_base_url", "http://127.0.0.1:8000"),
            "WebSocket Streaming URL": frontend_info.get("ws_base_url", "ws://127.0.0.1:8000/api/v1/market/ws"),
            "Debug Mode": "Enabled" if backend_info.get("debug") else "Disabled",
        }
        st.table(pd.DataFrame(list(net_details.items()), columns=["Configuration", "Setting"]))

        st.markdown("##### 🛡️ CORS Allowed Origins")
        origins = frontend_info.get("allowed_origins", [])
        for o in origins:
            st.code(o)

    with col_n2:
        st.markdown("##### 💻 Host Resource Telemetry")
        st.metric(
            "Disk Space Usage",
            f"{disk_info.get('used_gb', 0.0)} GB / {disk_info.get('total_gb', 0.0)} GB",
            delta=f"{disk_info.get('percent_used', 0.0)}% Used",
            delta_color="inverse" if disk_info.get('percent_used', 0.0) > 85 else "normal",
        )
        st.progress(float(disk_info.get("percent_used", 0.0)) / 100.0)

        ws_info = dash.get("websocket", {})
        st.markdown("##### ⚡ WebSocket Connection Manager")
        ws_details = {
            "Active WebSocket Clients": ws_info.get("active_connections", 0),
            "Feed Generator Status": ws_info.get("feed_status", "disconnected").upper(),
            "Feed Running": "Yes" if ws_info.get("feed_running") else "No",
            "Last Tick Broadcast": ws_info.get("last_tick_at", "None"),
        }
        st.table(pd.DataFrame(list(ws_details.items()), columns=["Metric", "Value"]))

        st.markdown("##### 🚨 System & API Errors (Last 24 Hours)")
        st.metric("Total Error Audit Events (24h)", dash.get("api_errors_24h", 0))

# =========================================================================
# TAB 3: SCHEDULER & BACKGROUND JOBS
# =========================================================================
with tab3:
    st.subheader("Operational Scheduler & Background Job Automation")
    st.caption("APScheduler multi-process coordination, non-overlapping execution locks, and job execution logs.")

    col_s1, col_s2, col_s3 = st.columns(3)
    with col_s1:
        st.metric("Scheduler State", "RUNNING" if sched_info.get("is_running") else "STOPPED")
    with col_s2:
        st.metric("Market Session", "OPEN" if sched_info.get("market_session_open") else "CLOSED", delta=sched_info.get("market_session_message"))
    with col_s3:
        st.metric("Failed Jobs (24h)", dash.get("failed_jobs_24h", 0), delta_color="inverse" if dash.get("failed_jobs_24h", 0) > 0 else "normal")

    st.markdown("##### 📋 Registered Operational Jobs")
    jobs = sched_info.get("jobs", [])
    if jobs:
        df_jobs = pd.DataFrame(jobs)
        st.dataframe(
            df_jobs[["job_id", "job_name", "trigger_type", "schedule_description", "is_enabled", "next_run_time", "last_status", "execution_count"]],
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.info("No registered operational jobs found.")

    recent_failed = dash.get("recent_failed_jobs", [])
    if recent_failed:
        st.markdown("##### ⚠️ Recent Job Failures")
        st.dataframe(pd.DataFrame(recent_failed), use_container_width=True, hide_index=True)

# =========================================================================
# TAB 4: MARKET FEEDS & PROVENANCE
# =========================================================================
with tab4:
    st.subheader("Market Data Feed Health & Provenance Audit")
    st.caption("Ensures zero synthetic substitution without disclosure and monitors catalog health.")

    data_fresh = dash.get("data_freshness", {})
    inst_info = dash.get("instrument_master", {})
    news_info = dash.get("news_intelligence", {})

    col_m1, col_m2 = st.columns([1, 1])
    with col_m1:
        st.markdown("##### 📡 Market Feed & Candle Freshness")
        feed_metrics = {
            "Feed Freshness Status": data_fresh.get("status", "UNKNOWN"),
            "Feed Data Provenance": data_fresh.get("provenance", "SIMULATED"),
            "Latest Candle Timestamp": data_fresh.get("last_candle_timestamp", "None"),
        }
        st.table(pd.DataFrame(list(feed_metrics.items()), columns=["Indicator", "Current State"]))

        st.markdown("##### 📰 News Intelligence Engine")
        news_metrics = {
            "Total Ingested Articles": news_info.get("total_articles", 0),
            "Articles Ingested Today": news_info.get("articles_today", 0),
            "Analysis LLM": news_info.get("claude_model", "None"),
            "Sentiment Processing": news_info.get("sentiment_engine", "ACTIVE"),
        }
        st.table(pd.DataFrame(list(news_metrics.items()), columns=["Metric", "Value"]))

    with col_m2:
        st.markdown("##### 🎯 Authoritative Instrument Master")
        inst_metrics = {
            "Total Tradable Instruments": inst_info.get("total_instruments", 0),
            "Active Tradable Instruments": inst_info.get("active_instruments", 0),
            "Cash Equities & Indices": inst_info.get("equity_count", 0),
            "Derivative Contracts (F&O)": inst_info.get("derivative_count", 0),
            "Master Health": inst_info.get("status", "HEALTHY"),
        }
        st.table(pd.DataFrame(list(inst_metrics.items()), columns=["Category", "Count"]))

        st.markdown("##### 📈 Paper Trading Open Positions")
        st.metric(
            "Active Simulated Positions",
            dash.get("active_simulated_positions", 0),
            delta=f"₹{dash.get('simulated_open_exposure', 0.0):,.2f} Open Exposure",
        )
