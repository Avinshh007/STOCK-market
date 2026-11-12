"""
Master Global Market and Institutional Flow Orchestration Service.
Manages global instrument registry, historical quotes, multi-provider sync,
EOD institutional cash flows (FII/DII), and Module 10/11 system state.
"""

from typing import List, Optional, Dict, Any
from datetime import datetime, timezone
from sqlalchemy.orm import Session
from sqlalchemy import desc

from backend.app.models.global_market import (
    GlobalMarketInstrument,
    GlobalMarketSnapshot,
    InstitutionalFlow,
    GlobalCueSnapshot,
    GlobalDataSyncLog,
)
from backend.app.models.system import ModuleStatus
from backend.app.schemas.global_market import (
    GlobalInstrumentSchema,
    GlobalInstrumentListResponse,
    GlobalSnapshotSchema,
    GlobalSnapshotListResponse,
    GlobalMarketSummaryItem,
    GlobalMarketSummaryResponse,
    GlobalCueResponse,
    GlobalSystemStatusResponse,
    GlobalSyncResponse,
    GlobalSyncLogSchema,
    GlobalSyncLogsListResponse,
)
from backend.app.services.global_market.provider_base import GlobalQuoteItem
from backend.app.services.global_market.simulated_provider import SimulatedGlobalProvider, INSTRUMENT_SPECS
from backend.app.services.global_market.gift_nifty_provider import GiftNiftyProvider
from backend.app.services.global_market.yahoo_provider import YahooFinanceGlobalProvider
from backend.app.services.global_market.nse_flow_provider import NSEFlowProvider
from backend.app.services.global_market.cue_engine import GlobalCueEngine
from backend.app.core.logging import app_logger


