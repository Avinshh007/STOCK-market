"""
ORM models for Market Monitoring, Daily Automation & Intelligence Operations (Module 17 & 18).
Stores Daily Market Reports (Morning Briefs, EOD Summaries),
Trading Journal entries for hypothetical trade review,
and background Scheduler Job Execution Logs.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column,
    Integer,
    String,
    Boolean,
    DateTime,
    Float,
    Text,
    Index,
)
from backend.app.core.database import Base


class DailyMarketReport(Base):
    """
    Persistent daily market intelligence reports (Morning Brief and EOD Summary).
    Preserves structured JSON analytics, rendered markdown briefs, and provenance disclosures.
    """

    __tablename__ = "daily_market_reports"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(String(36), unique=True, nullable=False, index=True)
    session_date = Column(String(10), nullable=False, index=True)  # YYYY-MM-DD in Asia/Kolkata
    report_type = Column(String(30), nullable=False, index=True)    # MORNING_BRIEF, EOD_SUMMARY
    headline = Column(String(255), nullable=False)
    content_markdown = Column(Text, nullable=False)
    structured_payload_json = Column(Text, nullable=False, default="{}")
    provenance = Column(String(20), default="SIMULATED", nullable=False)  # REAL, SIMULATED, MIXED, UNKNOWN
    symbols = Column(String(100), default="NIFTY 50, BANK NIFTY", nullable=False)
    generated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    operator = Column(String(50), default="SYSTEM_SCHEDULER", nullable=False)


class TradingJournalEntry(Base):
    """
    Audit journal for hypothetical trade reviews and market observations.
    Strictly segregated from live broker executions with explicit is_hypothetical=True guardrails.
    """

    __tablename__ = "trading_journal_entries"

    id = Column(Integer, primary_key=True, index=True)
    entry_id = Column(String(36), unique=True, nullable=False, index=True)
    session_date = Column(String(10), nullable=False, index=True)  # YYYY-MM-DD in Asia/Kolkata
    symbol = Column(String(50), nullable=False, index=True)
    direction = Column(String(10), nullable=False)  # LONG, SHORT
    status = Column(String(30), default="PROPOSED", nullable=False, index=True)  # PROPOSED, ACTIVE_PAPER, CLOSED_PAPER, INVALIDATED, DISCARDED
    is_hypothetical = Column(Boolean, default=True, nullable=False)
    provenance = Column(String(20), default="SIMULATED", nullable=False)

    proposed_entry_price = Column(Float, nullable=False)
    executed_entry_price = Column(Float, nullable=True)
    stop_loss_price = Column(Float, nullable=False)
    target_price = Column(Float, nullable=False)
    exit_price = Column(Float, nullable=True)

    quantity = Column(Integer, nullable=False)
    lot_size = Column(Integer, default=1, nullable=False)

    entry_time = Column(DateTime, nullable=True)
    exit_time = Column(DateTime, nullable=True)
    exit_reason = Column(String(50), nullable=True)  # TARGET, STOP_LOSS, SESSION_SQUARE_OFF, INVALIDATED, DISCRETIONARY_EXIT
    realized_pnl = Column(Float, nullable=True)
    return_pct = Column(Float, nullable=True)

    risk_assessment_id = Column(String(36), nullable=True, index=True)
    bias_snapshot_id = Column(Integer, nullable=True, index=True)
    bias_score_at_entry = Column(Float, nullable=True)
    bias_classification_at_entry = Column(String(50), nullable=True)

    technical_setup_notes = Column(Text, nullable=True)
    lessons_learned = Column(Text, nullable=True)
    tags = Column(String(255), nullable=True)

    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)


class SchedulerJobExecutionLog(Base):
    """
    Immutable audit trail for operational background scheduler jobs.
    Records duration, completion status, error details, and telemetry across runs.
    """

    __tablename__ = "scheduler_job_execution_logs"

    id = Column(Integer, primary_key=True, index=True)
    execution_id = Column(String(36), unique=True, nullable=False, index=True)
    job_id = Column(String(50), nullable=False, index=True)
    job_name = Column(String(100), nullable=False)
    status = Column(String(30), nullable=False, index=True)  # RUNNING, SUCCESS, FAILED, SKIPPED_HOLIDAY, SKIPPED_MARKET_CLOSED, SKIPPED_LOCK, SKIPPED_FEED_DISCONNECTED
    triggered_by = Column(String(50), default="SCHEDULED", nullable=False)  # SCHEDULED, OPERATOR, MANUAL_API
    started_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    completed_at = Column(DateTime, nullable=True)
    duration_ms = Column(Float, nullable=True)
    items_processed = Column(Integer, default=0, nullable=False)
    result_summary = Column(Text, nullable=True)
    error_message = Column(Text, nullable=True)
    worker_id = Column(String(100), nullable=True)
