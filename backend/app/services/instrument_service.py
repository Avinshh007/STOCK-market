"""
Instrument Master Service.
Handles downloading, decompressing, parsing, validating, indexing, and querying
Upstox equity and derivative instruments.
"""

import gzip
import io
import json
from datetime import datetime, timezone
from typing import Dict, List, Optional, Tuple, Any
import httpx
from sqlalchemy.orm import Session
from sqlalchemy import or_, func

from backend.app.core.logging import app_logger
from backend.app.core.exceptions import ResourceNotFoundError, MarketAnalyzerException
from backend.app.models.instrument import Instrument, InstrumentSyncMeta
from backend.app.models.system import ModuleStatus, SystemAuditLog
from backend.app.schemas.instrument import (
    InstrumentSchema,
    InstrumentPaginationResponse,
    InstrumentSearchResponse,
    InstrumentSyncStatusResponse,
    InstrumentRefreshResponse,
)

UPSTOX_COMPLETE_INSTRUMENTS_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"

# Fallback baseline instruments for offline seeding & instant tests
SAMPLE_BASELINE_INSTRUMENTS = [
    {
        "instrument_key": "NSE_INDEX|Nifty 50",
        "exchange_token": "17",
        "tradingsymbol": "NIFTY",
        "name": "Nifty 50 Index",
        "exchange": "NSE",
        "segment": "NSE_INDEX",
        "instrument_type": "INDEX",
        "asset_type": "INDEX",
        "expiry": None,
        "strike": None,
        "tick_size": 0.05,
        "lot_size": 1,
        "underlying_symbol": "NIFTY",
    },
    {
        "instrument_key": "NSE_INDEX|Nifty Bank",
        "exchange_token": "23",
        "tradingsymbol": "BANKNIFTY",
        "name": "Nifty Bank Index",
        "exchange": "NSE",
        "segment": "NSE_INDEX",
        "instrument_type": "INDEX",
        "asset_type": "INDEX",
        "expiry": None,
        "strike": None,
        "tick_size": 0.05,
        "lot_size": 1,
        "underlying_symbol": "BANKNIFTY",
    },
    {
        "instrument_key": "NSE_EQ|INE002A01018",
        "exchange_token": "2885",
        "tradingsymbol": "RELIANCE",
        "name": "RELIANCE INDUSTRIES LTD",
        "exchange": "NSE",
        "segment": "NSE_EQ",
        "instrument_type": "EQ",
        "asset_type": "STOCK",
        "expiry": None,
        "strike": None,
        "tick_size": 0.05,
        "lot_size": 1,
        "underlying_symbol": "RELIANCE",
    },
    {
        "instrument_key": "NSE_EQ|INE467B01029",
        "exchange_token": "11536",
        "tradingsymbol": "TCS",
        "name": "TATA CONSULTANCY SERVICES LTD",
        "exchange": "NSE",
        "segment": "NSE_EQ",
        "instrument_type": "EQ",
        "asset_type": "STOCK",
        "expiry": None,
        "strike": None,
        "tick_size": 0.05,
        "lot_size": 1,
        "underlying_symbol": "TCS",
    },
    {
        "instrument_key": "NSE_EQ|INE040A01034",
        "exchange_token": "1333",
        "tradingsymbol": "HDFCBANK",
        "name": "HDFC BANK LTD",
        "exchange": "NSE",
        "segment": "NSE_EQ",
        "instrument_type": "EQ",
        "asset_type": "STOCK",
        "expiry": None,
        "strike": None,
        "tick_size": 0.05,
        "lot_size": 1,
        "underlying_symbol": "HDFCBANK",
    },
    {
        "instrument_key": "NSE_EQ|INE009A01021",
        "exchange_token": "1594",
        "tradingsymbol": "INFY",
        "name": "INFOSYS LTD",
        "exchange": "NSE",
        "segment": "NSE_EQ",
        "instrument_type": "EQ",
        "asset_type": "STOCK",
        "expiry": None,
        "strike": None,
        "tick_size": 0.05,
        "lot_size": 1,
        "underlying_symbol": "INFY",
    },
    {
        "instrument_key": "NSE_FO|52175",
        "exchange_token": "52175",
        "tradingsymbol": "NIFTY24DEC24500CE",
        "name": "NIFTY 24500 CALL",
        "exchange": "NSE",
        "segment": "NSE_FO",
        "instrument_type": "OPTIDX",
        "asset_type": "OPTION",
        "expiry": datetime(2026, 12, 31, 15, 30, tzinfo=timezone.utc),
        "strike": 24500.0,
        "tick_size": 0.05,
        "lot_size": 25,
        "freeze_quantity": 1800,
        "underlying_symbol": "NIFTY",
    },
    {
        "instrument_key": "NSE_FO|52176",
        "exchange_token": "52176",
        "tradingsymbol": "NIFTY24DEC24500PE",
        "name": "NIFTY 24500 PUT",
        "exchange": "NSE",
        "segment": "NSE_FO",
        "instrument_type": "OPTIDX",
        "asset_type": "OPTION",
        "expiry": datetime(2026, 12, 31, 15, 30, tzinfo=timezone.utc),
        "strike": 24500.0,
        "tick_size": 0.05,
        "lot_size": 25,
        "freeze_quantity": 1800,
        "underlying_symbol": "NIFTY",
    },
    {
        "instrument_key": "NSE_FO|51000",
        "exchange_token": "51000",
        "tradingsymbol": "NIFTY24DECFUT",
        "name": "NIFTY DECEMBER FUTURE",
        "exchange": "NSE",
        "segment": "NSE_FO",
        "instrument_type": "FUTIDX",
        "asset_type": "FUTURE",
        "expiry": datetime(2026, 12, 31, 15, 30, tzinfo=timezone.utc),
        "strike": None,
        "tick_size": 0.05,
        "lot_size": 25,
        "freeze_quantity": 1800,
        "underlying_symbol": "NIFTY",
    },
    {
        "instrument_key": "NSE_FO|51001",
        "exchange_token": "51001",
        "tradingsymbol": "BANKNIFTY24DECFUT",
        "name": "BANK NIFTY DECEMBER FUTURE",
        "exchange": "NSE",
        "segment": "NSE_FO",
        "instrument_type": "FUTIDX",
        "asset_type": "FUTURE",
        "expiry": datetime(2026, 12, 31, 15, 30, tzinfo=timezone.utc),
        "strike": None,
        "tick_size": 0.05,
        "lot_size": 15,
        "freeze_quantity": 900,
        "underlying_symbol": "BANKNIFTY",
    },
    {
        "instrument_key": "NSE_FO|52177",
        "exchange_token": "52177",
        "tradingsymbol": "BANKNIFTY24DEC50000CE",
        "name": "BANK NIFTY 50000 CALL",
        "exchange": "NSE",
        "segment": "NSE_FO",
        "instrument_type": "OPTIDX",
        "asset_type": "OPTION",
        "expiry": datetime(2026, 12, 31, 15, 30, tzinfo=timezone.utc),
        "strike": 50000.0,
        "tick_size": 0.05,
        "lot_size": 15,
        "freeze_quantity": 900,
        "underlying_symbol": "BANKNIFTY",
    },
    {
        "instrument_key": "NSE_INDEX|Nifty Fin Services",
        "exchange_token": "26",
        "tradingsymbol": "FINNIFTY",
        "name": "Nifty Financial Services Index",
        "exchange": "NSE",
        "segment": "NSE_INDEX",
        "instrument_type": "INDEX",
        "asset_type": "INDEX",
        "expiry": None,
        "strike": None,
        "tick_size": 0.05,
        "lot_size": 1,
        "underlying_symbol": "FINNIFTY",
    },
    {
        "instrument_key": "NSE_FO|51002",
        "exchange_token": "51002",
        "tradingsymbol": "FINNIFTY24DECFUT",
        "name": "FINNIFTY DECEMBER FUTURE",
        "exchange": "NSE",
        "segment": "NSE_FO",
        "instrument_type": "FUTIDX",
        "asset_type": "FUTURE",
        "expiry": datetime(2026, 12, 31, 15, 30, tzinfo=timezone.utc),
        "strike": None,
        "tick_size": 0.05,
        "lot_size": 25,
        "freeze_quantity": 1800,
        "underlying_symbol": "FINNIFTY",
    },
]