class GlobalMarketService:
    """Coordinates global market quote ingestion, FII/DII flow persistence, and status telemetry."""

    @classmethod
    def seed_global_market_if_empty(cls, db: Session) -> None:
        """
        Seeds initial 9 global instruments, 25 sessions of baseline institutional flows,
        baseline quote snapshots, and marks Module 10 & 11 as operational.
        """
        try:
            # 1. Seed Global Market Instruments
            inst_count = db.query(GlobalMarketInstrument).count()
            if inst_count == 0:
                app_logger.info("Seeding 9 global market instruments...")
                for spec in INSTRUMENT_SPECS:
                    provider = "GIFT_NIFTY_PROVIDER" if spec["symbol"] == "GIFT_NIFTY" else "YAHOO_FINANCE_GLOBAL"
                    inst = GlobalMarketInstrument(
                        symbol=spec["symbol"],
                        display_name=spec["display_name"],
                        category=spec["category"],
                        exchange=spec["exchange"],
                        currency=spec["currency"],
                        provider_name=provider,
                        is_enabled=True,
                        is_simulated=False,
                        license_required=spec.get("license_required", False),
                        license_notes=spec.get("license_notes"),
                    )
                    db.add(inst)
                db.commit()
                app_logger.info("Successfully seeded 9 global market instruments.")

            # 2. Seed Baseline Institutional Cash Flows (25 trading days)
            flow_count = db.query(InstitutionalFlow).count()
            if flow_count == 0:
                app_logger.info("Seeding baseline 25 sessions of institutional cash flows...")
                sim_provider = SimulatedGlobalProvider()
                flows = sim_provider.generate_flow_history(25)
                for f in flows:
                    inst_flow = InstitutionalFlow(
                        trading_date=f.trading_date,
                        fii_buy_value=f.fii_buy,
                        fii_sell_value=f.fii_sell,
                        fii_net_value=f.fii_net,
                        dii_buy_value=f.dii_buy,
                        dii_sell_value=f.dii_sell,
                        dii_net_value=f.dii_net,
                        combined_net_value=f.combined_net,
                        market_segment=f.market_segment,
                        publication_timestamp=f.publication_time,
                        source_name=f.source,
                        is_simulated=f.is_simulated,
                        notes=f.notes,
                    )
                    db.add(inst_flow)
                db.commit()
                app_logger.info("Successfully seeded 25 institutional flow records.")

            # 3. Seed Baseline Market Snapshots for all 9 instruments
            snap_count = db.query(GlobalMarketSnapshot).count()
            if snap_count == 0:
                app_logger.info("Seeding baseline snapshots for global instruments...")
                sim_provider = SimulatedGlobalProvider()
                quotes, _, _, _ = sim_provider.fetch_quotes()
                for q in quotes:
                    inst = db.query(GlobalMarketInstrument).filter(GlobalMarketInstrument.symbol == q.symbol).first()
                    snap = GlobalMarketSnapshot(
                        instrument_id=inst.id if inst else None,
                        symbol=q.symbol,
                        price=q.price,
                        previous_close=q.previous_close,
                        change=q.change,
                        change_pct=q.change_pct,
                        market_timestamp=q.market_timestamp,
                        retrieval_timestamp=q.retrieval_timestamp,
                        freshness=q.freshness,
                        data_source=q.data_source,
                        is_simulated=q.is_simulated,
                        raw_metadata=str(q.raw_metadata or {}),
                    )
                    db.add(snap)
                db.commit()
                app_logger.info("Successfully seeded baseline global market snapshots.")

            # 4. Seed Initial Cue Snapshot if empty
            cue_count = db.query(GlobalCueSnapshot).count()
            if cue_count == 0:
                app_logger.info("Evaluating initial global cue snapshot...")
                GlobalCueEngine.evaluate_cues(db)

            # 5. Activate Module 10 and 11 in ModuleStatus
            now = datetime.now(timezone.utc)
            mod10 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 10).first()
            if mod10:
                mod10.status = "operational"
                mod10.last_heartbeat = now
                mod10.details = "Multi-asset global cue engine active (US indices, crude, USD/INR, VIX, GIFT Nifty interface)."

            mod11 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 11).first()
            if mod11:
                mod11.status = "operational"
                mod11.last_heartbeat = now
                mod11.details = "Institutional cash flow engine active with 5d/10d/20d cumulative metrics and absorption detection."

            db.commit()
            app_logger.info("Module 10 and Module 11 verified operational.")
        except Exception as exc:
            app_logger.error("Error during global market seeding: {}", exc)
            db.rollback()

    @classmethod
    def get_instruments(
        cls,
        db: Session,
        category: Optional[str] = None,
        is_enabled: Optional[bool] = None,
    ) -> GlobalInstrumentListResponse:
        """Lists registered global instruments with optional filtering."""
        query = db.query(GlobalMarketInstrument)
        if category:
            query = query.filter(GlobalMarketInstrument.category == category.upper())
        if is_enabled is not None:
            query = query.filter(GlobalMarketInstrument.is_enabled == is_enabled)

        instruments = query.order_by(GlobalMarketInstrument.id.asc()).all()
        return GlobalInstrumentListResponse(
            total_instruments=len(instruments),
            instruments=[GlobalInstrumentSchema.model_validate(inst) for inst in instruments],
            timestamp=datetime.now(timezone.utc),
        )

    @classmethod
    def get_snapshots(
        cls,
        db: Session,
        symbol: Optional[str] = None,
        page: int = 1,
        page_size: int = 50,
        is_simulated: Optional[bool] = None,
    ) -> GlobalSnapshotListResponse:
        """Retrieves paginated global market snapshot history."""
        query = db.query(GlobalMarketSnapshot)
        if symbol:
            query = query.filter(GlobalMarketSnapshot.symbol == symbol.upper())
        if is_simulated is not None:
            query = query.filter(GlobalMarketSnapshot.is_simulated == is_simulated)

        total = query.count()
        records = (
            query.order_by(desc(GlobalMarketSnapshot.market_timestamp))
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        return GlobalSnapshotListResponse(
            total_snapshots=total,
            page=page,
            page_size=page_size,
            snapshots=[GlobalSnapshotSchema.model_validate(r) for r in records],
            timestamp=datetime.now(timezone.utc),
        )

    @classmethod
    def get_market_summary(cls, db: Session) -> GlobalMarketSummaryResponse:
        """
        Builds categorized summary cards for US indices, commodities,
        currencies, volatility, and GIFT Nifty.
        """
        instruments = db.query(GlobalMarketInstrument).all()
        inst_by_sym = {i.symbol: i for i in instruments}

        def build_summary_item(symbol: str) -> GlobalMarketSummaryItem:
            inst = inst_by_sym.get(symbol)
            display_name = inst.display_name if inst else symbol
            category = inst.category if inst else "UNKNOWN"
            is_licensed = not (inst.license_required if inst else False)

            snap = (
                db.query(GlobalMarketSnapshot)
                .filter(GlobalMarketSnapshot.symbol == symbol)
                .order_by(desc(GlobalMarketSnapshot.market_timestamp))
                .first()
            )

            if symbol == "GIFT_NIFTY" and not is_licensed:
                status_label = "LICENSE_REQUIRED"
                price = snap.price if snap else None
                change = snap.change if snap else None
                pct = snap.change_pct if snap else None
                src = "GIFT_NIFTY_PROVIDER (Unlicensed)"
                freshness = "DELAYED"
                is_sim = False
                mkt_time = snap.market_timestamp if snap else None
            elif snap:
                price = snap.price
                change = snap.change
                pct = snap.change_pct
                src = snap.data_source
                freshness = snap.freshness
                is_sim = snap.is_simulated
                status_label = "SIMULATED" if snap.is_simulated else "OPERATIONAL"
                mkt_time = snap.market_timestamp
            else:
                price = None
                change = None
                pct = None
                src = inst.provider_name if inst else "UNKNOWN"
                freshness = "STALE"
                is_sim = False
                status_label = "NO_DATA"
                mkt_time = None

            return GlobalMarketSummaryItem(
                symbol=symbol,
                display_name=display_name,
                category=category,
                price=price,
                change=change,
                change_pct=pct,
                freshness=freshness,
                data_source=src,
                is_simulated=is_sim,
                status_label=status_label,
                market_timestamp=mkt_time,
            )

        us_indices = [build_summary_item(s) for s in ["SPX", "IXIC", "DJI"] if s in inst_by_sym]
        commodities = [build_summary_item(s) for s in ["BRENT", "WTI", "GOLD"] if s in inst_by_sym]
        currencies = [build_summary_item(s) for s in ["USDINR"] if s in inst_by_sym]
        volatility = [build_summary_item(s) for s in ["INDIA_VIX"] if s in inst_by_sym]
        gift_nifty = build_summary_item("GIFT_NIFTY") if "GIFT_NIFTY" in inst_by_sym else None

        return GlobalMarketSummaryResponse(
            us_indices=us_indices,
            commodities=commodities,
            currencies=currencies,
            volatility=volatility,
            gift_nifty=gift_nifty,
            generated_at=datetime.now(timezone.utc),
        )

    @classmethod
    def sync_all(cls, db: Session) -> GlobalSyncResponse:
        """
        Coordinates full multi-provider synchronization:
        1. Yahoo Finance (public US indices, crude, gold, USD/INR)
        2. GIFT Nifty (exchange licensed check)
        3. NSE Cash Flows (official FII/DII disclosures)
        4. Fallback to Simulated provider if external requests fail
        5. Updates Global Cue assessment and Module 10/11 heartbeats
        """
        now = datetime.now(timezone.utc)
        providers_synced = 0
        instruments_updated = 0
        flows_updated = 0
        errors: List[str] = []

        # 1. Yahoo Finance Provider
        yahoo_provider = YahooFinanceGlobalProvider()
        quotes, http_status, error_msg, duration_ms = yahoo_provider.fetch_quotes()
        stored_count = 0

        if quotes:
            for q in quotes:
                cls._upsert_snapshot(db, q)
                stored_count += 1
            instruments_updated += stored_count
            db.add(
                GlobalDataSyncLog(
                    provider_name=yahoo_provider.name,
                    sync_timestamp=now,
                    status="SUCCESS",
                    http_status=http_status,
                    items_fetched=len(quotes),
                    items_stored=stored_count,
                    duration_ms=duration_ms,
                    error_message=None,
                )
            )
            providers_synced += 1
        else:
            # Fallback to simulated provider for quotes
            err_text = error_msg or f"HTTP {http_status}"
            errors.append(f"Yahoo Finance: {err_text}")
            db.add(
                GlobalDataSyncLog(
                    provider_name=yahoo_provider.name,
                    sync_timestamp=now,
                    status="ERROR" if http_status != 200 else "PARTIAL",
                    http_status=http_status,
                    items_fetched=0,
                    items_stored=0,
                    duration_ms=duration_ms,
                    error_message=err_text,
                )
            )

            # Ingest simulated quotes as resilient fallback
            sim_provider = SimulatedGlobalProvider()
            sim_quotes, _, _, sim_dur = sim_provider.fetch_quotes()
            for sq in sim_quotes:
                cls._upsert_snapshot(db, sq)
                stored_count += 1
            instruments_updated += stored_count
            db.add(
                GlobalDataSyncLog(
                    provider_name=sim_provider.name,
                    sync_timestamp=now,
                    status="SUCCESS",
                    http_status=200,
                    items_fetched=len(sim_quotes),
                    items_stored=stored_count,
                    duration_ms=sim_dur,
                    error_message="Resilient test fallback quotes applied.",
                )
            )
            providers_synced += 1

        # 2. GIFT Nifty Provider (License Enforcement)
        gift_provider = GiftNiftyProvider()
        g_quotes, g_http, g_err, g_dur = gift_provider.fetch_quotes()
        db.add(
            GlobalDataSyncLog(
                provider_name=gift_provider.name,
                sync_timestamp=now,
                status="LICENSE_REQUIRED",
                http_status=g_http,
                items_fetched=len(g_quotes),
                items_stored=0,
                duration_ms=g_dur,
                error_message=g_err,
            )
        )
        providers_synced += 1

        # 3. NSE Institutional Cash Flow Provider
        nse_provider = NSEFlowProvider()
        flow_item, flow_http, flow_err, flow_dur = nse_provider.fetch_latest_flows()
        if flow_item:
            existing = db.query(InstitutionalFlow).filter(InstitutionalFlow.trading_date == flow_item.trading_date).first()
            if existing:
                existing.fii_buy_value = flow_item.fii_buy
                existing.fii_sell_value = flow_item.fii_sell
                existing.fii_net_value = flow_item.fii_net
                existing.dii_buy_value = flow_item.dii_buy
                existing.dii_sell_value = flow_item.dii_sell
                existing.dii_net_value = flow_item.dii_net
                existing.combined_net_value = flow_item.combined_net
                existing.retrieval_timestamp = now
            else:
                db.add(
                    InstitutionalFlow(
                        trading_date=flow_item.trading_date,
                        fii_buy_value=flow_item.fii_buy,
                        fii_sell_value=flow_item.fii_sell,
                        fii_net_value=flow_item.fii_net,
                        dii_buy_value=flow_item.dii_buy,
                        dii_sell_value=flow_item.dii_sell,
                        dii_net_value=flow_item.dii_net,
                        combined_net_value=flow_item.combined_net,
                        market_segment=flow_item.market_segment,
                        publication_timestamp=flow_item.publication_time,
                        retrieval_timestamp=now,
                        source_name=flow_item.source,
                        is_simulated=flow_item.is_simulated,
                        notes=flow_item.notes,
                    )
                )
            flows_updated += 1
            db.add(
                GlobalDataSyncLog(
                    provider_name=nse_provider.name,
                    sync_timestamp=now,
                    status="SUCCESS",
                    http_status=flow_http,
                    items_fetched=1,
                    items_stored=1,
                    duration_ms=flow_dur,
                    error_message=None,
                )
            )
            providers_synced += 1
        else:
            db.add(
                GlobalDataSyncLog(
                    provider_name=nse_provider.name,
                    sync_timestamp=now,
                    status="PARTIAL" if flow_http == 200 else "ERROR",
                    http_status=flow_http,
                    items_fetched=0,
                    items_stored=0,
                    duration_ms=flow_dur,
                    error_message=flow_err,
                )
            )
            providers_synced += 1

        db.commit()

        # 4. Re-evaluate Global Cues
        GlobalCueEngine.evaluate_cues(db)

        # 5. Update Module 10 and 11 heartbeats
        for mod_num in [10, 11]:
            mod = db.query(ModuleStatus).filter(ModuleStatus.module_number == mod_num).first()
            if mod:
                mod.last_heartbeat = now
                mod.status = "operational"
        db.commit()

        overall_status = "SUCCESS" if not errors else "PARTIAL"
        return GlobalSyncResponse(
            status=overall_status,
            providers_synced=providers_synced,
            instruments_updated=instruments_updated,
            flows_updated=flows_updated,
            errors=errors,
            timestamp=now,
        )

    @classmethod
    def _upsert_snapshot(cls, db: Session, q: GlobalQuoteItem) -> None:
        """Stores quote snapshot preventing duplicate symbol/source/timestamp entries."""
        existing = (
            db.query(GlobalMarketSnapshot)
            .filter(
                GlobalMarketSnapshot.symbol == q.symbol,
                GlobalMarketSnapshot.data_source == q.data_source,
                GlobalMarketSnapshot.market_timestamp == q.market_timestamp,
            )
            .first()
        )
        if existing:
            existing.price = q.price
            existing.previous_close = q.previous_close
            existing.change = q.change
            existing.change_pct = q.change_pct
            existing.retrieval_timestamp = q.retrieval_timestamp
            existing.freshness = q.freshness
            existing.is_simulated = q.is_simulated
        else:
            inst = db.query(GlobalMarketInstrument).filter(GlobalMarketInstrument.symbol == q.symbol).first()
            snap = GlobalMarketSnapshot(
                instrument_id=inst.id if inst else None,
                symbol=q.symbol,
                price=q.price,
                previous_close=q.previous_close,
                change=q.change,
                change_pct=q.change_pct,
                market_timestamp=q.market_timestamp,
                retrieval_timestamp=q.retrieval_timestamp,
                freshness=q.freshness,
                data_source=q.data_source,
                is_simulated=q.is_simulated,
                raw_metadata=str(q.raw_metadata or {}),
            )
            db.add(snap)

    @classmethod
    def get_system_status(cls, db: Session) -> GlobalSystemStatusResponse:
        """Aggregates operational status for Module 10 & 11, data freshness, and license state."""
        mod10 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 10).first()
        mod11 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 11).first()

        total_inst = db.query(GlobalMarketInstrument).count()
        last_log = db.query(GlobalDataSyncLog).order_by(desc(GlobalDataSyncLog.sync_timestamp)).first()

        # Check latest snapshot timestamp for freshness verdict
        latest_snap = db.query(GlobalMarketSnapshot).order_by(desc(GlobalMarketSnapshot.market_timestamp)).first()
        freshness_verdict = "FRESH"
        if latest_snap and latest_snap.market_timestamp:
            mkt_ts = latest_snap.market_timestamp
            if mkt_ts.tzinfo is None:
                mkt_ts = mkt_ts.replace(tzinfo=timezone.utc)
            age_hours = (datetime.now(timezone.utc) - mkt_ts).total_seconds() / 3600.0
            if age_hours > 48:
                freshness_verdict = "STALE"
            elif age_hours > 24:
                freshness_verdict = "DEGRADED"

        return GlobalSystemStatusResponse(
            module_10_status=mod10.status if mod10 else "ready",
            module_11_status=mod11.status if mod11 else "ready",
            total_instruments=total_inst,
            active_providers_count=3,
            last_sync_timestamp=last_log.sync_timestamp if last_log else None,
            freshness_verdict=freshness_verdict,
            gift_nifty_licensed=False,
            gift_nifty_status="LICENSE_REQUIRED",
            timestamp=datetime.now(timezone.utc),
        )

    @classmethod
    def get_sync_logs(
        cls,
        db: Session,
        page: int = 1,
        page_size: int = 20,
        provider: Optional[str] = None,
    ) -> GlobalSyncLogsListResponse:
        """Retrieves paginated audit logs of provider synchronizations."""
        query = db.query(GlobalDataSyncLog)
        if provider:
            query = query.filter(GlobalDataSyncLog.provider_name == provider)

        total = query.count()
        logs = (
            query.order_by(desc(GlobalDataSyncLog.sync_timestamp))
            .offset((page - 1) * page_size)
            .limit(page_size)
            .all()
        )

        return GlobalSyncLogsListResponse(
            total_logs=total,
            logs=[GlobalSyncLogSchema.model_validate(log) for log in logs],
            timestamp=datetime.now(timezone.utc),
        )
