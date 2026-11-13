"""
REST API endpoints for Market Monitoring, Daily Automation & Intelligence Operations (Module 17 & 18).
Provides endpoints for Morning Market Briefs, EOD Summaries, Intraday Monitoring,
Operational Scheduler Job controls, Prediction Accuracy Tracking, and the Daily Trading Journal.
"""

import json
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.app.core.database import get_db
from backend.app.core.security import get_current_operator, require_operator_role
from backend.app.models.operator import OperatorUser
from backend.app.models.operations import (
    DailyMarketReport,
    TradingJournalEntry,
    SchedulerJobExecutionLog,
)
from backend.app.schemas.operations import (
    DailyMarketReportResponse,
    MorningBriefGenerateRequest,
    EODSummaryGenerateRequest,
    IntradayMonitorStatusResponse,
    SchedulerJobItem,
    SchedulerJobExecutionLogResponse,
    TradingJournalEntryCreate,
    TradingJournalEntryUpdate,
    TradingJournalEntryResponse,
    TradingJournalSummary,
    OperationsHealthSummary,
    BackupCreateRequest,
    BackupVerifyRequest,
    BackupRestoreRequest,
    BackupItemResponse,
    MonitoringDashboardResponse,
)
from backend.app.services.operations.morning_prep_service import MorningPrepService
from backend.app.services.operations.eod_summary_service import EODSummaryService
from backend.app.services.operations.intraday_monitor_service import IntradayMonitorService
from backend.app.services.operations.prediction_tracker_service import PredictionTrackerService
from backend.app.services.operations.journal_service import TradingJournalService
from backend.app.services.operations.operations_health_service import OperationsHealthService
from backend.app.services.alerts.alert_scheduler_service import alert_scheduler
from backend.app.services.backup_service import DatabaseBackupService

router = APIRouter(prefix="/operations", tags=["Module 17 & 18 - Operations & Daily Intelligence"])

require_operator = require_operator_role(["ADMIN", "OPERATOR"])


# --- Morning Market Brief ---

@router.get(
    "/morning-brief/latest",
    response_model=DailyMarketReportResponse,
    summary="Get Latest Morning Market Brief",
)
def get_latest_morning_brief(db: Session = Depends(get_db)):
    report = (
        db.query(DailyMarketReport)
        .filter(DailyMarketReport.report_type == "MORNING_BRIEF")
        .order_by(desc(DailyMarketReport.generated_at))
        .first()
    )
    if not report:
        # Generate on the fly if none exists
        report = MorningPrepService.generate_morning_brief(db=db, force_refresh=True)

    payload = json.loads(report.structured_payload_json) if report.structured_payload_json else {}
    return DailyMarketReportResponse(
        id=report.id,
        report_id=report.report_id,
        session_date=report.session_date,
        report_type=report.report_type,
        headline=report.headline,
        content_markdown=report.content_markdown,
        structured_payload=payload,
        provenance=report.provenance,
        symbols=report.symbols,
        generated_at=report.generated_at,
        operator=report.operator,
    )


