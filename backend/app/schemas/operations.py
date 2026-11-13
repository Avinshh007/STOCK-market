"""
Pydantic Schemas for Market Monitoring, Daily Automation & Intelligence Operations (Module 17 & 18).
"""

from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field, ConfigDict


# --- Daily Market Reports (Morning Brief & EOD Summary) ---

class DailyMarketReportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_id: str
    session_date: str
    report_type: str
    headline: str
    content_markdown: str
    structured_payload: Dict[str, Any] = Field(default_factory=dict)
    provenance: str
    symbols: str
    generated_at: datetime
    operator: str


class MorningBriefGenerateRequest(BaseModel):
    force_refresh: bool = False
    symbols: Optional[List[str]] = Field(default=["NIFTY 50", "BANK NIFTY"])


class EODSummaryGenerateRequest(BaseModel):
    force_refresh: bool = False
    symbols: Optional[List[str]] = Field(default=["NIFTY 50", "BANK NIFTY"])


# --- Intraday Monitor ---

class IntradayMonitorStatusResponse(BaseModel):
    timestamp: datetime
    session_open: bool
    session_message: str
    feed_connected: bool
    data_freshness_status: str
    provenance: str
    symbols_monitored: List[str]
    alerts_evaluated_count: int
    alerts_dispatched_count: int
    alerts_expired_count: int
    proposals_assessed_count: int
    proposals_approved_count: int
    journal_entries_logged: int
    last_cycle_duration_ms: float
    health_warnings: List[str] = Field(default_factory=list)


# --- Trading Journal ---

class TradingJournalEntryCreate(BaseModel):
    session_date: Optional[str] = None
    symbol: str
    direction: str  # LONG, SHORT
    proposed_entry_price: float
    executed_entry_price: Optional[float] = None
    stop_loss_price: float
    target_price: float
    quantity: int
    lot_size: int = 1
    risk_assessment_id: Optional[str] = None
    bias_snapshot_id: Optional[int] = None
    bias_score_at_entry: Optional[float] = None
    bias_classification_at_entry: Optional[str] = None
    technical_setup_notes: Optional[str] = None
    tags: Optional[str] = None


class TradingJournalEntryUpdate(BaseModel):
    status: Optional[str] = None  # PROPOSED, ACTIVE_PAPER, CLOSED_PAPER, INVALIDATED, DISCARDED
    executed_entry_price: Optional[float] = None
    exit_price: Optional[float] = None
    exit_time: Optional[datetime] = None
    exit_reason: Optional[str] = None  # TARGET, STOP_LOSS, SESSION_SQUARE_OFF, INVALIDATED, DISCRETIONARY_EXIT
    realized_pnl: Optional[float] = None
    return_pct: Optional[float] = None
    lessons_learned: Optional[str] = None
    tags: Optional[str] = None


class TradingJournalEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    entry_id: str
    session_date: str
    symbol: str
    direction: str
    status: str
    is_hypothetical: bool
    provenance: str
    proposed_entry_price: float
    executed_entry_price: Optional[float] = None
    stop_loss_price: float
    target_price: float
    exit_price: Optional[float] = None
    quantity: int
    lot_size: int
    entry_time: Optional[datetime] = None
    exit_time: Optional[datetime] = None
    exit_reason: Optional[str] = None
    realized_pnl: Optional[float] = None
    return_pct: Optional[float] = None
    risk_assessment_id: Optional[str] = None
    bias_snapshot_id: Optional[int] = None
    bias_score_at_entry: Optional[float] = None
    bias_classification_at_entry: Optional[str] = None
    technical_setup_notes: Optional[str] = None
    lessons_learned: Optional[str] = None
    tags: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class TradingJournalSummary(BaseModel):
    total_trades: int
    open_positions: int
    closed_trades: int
    winning_trades: int
    losing_trades: int
    win_rate_pct: float
    total_realized_pnl: float
    profit_factor: float
    average_return_pct: float
    best_trade_pnl: float
    worst_trade_pnl: float
    disclaimer: str = "ALL ENTRIES ARE HYPOTHETICAL SIMULATED PAPER ASSESSMENTS. NO REAL BROKER ORDERS."


# --- Operational Scheduler Jobs ---

class SchedulerJobItem(BaseModel):
    job_id: str
    job_name: str
    trigger_type: str
    schedule_description: str
    is_enabled: bool
    next_run_time: Optional[datetime] = None
    last_status: Optional[str] = None
    last_run_time: Optional[datetime] = None
    execution_count: int = 0


class SchedulerJobExecutionLogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    execution_id: str
    job_id: str
    job_name: str
    status: str
    triggered_by: str
    started_at: datetime
    completed_at: Optional[datetime] = None
    duration_ms: Optional[float] = None
    items_processed: int
    result_summary: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    worker_id: Optional[str] = None


# --- System Operations Health ---

class OperationsHealthSummary(BaseModel):
    status: str  # HEALTHY, DEGRADED, CRITICAL
    timestamp: datetime
    database: Dict[str, Any]
    scheduler: Dict[str, Any]
    market_feed: Dict[str, Any]
    data_freshness: Dict[str, Any]
    safety_controls: Dict[str, Any]
    recent_job_failures: int
    alerts_today: int
    warnings: List[str] = Field(default_factory=list)


# --- Database Backup & Restore (Phase 12A) ---

class BackupCreateRequest(BaseModel):
    label: Optional[str] = Field(default=None, description="Optional descriptive label for the backup")


class BackupVerifyRequest(BaseModel):
    backup_filename: str = Field(..., description="Filename of the backup to verify")


class BackupRestoreRequest(BaseModel):
    backup_filename: str = Field(..., description="Filename of the backup to restore")


class BackupItemResponse(BaseModel):
    filename: str
    file_path: str
    size_bytes: int
    size_mb: float
    created_at: str


# --- Operational Monitoring & Observability Dashboard (Phase 12A) ---

class MonitoringDashboardResponse(BaseModel):
    timestamp: datetime
    overall_status: str  # OPERATIONAL, DEGRADED, CRITICAL
    backend: Dict[str, Any]
    frontend: Dict[str, Any]
    database: Dict[str, Any]
    scheduler: Dict[str, Any]
    websocket: Dict[str, Any]
    data_freshness: Dict[str, Any]
    instrument_master: Dict[str, Any]
    news_intelligence: Dict[str, Any]
    failed_jobs_24h: int
    recent_failed_jobs: List[Dict[str, Any]] = Field(default_factory=list)
    api_errors_24h: int
    host_disk_usage: Dict[str, Any]
    database_backups: Dict[str, Any]
    active_simulated_positions: int
    simulated_open_exposure: float
    risk_and_safety: Dict[str, Any]
    warnings: List[str] = Field(default_factory=list)
