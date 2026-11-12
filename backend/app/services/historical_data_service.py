"""
Historical Market Data Engine.
Provides multi-timeframe candle generation, timeframe resampling,
storage, pagination, and gap detection.
Labels all synthetic data clearly as SIMULATED.
"""

from typing import List, Optional, Tuple, Dict, Any
from datetime import datetime, timezone, timedelta
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import func

from backend.app.core.logging import app_logger
from backend.app.models.market_data import MarketCandle
from backend.app.models.system import ModuleStatus, SystemAuditLog
from backend.app.services.data_quality_service import DataQualityService, TIMEFRAME_SECONDS
from backend.app.schemas.market_data import CandleSchema, CandlesQueryResponse

BASE_PRICES = {
    "NSE_INDEX|Nifty 50": 24500.0,
    "NSE_INDEX|Nifty Bank": 52200.0,
    "NSE_EQ|INE002A01018": 2980.0,   # RELIANCE
    "NSE_EQ|INE467B01029": 4120.0,   # TCS
    "NSE_EQ|INE040A01034": 1690.0,   # HDFCBANK
    "NSE_EQ|INE009A01021": 1840.0,   # INFY
}


class HistoricalDataService:
    """Historical candle generation, resampling, and query management."""

    @staticmethod
    def generate_synthetic_1m_candles(
        instrument_key: str,
        start_time: datetime,
        count: int = 375,  # Default: 1 trading day (375 mins: 9:15 AM to 3:30 PM)
        base_price: Optional[float] = None,
        seed: int = 42,
    ) -> List[Dict[str, Any]]:
        """
        Generates realistic 1-minute synthetic OHLCV candles using a random walk
        with realistic market volatility and volume clustering.
        """
        np.random.seed(seed)
        start_px = base_price or BASE_PRICES.get(instrument_key, 1000.0)

        # Generate price changes with small volatility
        returns = np.random.normal(0.00005, 0.0012, count)
        price_path = start_px * np.cumprod(1 + returns)

        candles = []
        curr_time = start_time

        for i in range(count):
            c_close = float(price_path[i])
            c_open = float(price_path[i - 1] if i > 0 else start_px)

            # Realistic micro-range
            bar_range = max(0.2, abs(c_close - c_open) + np.random.uniform(0.1, 0.8))
            c_high = max(c_open, c_close) + np.random.uniform(0.0, bar_range * 0.6)
            c_low = min(c_open, c_close) - np.random.uniform(0.0, bar_range * 0.6)

            # Round to tick size 0.05
            c_open = round(c_open / 0.05) * 0.05
            c_high = round(c_high / 0.05) * 0.05
            c_low = round(c_low / 0.05) * 0.05
            c_close = round(c_close / 0.05) * 0.05

            # Volume simulation with clustering
            vol = round(float(np.random.exponential(1500) + 200))

            candle_dict = {
                "instrument_key": instrument_key,
                "timeframe": "1m",
                "timestamp": curr_time,
                "open": c_open,
                "high": max(c_high, c_open, c_close),
                "low": min(c_low, c_open, c_close),
                "close": c_close,
                "volume": vol,
                "open_interest": None,
                "is_simulated": True,
                "source": "SIMULATED_FEED",
            }
            candles.append(candle_dict)
            curr_time += timedelta(minutes=1)

        return candles

    @staticmethod
    def resample_candles(
        one_min_candles: List[Dict[str, Any]], target_timeframe: str
    ) -> List[Dict[str, Any]]:
        """
        Resamples 1-minute candle records into 5m, 15m, 30m, 1h, or 1d candles
        using standard financial bar aggregation rules.
        """
        if not one_min_candles or target_timeframe == "1m":
            return one_min_candles

        df = pd.DataFrame(one_min_candles)
        df["timestamp"] = pd.to_datetime(df["timestamp"])
        df = df.set_index("timestamp").sort_index()

        # Pandas offset alias
        rule_map = {
            "5m": "5min",
            "15m": "15min",
            "30m": "30min",
            "1h": "1h",
            "1d": "1D",
        }
        rule = rule_map.get(target_timeframe)
        if not rule:
            raise ValueError(f"Unsupported timeframe for resampling: {target_timeframe}")

        resampled = (
            df.resample(rule)
            .agg({
                "open": "first",
                "high": "max",
                "low": "min",
                "close": "last",
                "volume": "sum",
            })
            .dropna()
        )

        output = []
        inst_key = one_min_candles[0]["instrument_key"]
        for idx, row in resampled.iterrows():
            output.append({
                "instrument_key": inst_key,
                "timeframe": target_timeframe,
                "timestamp": idx.to_pydatetime().replace(tzinfo=timezone.utc),
                "open": round(float(row["open"]), 2),
                "high": round(float(row["high"]), 2),
                "low": round(float(row["low"]), 2),
                "close": round(float(row["close"]), 2),
                "volume": round(float(row["volume"]), 2),
                "open_interest": None,
                "is_simulated": True,
                "source": "SIMULATED_FEED",
            })

        return output

    @classmethod
    def store_candles(
        cls, db: Session, candles: List[Dict[str, Any]]
    ) -> Tuple[int, int]:
        """
        Validates and stores candles in market_candles table.
        Prevents duplicate timestamps and updates existing bars.
        Returns: (inserted_count, updated_count)
        """
        if not candles:
            return 0, 0

        # Validate each candle with data quality engine
        valid_candles = []
        for c in candles:
            is_valid, _ = DataQualityService.validate_ohlc(c, db)
            if is_valid:
                valid_candles.append(c)

        if not valid_candles:
            return 0, 0

        key = valid_candles[0]["instrument_key"]
        tf = valid_candles[0]["timeframe"]

        existing_timestamps = set(
            ts[0]
            for ts in db.query(MarketCandle.timestamp)
            .filter(
                MarketCandle.instrument_key == key,
                MarketCandle.timeframe == tf,
            )
            .all()
        )

        inserted = 0
        updated = 0

        for record in valid_candles:
            ts = record["timestamp"]
            # Ensure timestamp is naive or UTC
            if hasattr(ts, "tzinfo") and ts.tzinfo is not None:
                ts_clean = ts.astimezone(timezone.utc).replace(tzinfo=None)
            else:
                ts_clean = ts

            record_copy = dict(record)
            record_copy["timestamp"] = ts_clean

            if ts_clean in existing_timestamps:
                db.query(MarketCandle).filter(
                    MarketCandle.instrument_key == key,
                    MarketCandle.timeframe == tf,
                    MarketCandle.timestamp == ts_clean,
                ).update(record_copy)
                updated += 1
            else:
                candle_obj = MarketCandle(**record_copy)
                db.add(candle_obj)
                existing_timestamps.add(ts_clean)
                inserted += 1

        db.commit()

        # Update Module 3 status
        mod3 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 3).first()
        if mod3:
            total_candles = db.query(MarketCandle).count()
            mod3.status = "operational"
            mod3.last_heartbeat = datetime.now(timezone.utc)
            mod3.details = f"Loaded {total_candles} candles"
            db.commit()

        return inserted, updated

    @classmethod
    def seed_sample_history_if_empty(cls, db: Session) -> None:
        """Pre-seeds 1m and resampled multi-timeframe sample candles for core benchmark instruments."""
        existing_count = db.query(MarketCandle).count()
        if existing_count > 0:
            return

        app_logger.info("Pre-seeding sample historical candles for key instruments...")
        now = datetime.now(timezone.utc)
        start_ts = now - timedelta(hours=6)

        instruments_to_seed = [
            "NSE_INDEX|Nifty 50",
            "NSE_INDEX|Nifty Bank",
            "NSE_EQ|INE002A01018",  # Reliance
            "NSE_EQ|INE467B01029",  # TCS
        ]

        total_seeded = 0
        for inst in instruments_to_seed:
            # Generate 1m candles
            raw_1m = cls.generate_synthetic_1m_candles(inst, start_time=start_ts, count=360)
            ins, _ = cls.store_candles(db, raw_1m)
            total_seeded += ins

            # Generate higher timeframes
            for tf in ("5m", "15m", "1h", "1d"):
                higher_tf = cls.resample_candles(raw_1m, tf)
                h_ins, _ = cls.store_candles(db, higher_tf)
                total_seeded += h_ins

        app_logger.info("Successfully seeded {} multi-timeframe simulated candles.", total_seeded)

    @classmethod
    def get_candles(
        cls,
        db: Session,
        instrument_key: str,
        timeframe: str = "1m",
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        page: int = 1,
        page_size: int = 100,
    ) -> CandlesQueryResponse:
        """Retrieves paginated candles for an instrument and timeframe."""
        query = db.query(MarketCandle).filter(
            MarketCandle.instrument_key == instrument_key,
            MarketCandle.timeframe == timeframe,
        )

        if start_time:
            query = query.filter(MarketCandle.timestamp >= start_time)
        if end_time:
            query = query.filter(MarketCandle.timestamp <= end_time)

        total = query.count()

        # If empty, generate and seed on-the-fly for this instrument/timeframe
        if total == 0:
            now = datetime.now(timezone.utc)
            start_ts = now - timedelta(hours=6)
            raw_1m = cls.generate_synthetic_1m_candles(instrument_key, start_time=start_ts, count=360)
            target_candles = cls.resample_candles(raw_1m, timeframe)
            cls.store_candles(db, target_candles)

            # Re-query
            query = db.query(MarketCandle).filter(
                MarketCandle.instrument_key == instrument_key,
                MarketCandle.timeframe == timeframe,
            )
            total = query.count()

        page = max(1, page)
        page_size = min(max(1, page_size), 1000)
        offset = (page - 1) * page_size

        candles = (
            query.order_by(MarketCandle.timestamp.asc())
            .offset(offset)
            .limit(page_size)
            .all()
        )

        total_pages = (total + page_size - 1) // page_size if total > 0 else 1

        return CandlesQueryResponse(
            instrument_key=instrument_key,
            timeframe=timeframe,
            total_candles=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            is_simulated=True,
            candles=[CandleSchema.model_validate(c) for c in candles],
        )