@router.post(
    "/morning-brief/generate",
    response_model=DailyMarketReportResponse,
    summary="Generate Morning Market Brief",
)
def generate_morning_brief(
    request: MorningBriefGenerateRequest,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    report = MorningPrepService.generate_morning_brief(
        db=db,
        symbols=request.symbols,
        operator=current_op.username,
        force_refresh=request.force_refresh,
    )
    payload = json.loads(report.structured_payload_json) if report.structured_payload_json else {}
    return DailyMarketReportResponse(
        id=report.id,
        report_id=report.report_id,
        session_date=report.session_date,
        report_type=report.report_type,
        headline=report.headline,
        content_markdown=report.content_markdown,
        structured_payload=payload,
        provenance=report.provenance,
        symbols=report.symbols,
        generated_at=report.generated_at,
        operator=report.operator,
    )


# --- EOD Market Summary ---

@router.get(
    "/eod-summary/latest",
    response_model=DailyMarketReportResponse,
    summary="Get Latest EOD Market Summary",
)
def get_latest_eod_summary(db: Session = Depends(get_db)):
    report = (
        db.query(DailyMarketReport)
        .filter(DailyMarketReport.report_type == "EOD_SUMMARY")
        .order_by(desc(DailyMarketReport.generated_at))
        .first()
    )
    if not report:
        report = EODSummaryService.generate_eod_summary(db=db, force_refresh=True)

    payload = json.loads(report.structured_payload_json) if report.structured_payload_json else {}
    return DailyMarketReportResponse(
        id=report.id,
        report_id=report.report_id,
        session_date=report.session_date,
        report_type=report.report_type,
        headline=report.headline,
        content_markdown=report.content_markdown,
        structured_payload=payload,
        provenance=report.provenance,
        symbols=report.symbols,
        generated_at=report.generated_at,
        operator=report.operator,
    )


@router.post(
    "/eod-summary/generate",
    response_model=DailyMarketReportResponse,
    summary="Generate EOD Market Summary",
)
def generate_eod_summary(
    request: EODSummaryGenerateRequest,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    report = EODSummaryService.generate_eod_summary(
        db=db,
        symbols=request.symbols,
        operator=current_op.username,
        force_refresh=request.force_refresh,
    )
    payload = json.loads(report.structured_payload_json) if report.structured_payload_json else {}
    return DailyMarketReportResponse(
        id=report.id,
        report_id=report.report_id,
        session_date=report.session_date,
        report_type=report.report_type,
        headline=report.headline,
        content_markdown=report.content_markdown,
        structured_payload=payload,
        provenance=report.provenance,
        symbols=report.symbols,
        generated_at=report.generated_at,
        operator=report.operator,
    )


# --- Intraday Monitor ---

@router.get(
    "/intraday-monitor/status",
    response_model=IntradayMonitorStatusResponse,
    summary="Get Intraday Monitor Telemetry",
)
def get_intraday_monitor_status(db: Session = Depends(get_db)):
    return IntradayMonitorService.run_monitoring_cycle(db=db, force=False)


@router.post(
    "/intraday-monitor/cycle",
    response_model=IntradayMonitorStatusResponse,
    summary="Force Intraday Monitor Cycle Execution",
)
def force_intraday_monitor_cycle(
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    return IntradayMonitorService.run_monitoring_cycle(db=db, force=True)


# --- Operational Scheduler Jobs ---

@router.get(
    "/jobs",
    response_model=List[SchedulerJobItem],
    summary="List Operational Background Jobs",
)
def list_operational_jobs():
    return alert_scheduler.list_jobs()


@router.get(
    "/jobs/history",
    response_model=List[SchedulerJobExecutionLogResponse],
    summary="Get Operational Job Execution History",
)
def get_job_execution_history(
    job_id: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
):
    query = db.query(SchedulerJobExecutionLog)
    if job_id:
        query = query.filter(SchedulerJobExecutionLog.job_id == job_id)
    logs = query.order_by(desc(SchedulerJobExecutionLog.started_at)).limit(limit).all()

    resp = []
    for l in logs:
        summary_dict = json.loads(l.result_summary) if l.result_summary else None
        resp.append(
            SchedulerJobExecutionLogResponse(
                id=l.id,
                execution_id=l.execution_id,
                job_id=l.job_id,
                job_name=l.job_name,
                status=l.status,
                triggered_by=l.triggered_by,
                started_at=l.started_at,
                completed_at=l.completed_at,
                duration_ms=l.duration_ms,
                items_processed=l.items_processed,
                result_summary=summary_dict,
                error_message=l.error_message,
                worker_id=l.worker_id,
            )
        )
    return resp


@router.post(
    "/jobs/{job_id}/trigger",
    summary="Trigger Operational Job Immediately",
)
def trigger_operational_job(
    job_id: str,
    force: bool = Query(True),
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    result = alert_scheduler.trigger_job(job_id=job_id, db=db, force=force, operator=current_op.username)
    return result


# --- Prediction Accuracy Tracking ---

@router.get(
    "/prediction-eval/latest",
    summary="Get Multi-Horizon Prediction Evaluation",
)
def get_prediction_evaluation(
    symbol: str = Query("NIFTY 50"),
    db: Session = Depends(get_db),
):
    return PredictionTrackerService.run_daily_prediction_evaluation(
        db=db, symbols=[symbol], persist=False
    )


@router.post(
    "/prediction-eval/run",
    summary="Run and Persist Multi-Horizon Prediction Accuracy Evaluation",
)
def run_prediction_evaluation(
    symbols: Optional[List[str]] = Query(None),
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    symbols = symbols or ["NIFTY 50", "BANK NIFTY"]
    return PredictionTrackerService.run_daily_prediction_evaluation(
        db=db, symbols=symbols, persist=True
    )


# --- Trading Journal ---

@router.get(
    "/journal",
    response_model=List[TradingJournalEntryResponse],
    summary="List Hypothetical Trading Journal Entries",
)
def list_journal_entries(
    session_date: Optional[str] = None,
    symbol: Optional[str] = None,
    status: Optional[str] = None,
    direction: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
):
    entries = TradingJournalService.list_entries(
        db=db,
        session_date=session_date,
        symbol=symbol,
        status=status,
        direction=direction,
        limit=limit,
    )
    return [TradingJournalEntryResponse.model_validate(e) for e in entries]


@router.get(
    "/journal/summary",
    response_model=TradingJournalSummary,
    summary="Get Trading Journal Aggregate Performance Metrics",
)
def get_journal_summary(
    session_date: Optional[str] = None,
    db: Session = Depends(get_db),
):
    return TradingJournalService.get_summary(db=db, session_date=session_date)


@router.post(
    "/journal",
    response_model=TradingJournalEntryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Hypothetical Trading Journal Entry",
)
def create_journal_entry(
    payload: TradingJournalEntryCreate,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    entry = TradingJournalService.create_entry(db=db, payload=payload)
    return TradingJournalEntryResponse.model_validate(entry)


@router.put(
    "/journal/{entry_id}",
    response_model=TradingJournalEntryResponse,
    summary="Update Hypothetical Trading Journal Entry",
)
def update_journal_entry(
    entry_id: str,
    payload: TradingJournalEntryUpdate,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
):
    entry = TradingJournalService.update_entry(db=db, entry_id=entry_id, payload=payload)
    if not entry:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Trading journal entry '{entry_id}' not found.",
        )
    return TradingJournalEntryResponse.model_validate(entry)


# --- Operations System Health ---

@router.get(
    "/system-health",
    response_model=OperationsHealthSummary,
    summary="Get Operations and System Health Summary",
)
def get_operations_system_health(db: Session = Depends(get_db)):
    return OperationsHealthService.audit_system_health(db=db)


# --- Phase 12A Operational Monitoring & Observability Dashboard ---

@router.get(
    "/monitoring-dashboard",
    response_model=MonitoringDashboardResponse,
    summary="Get Comprehensive Operational Monitoring & Observability Dashboard",
    description="Aggregates 14 dimensions: backend, frontend, database, scheduler, websockets, feeds, instruments, news, errors, disk, backups, simulated positions, and safety controls.",
)
def get_operational_monitoring_dashboard(db: Session = Depends(get_db)) -> MonitoringDashboardResponse:
    return OperationsHealthService.get_operational_monitoring_dashboard(db=db)


# --- Phase 12A Database Backup & Disaster Recovery ---

@router.post(
    "/backup/create",
    summary="Create Atomic SQLite Database Backup",
    description="Generates an atomic online snapshot with PRAGMA integrity verification and SHA-256 checksum.",
)
def create_database_backup(
    payload: Optional[BackupCreateRequest] = None,
    current_op: OperatorUser = Depends(require_operator),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    label = payload.label if payload else None
    try:
        return DatabaseBackupService.create_backup(
            db=db,
            label=label,
            operator_username=current_op.username,
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create database backup: {exc}",
        )


@router.get(
    "/backup/list",
    response_model=List[BackupItemResponse],
    summary="List Database Backups",
    description="Lists all available backups with timestamps and file sizes.",
)
def list_database_backups() -> List[BackupItemResponse]:
    backups = DatabaseBackupService.list_backups()
    return [BackupItemResponse(**b) for b in backups]


@router.post(
    "/backup/verify",
    summary="Verify Backup Integrity",
    description="Performs PRAGMA integrity_check and SHA-256 checksum on specified backup file.",
)
def verify_backup_integrity(payload: BackupVerifyRequest) -> Dict[str, Any]:
    res = DatabaseBackupService.verify_backup_integrity(payload.backup_filename)
    if res.get("status") == "not_found":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=res.get("detail", "Backup file not found."),
        )
    return res


@router.post(
    "/backup/restore",
    summary="Restore Database from Backup",
    description="Restores database from specified backup. Restricted to ADMIN operator role.",
)
def restore_database_backup(
    payload: BackupRestoreRequest,
    current_admin: OperatorUser = Depends(require_operator_role(["ADMIN"])),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    try:
        return DatabaseBackupService.restore_backup(
            backup_filename=payload.backup_filename,
            db=db,
            operator_username=current_admin.username,
        )
    except FileNotFoundError as fnf:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(fnf),
        )
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Database restore failed: {exc}",
        )
