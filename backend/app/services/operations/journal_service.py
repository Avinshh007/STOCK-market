"""
Daily Trading Journal Service (Module 18).
Audit journal for hypothetical trade reviews and market observations.
Supports logging, updating, P&L realization, and performance aggregation.
Strictly segregated from live broker executions with explicit hypothetical flags.
"""

import uuid
from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.app.core.logging import app_logger
from backend.app.models.operations import TradingJournalEntry
from backend.app.schemas.operations import (
    TradingJournalEntryCreate,
    TradingJournalEntryUpdate,
    TradingJournalEntryResponse,
    TradingJournalSummary,
)
from backend.app.services.risk.risk_service import RiskService

KOLKATA_TZ = ZoneInfo("Asia/Kolkata")


class TradingJournalService:
    """Manages hypothetical trading journal entries, updates, and telemetry."""

    @classmethod
    def list_entries(
        cls,
        db: Session,
        session_date: Optional[str] = None,
        symbol: Optional[str] = None,
        status: Optional[str] = None,
        direction: Optional[str] = None,
        limit: int = 100,
    ) -> List[TradingJournalEntry]:
        """Lists journal entries filtered by criteria."""
        query = db.query(TradingJournalEntry)
        if session_date:
            query = query.filter(TradingJournalEntry.session_date == session_date)
        if symbol:
            query = query.filter(TradingJournalEntry.symbol == symbol)
        if status:
            query = query.filter(TradingJournalEntry.status == status)
        if direction:
            query = query.filter(TradingJournalEntry.direction == direction.upper())

        return query.order_by(desc(TradingJournalEntry.created_at)).limit(limit).all()

    @classmethod
    def create_entry(
        cls,
        db: Session,
        payload: TradingJournalEntryCreate,
    ) -> TradingJournalEntry:
        """Creates a new hypothetical trade journal record."""
        now_kol = datetime.now(KOLKATA_TZ)
        s_date = payload.session_date or now_kol.strftime("%Y-%m-%d")

        entry_uid = f"jrn_{uuid.uuid4().hex[:12]}"
        entry = TradingJournalEntry(
            entry_id=entry_uid,
            session_date=s_date,
            symbol=payload.symbol,
            direction=payload.direction.upper(),
            status="PROPOSED",
            is_hypothetical=True,
            provenance="SIMULATED",
            proposed_entry_price=payload.proposed_entry_price,
            executed_entry_price=payload.executed_entry_price or payload.proposed_entry_price,
            stop_loss_price=payload.stop_loss_price,
            target_price=payload.target_price,
            quantity=payload.quantity,
            lot_size=payload.lot_size,
            risk_assessment_id=payload.risk_assessment_id,
            bias_snapshot_id=payload.bias_snapshot_id,
            bias_score_at_entry=payload.bias_score_at_entry,
            bias_classification_at_entry=payload.bias_classification_at_entry,
            technical_setup_notes=payload.technical_setup_notes,
            tags=payload.tags,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db.add(entry)
        db.commit()
        db.refresh(entry)
        app_logger.info("Created Trading Journal entry {} for {}.", entry.entry_id, entry.symbol)
        return entry

    @classmethod
    def update_entry(
        cls,
        db: Session,
        entry_id: str,
        payload: TradingJournalEntryUpdate,
    ) -> Optional[TradingJournalEntry]:
        """Updates an existing journal entry and recalculates realized P&L and risk reservations."""
        entry = db.query(TradingJournalEntry).filter(TradingJournalEntry.entry_id == entry_id).first()
        if not entry:
            return None

        now_utc = datetime.now(timezone.utc)
        update_data = payload.model_dump(exclude_unset=True)

        for key, val in update_data.items():
            if val is not None:
                setattr(entry, key, val)

        entry_px = entry.executed_entry_price or entry.proposed_entry_price

        # Automatic P&L calculation when exit_price is provided and status is closing
        if entry.exit_price is not None and entry_px > 0:
            if entry.direction.upper() == "LONG":
                pnl = (entry.exit_price - entry_px) * entry.quantity
                ret_pct = ((entry.exit_price - entry_px) / entry_px) * 100.0
            else:
                pnl = (entry_px - entry.exit_price) * entry.quantity
                ret_pct = ((entry_px - entry.exit_price) / entry_px) * 100.0

            if entry.realized_pnl is None:
                entry.realized_pnl = round(pnl, 2)
            if entry.return_pct is None:
                entry.return_pct = round(ret_pct, 2)

            if entry.exit_time is None:
                entry.exit_time = now_utc

            # Notify Risk Service of trade outcome and release position reservation
            notional = entry_px * entry.quantity
            RiskService.record_trade_outcome(
                db=db,
                pnl=entry.realized_pnl,
                session_date=entry.session_date,
                exposure_released=notional,
                release_position=True,
            )

        entry.updated_at = now_utc
        db.commit()
        db.refresh(entry)
        app_logger.info("Updated Trading Journal entry {}.", entry.entry_id)
        return entry

    @classmethod
    def get_summary(cls, db: Session, session_date: Optional[str] = None) -> TradingJournalSummary:
        """Aggregates trading journal performance metrics."""
        query = db.query(TradingJournalEntry)
        if session_date:
            query = query.filter(TradingJournalEntry.session_date == session_date)
        entries = query.all()

        total_trades = len(entries)
        open_positions = sum(1 for e in entries if e.status in ("PROPOSED", "ACTIVE_PAPER"))
        closed_entries = [e for e in entries if e.status == "CLOSED_PAPER" or e.realized_pnl is not None]
        closed_count = len(closed_entries)

        winning = [e for e in closed_entries if (e.realized_pnl or 0.0) > 0]
        losing = [e for e in closed_entries if (e.realized_pnl or 0.0) < 0]

        win_rate = round((len(winning) / closed_count) * 100.0, 1) if closed_count > 0 else 0.0
        total_pnl = round(sum((e.realized_pnl or 0.0) for e in closed_entries), 2)

        gross_profit = sum((e.realized_pnl or 0.0) for e in winning)
        gross_loss = abs(sum((e.realized_pnl or 0.0) for e in losing))
        profit_factor = round(gross_profit / gross_loss, 2) if gross_loss > 0 else (999.0 if gross_profit > 0 else 0.0)

        returns = [e.return_pct for e in closed_entries if e.return_pct is not None]
        avg_return = round(sum(returns) / len(returns), 2) if returns else 0.0

        pnls = [e.realized_pnl for e in closed_entries if e.realized_pnl is not None]
        best_pnl = max(pnls) if pnls else 0.0
        worst_pnl = min(pnls) if pnls else 0.0

        return TradingJournalSummary(
            total_trades=total_trades,
            open_positions=open_positions,
            closed_trades=closed_count,
            winning_trades=len(winning),
            losing_trades=len(losing),
            win_rate_pct=win_rate,
            total_realized_pnl=total_pnl,
            profit_factor=profit_factor,
            average_return_pct=avg_return,
            best_trade_pnl=best_pnl,
            worst_trade_pnl=worst_pnl,
        )