class InstrumentService:
    """Manages instrument master catalog downloads, parsing, and query indexing."""

    @staticmethod
    def classify_asset_type(instrument_type: str) -> str:
        """Classifies raw Upstox instrument_type into STOCK, INDEX, FUTURE, or OPTION."""
        it = (instrument_type or "").upper()
        if it in ("EQ", "BE", "SM", "BZ"):
            return "STOCK"
        elif it in ("INDEX",):
            return "INDEX"
        elif "FUT" in it:
            return "FUTURE"
        elif "OPT" in it or "CE" in it or "PE" in it:
            return "OPTION"
        return "STOCK"

    @classmethod
    def parse_record(cls, raw: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Parses and validates a single Upstox instrument record."""
        instrument_key = raw.get("instrument_key")
        tradingsymbol = raw.get("tradingsymbol")
        if not instrument_key or not tradingsymbol:
            return None

        instrument_type = raw.get("instrument_type") or "EQ"
        asset_type = cls.classify_asset_type(instrument_type)

        # Parse expiry if present (milliseconds timestamp or ISO string)
        expiry_val = raw.get("expiry")
        expiry_dt = None
        if expiry_val:
            try:
                if isinstance(expiry_val, (int, float)):
                    expiry_dt = datetime.fromtimestamp(expiry_val / 1000.0, tz=timezone.utc)
                elif isinstance(expiry_val, str):
                    expiry_dt = datetime.fromisoformat(expiry_val.replace("Z", "+00:00"))
            except Exception:
                expiry_dt = None

        strike_val = raw.get("strike")
        strike = float(strike_val) if strike_val not in (None, "") else None

        lot_size = int(raw.get("lot_size", 1)) if raw.get("lot_size") else 1
        tick_size = float(raw.get("tick_size", 0.05)) if raw.get("tick_size") else 0.05

        return {
            "instrument_key": str(instrument_key),
            "exchange_token": str(raw.get("exchange_token")) if raw.get("exchange_token") else None,
            "tradingsymbol": str(tradingsymbol),
            "name": str(raw.get("name")) if raw.get("name") else str(tradingsymbol),
            "exchange": str(raw.get("exchange", "NSE")),
            "segment": str(raw.get("segment", "NSE_EQ")),
            "instrument_type": str(instrument_type),
            "asset_type": asset_type,
            "expiry": expiry_dt,
            "strike": strike,
            "tick_size": tick_size,
            "lot_size": lot_size,
            "freeze_quantity": int(raw["freeze_quantity"]) if raw.get("freeze_quantity") else None,
            "underlying_key": str(raw.get("underlying_key")) if raw.get("underlying_key") else None,
            "underlying_symbol": str(raw.get("underlying_symbol")) if raw.get("underlying_symbol") else None,
            "last_price": float(raw["last_price"]) if raw.get("last_price") is not None else None,
        }

    @classmethod
    def seed_baseline_if_empty(cls, db: Session) -> None:
        """Seeds baseline equity, index, and derivative instruments if database is empty or missing them."""
        existing_keys = set(k[0] for k in db.query(Instrument.instrument_key).all())
        missing = [r for r in SAMPLE_BASELINE_INSTRUMENTS if r["instrument_key"] not in existing_keys]
        if missing:
            app_logger.info("Upserting {} baseline instruments into database...", len(missing))
            cls.batch_upsert_instruments(db, missing, source_url="local://baseline")
            app_logger.info("Baseline instruments seeded successfully.")

    @classmethod
    def batch_upsert_instruments(
        cls, db: Session, parsed_records: List[Dict[str, Any]], source_url: str = ""
    ) -> Tuple[int, int, int, int, int]:
        """
        Safely upserts instrument records in chunks and updates synchronization metadata.
        Prevents duplicate records by instrument_key.
        """
        stocks_count = 0
        indices_count = 0
        futures_count = 0
        options_count = 0

        # Existing keys in memory or query
        existing_keys = set(
            k[0] for k in db.query(Instrument.instrument_key).all()
        )

        to_insert = []
        to_update = []

        for record in parsed_records:
            key = record["instrument_key"]
            atype = record["asset_type"]

            if atype == "STOCK":
                stocks_count += 1
            elif atype == "INDEX":
                indices_count += 1
            elif atype == "FUTURE":
                futures_count += 1
            elif atype == "OPTION":
                options_count += 1

            if key in existing_keys:
                to_update.append(record)
            else:
                to_insert.append(record)
                existing_keys.add(key)

        # Batch insert new records
        batch_size = 500
        for i in range(0, len(to_insert), batch_size):
            chunk = to_insert[i : i + batch_size]
            db.bulk_insert_mappings(Instrument, chunk)
            db.commit()

        # Update existing records in chunks
        for record in to_update:
            db.query(Instrument).filter(Instrument.instrument_key == record["instrument_key"]).update(record)
        if to_update:
            db.commit()

        total_synced = len(parsed_records)

        # Update metadata table
        meta = db.query(InstrumentSyncMeta).first()
        if not meta:
            meta = InstrumentSyncMeta()
            db.add(meta)

        meta.last_refreshed_at = datetime.now(timezone.utc)
        meta.status = "completed"
        meta.total_instruments = db.query(Instrument).count()
        meta.stocks_count = db.query(Instrument).filter(Instrument.asset_type == "STOCK").count()
        meta.indices_count = db.query(Instrument).filter(Instrument.asset_type == "INDEX").count()
        meta.futures_count = db.query(Instrument).filter(Instrument.asset_type == "FUTURE").count()
        meta.options_count = db.query(Instrument).filter(Instrument.asset_type == "OPTION").count()
        meta.source_url = source_url
        meta.error_message = None

        # Update Module 2 status
        mod2 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 2).first()
        if mod2:
            mod2.status = "operational"
            mod2.last_heartbeat = datetime.now(timezone.utc)
            mod2.details = f"Loaded {meta.total_instruments} instruments"

        audit = SystemAuditLog(
            event_type="INSTRUMENT_REFRESH_SUCCESS",
            source="backend.app.services.instrument_service",
            message=f"Synced {total_synced} instruments. Total in catalog: {meta.total_instruments}",
            level="INFO",
        )
        db.add(audit)
        db.commit()

        return (
            meta.total_instruments,
            meta.stocks_count,
            meta.indices_count,
            meta.futures_count,
            meta.options_count,
        )

    @classmethod
    def refresh_from_upstox(
        cls, db: Session, url: str = UPSTOX_COMPLETE_INSTRUMENTS_URL
    ) -> InstrumentRefreshResponse:
        """
        Downloads official Upstox gzipped instrument file, parses records, and updates database.
        Falls back to baseline if download fails or offline.
        """
        app_logger.info("Starting Instrument Master refresh from {}", url)

        # Mark metadata status as running
        meta = db.query(InstrumentSyncMeta).first()
        if not meta:
            meta = InstrumentSyncMeta(status="running")
            db.add(meta)
        else:
            meta.status = "running"
        db.commit()

        try:
            with httpx.Client(timeout=30.0) as client:
                resp = client.get(url)

            if resp.status_code != 200:
                raise MarketAnalyzerException(f"Failed to download instruments. HTTP {resp.status_code}")

            raw_bytes = resp.content
            # Decompress if gzipped
            if url.endswith(".gz") or raw_bytes[:2] == b"\x1f\x8b":
                with gzip.GzipFile(fileobj=io.BytesIO(raw_bytes)) as gz:
                    content_str = gz.read().decode("utf-8")
            else:
                content_str = raw_bytes.decode("utf-8")

            data = json.loads(content_str)
            if not isinstance(data, list):
                raise MarketAnalyzerException("Expected JSON array of instrument records from Upstox.")

            parsed_records = []
            for item in data:
                parsed = cls.parse_record(item)
                if parsed:
                    parsed_records.append(parsed)

            total, _, _, _, _ = cls.batch_upsert_instruments(db, parsed_records, source_url=url)

            return InstrumentRefreshResponse(
                success=True,
                message=f"Successfully downloaded and indexed {len(parsed_records)} instruments.",
                status="completed",
                total_synced=total,
            )

        except Exception as exc:
            app_logger.warning("Upstox download failed ({}), fallback to baseline.", exc)
            # Update meta with error
            if meta:
                meta.status = "failed"
                meta.error_message = str(exc)
                db.commit()

            # Ensure at least baseline is present
            cls.seed_baseline_if_empty(db)
            total = db.query(Instrument).count()

            return InstrumentRefreshResponse(
                success=False,
                message=f"Live download encountered error: {str(exc)}. Baseline instruments loaded.",
                status="fallback_active",
                total_synced=total,
            )

    @staticmethod
    def get_sync_status(db: Session) -> InstrumentSyncStatusResponse:
        """Retrieves sync status and breakdown counts."""
        meta = db.query(InstrumentSyncMeta).first()
        if not meta:
            # Check table count directly
            total = db.query(Instrument).count()
            return InstrumentSyncStatusResponse(
                status="idle",
                total_instruments=total,
                stocks_count=db.query(Instrument).filter(Instrument.asset_type == "STOCK").count(),
                indices_count=db.query(Instrument).filter(Instrument.asset_type == "INDEX").count(),
                futures_count=db.query(Instrument).filter(Instrument.asset_type == "FUTURE").count(),
                options_count=db.query(Instrument).filter(Instrument.asset_type == "OPTION").count(),
            )
        return InstrumentSyncStatusResponse.model_validate(meta)

    @staticmethod
    def search_instruments(
        db: Session,
        query: str,
        asset_type: Optional[str] = None,
        exchange: Optional[str] = None,
        limit: int = 50,
    ) -> InstrumentSearchResponse:
        """Searches tradingsymbol and name with optional asset_type and exchange filters."""
        q_term = query.strip().upper()
        stmt = db.query(Instrument)

        if q_term:
            stmt = stmt.filter(
                or_(
                    Instrument.tradingsymbol.like(f"%{q_term}%"),
                    Instrument.name.like(f"%{q_term}%"),
                )
            )

        if asset_type and asset_type != "ALL":
            stmt = stmt.filter(Instrument.asset_type == asset_type.upper())

        if exchange and exchange != "ALL":
            stmt = stmt.filter(Instrument.exchange == exchange.upper())

        results = stmt.order_by(Instrument.tradingsymbol.asc()).limit(limit).all()
        return InstrumentSearchResponse(
            query=query,
            count=len(results),
            instruments=[InstrumentSchema.model_validate(r) for r in results],
        )

    @staticmethod
    def get_instruments(
        db: Session,
        page: int = 1,
        page_size: int = 50,
        asset_type: Optional[str] = None,
        exchange: Optional[str] = None,
    ) -> InstrumentPaginationResponse:
        """Returns paginated list of instruments with filters."""
        page = max(1, page)
        page_size = min(max(1, page_size), 500)
        offset = (page - 1) * page_size

        stmt = db.query(Instrument)
        if asset_type and asset_type != "ALL":
            stmt = stmt.filter(Instrument.asset_type == asset_type.upper())
        if exchange and exchange != "ALL":
            stmt = stmt.filter(Instrument.exchange == exchange.upper())

        total = stmt.count()
        items = stmt.order_by(Instrument.tradingsymbol.asc()).offset(offset).limit(page_size).all()
        total_pages = (total + page_size - 1) // page_size if total > 0 else 1

        return InstrumentPaginationResponse(
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            instruments=[InstrumentSchema.model_validate(i) for i in items],
        )

    @staticmethod
    def get_instrument_by_key(db: Session, instrument_key: str) -> InstrumentSchema:
        """Retrieves single instrument record by its unique instrument_key."""
        instrument = db.query(Instrument).filter(Instrument.instrument_key == instrument_key).first()
        if not instrument:
            raise ResourceNotFoundError(f"Instrument with key '{instrument_key}' not found.")
        return InstrumentSchema.model_validate(instrument)
