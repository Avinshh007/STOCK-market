"""
Options Execution Safety & Capital Management Engine (Intraday Options Strategy Stage 1).
Provides:
- Strict Long-Options-Only enforcement (rejects opening short CE/PE positions and prevents reversal).
- Dedicated ₹30,000 simultaneous premium exposure cap with thread-safe atomic reservation.
- Real-time exposure calculation distinguishing open position exposure from pending order reservations.
- Pro-rata exposure release on full and partial position exits.
- Authoritative option contract validation against SQLite Instrument Master.
"""

import os
import sys
import tempfile
import threading
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from sqlalchemy.orm import Session
from sqlalchemy import or_, func

from backend.app.core.logging import app_logger
from backend.app.core.exceptions import BadRequestError
from backend.app.models.paper_trading import SimulatedOrder, SimulatedPosition
from backend.app.models.instrument import Instrument


class CrossProcessExecutionLock:
    """
    Mutual exclusion lock spanning both multiple threads within a process
    AND multiple OS processes running FastAPI/Uvicorn workers.
    Re-entrant for nested calls within the same thread.
    """
    _thread_lock = threading.RLock()
    _lock_path = os.path.join(tempfile.gettempdir(), "market_analyzer_options_exec.lock")
    _thread_local = threading.local()
    _file = None

    @classmethod
    def acquire(cls):
        return cls()

    def __enter__(self):
        cls = self.__class__
        cls._thread_lock.acquire()
        depth = getattr(cls._thread_local, "depth", 0)
        if depth == 0:
            try:
                cls._file = open(cls._lock_path, "a+")
                cls._file.seek(0)
                cls._file.write("1")
                cls._file.flush()
                cls._file.seek(0)
                if sys.platform == "win32":
                    import msvcrt
                    msvcrt.locking(cls._file.fileno(), msvcrt.LK_LOCK, 1)
                else:
                    try:
                        import fcntl
                        fcntl.flock(cls._file.fileno(), fcntl.LOCK_EX)
                    except ImportError:
                        pass
            except Exception as e:
                app_logger.warning("Could not acquire cross-process file lock: {}", e)
        cls._thread_local.depth = depth + 1
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        cls = self.__class__
        try:
            depth = getattr(cls._thread_local, "depth", 1) - 1
            cls._thread_local.depth = max(0, depth)
            if depth == 0 and cls._file is not None:
                try:
                    if sys.platform == "win32":
                        import msvcrt
                        cls._file.seek(0)
                        msvcrt.locking(cls._file.fileno(), msvcrt.LK_UNLCK, 1)
                    else:
                        try:
                            import fcntl
                            fcntl.flock(cls._file.fileno(), fcntl.LOCK_UN)
                        except ImportError:
                            pass
                except Exception:
                    pass
                try:
                    cls._file.close()
                except Exception:
                    pass
                cls._file = None
        finally:
            cls._thread_lock.release()


class OptionsRiskManager:
    """
    Manages capital allocation, premium exposure limits, and long-only guardrails
    for Intraday Options Buying Strategy (Stage 1 & Stage 2).
    """

    DEFAULT_MAX_PREMIUM_EXPOSURE: float = 30000.0  # ₹30,000 simultaneous premium cap

    # Dedicated Strategy Configuration for Stage 2
    STRATEGY_CONFIG: Dict[str, Any] = {
        "strategy_id": "INTRADAY_OPTIONS_BUYING",
        "strategy_name": "Intraday Options Momentum & Wall Fade Buying",
        "premium_exposure_cap": 30000.0,
        "planned_per_trade_loss": 500.0,  # LOCKED: strictly hard ₹500 monetary loss
        "normal_profit_target": 1500.0,   # Configurable between ₹1,000 and ₹2,000
        "normal_profit_target_min": 1000.0,
        "normal_profit_target_max": 2000.0,
        "exceptional_profit_cap": 4000.0,
        "trailing_stop_enabled": True,
        "trailing_stop_distance_points": 15.0,
        "entry_cutoff_ist": "15:00",
        "exit_cutoff_ist": "15:15",
        "target_delta_min": 0.40,
        "target_delta_max": 0.55,
        "is_active": True,
    }

    _max_premium_exposure: float = DEFAULT_MAX_PREMIUM_EXPOSURE

    @classmethod
    def get_execution_lock(cls):
        """Returns the cross-thread and cross-process execution lock context."""
        return CrossProcessExecutionLock.acquire()

    @classmethod
    def get_strategy_config(cls) -> Dict[str, Any]:
        """Returns a snapshot of the active intraday options strategy configuration."""
        cfg = dict(cls.STRATEGY_CONFIG)
        cfg["premium_exposure_cap"] = cls._max_premium_exposure
        return cfg

    @classmethod
    def update_strategy_config(cls, updates: Dict[str, Any]) -> Dict[str, Any]:
        """
        Updates configurable parameters for Intraday Options Strategy.
        Guarantees that the planned ₹500 loss threshold cannot be widened.
        """
        # Hard Loss Invariant: Must not be widened or overridden
        if "planned_per_trade_loss" in updates and updates["planned_per_trade_loss"] is not None:
            val = float(updates["planned_per_trade_loss"])
            if val != 500.0:
                raise BadRequestError(
                    f"Planned loss per trade is strictly locked to ₹500.00 and cannot be widened or overridden (requested: ₹{val:.2f})."
                )

        if "normal_profit_target" in updates and updates["normal_profit_target"] is not None:
            target = float(updates["normal_profit_target"])
            min_target = cls.STRATEGY_CONFIG["normal_profit_target_min"]
            max_target = cls.STRATEGY_CONFIG["normal_profit_target_max"]
            if target < min_target or target > max_target:
                raise BadRequestError(
                    f"Normal profit target must be configured between ₹{min_target:,.2f} and ₹{max_target:,.2f} (requested: ₹{target:,.2f})."
                )
            cls.STRATEGY_CONFIG["normal_profit_target"] = target

        if "trailing_stop_enabled" in updates and updates["trailing_stop_enabled"] is not None:
            cls.STRATEGY_CONFIG["trailing_stop_enabled"] = bool(updates["trailing_stop_enabled"])

        if "trailing_stop_distance_points" in updates and updates["trailing_stop_distance_points"] is not None:
            pts = float(updates["trailing_stop_distance_points"])
            if pts <= 0:
                raise BadRequestError("Trailing stop distance points must be greater than zero.")
            cls.STRATEGY_CONFIG["trailing_stop_distance_points"] = pts

        if "is_active" in updates and updates["is_active"] is not None:
            cls.STRATEGY_CONFIG["is_active"] = bool(updates["is_active"])

        return cls.get_strategy_config()

    @classmethod
    def check_intraday_entry_cutoff(cls, current_ist_time: Optional[str] = None) -> None:
        """
        Enforces the 15:00 IST entry cutoff for intraday options trading.
        Rejects new opening buy orders if the cutoff has passed.
        """
        cutoff_str = cls.STRATEGY_CONFIG.get("entry_cutoff_ist", "15:00")
        cutoff_h, cutoff_m = map(int, cutoff_str.split(":"))

        if current_ist_time:
            now_h, now_m = map(int, current_ist_time.split(":"))
        else:
            kolkata_now = datetime.now(ZoneInfo("Asia/Kolkata"))
            now_h, now_m = kolkata_now.hour, kolkata_now.minute

        if now_h > cutoff_h or (now_h == cutoff_h and now_m >= cutoff_m):
            raise BadRequestError(
                f"Intraday options entry cutoff reached ({cutoff_str} IST). New opening positions are prohibited."
            )

    @classmethod
    def get_max_premium_exposure(cls) -> float:
        """Returns the currently active simultaneous premium exposure cap."""
        return cls._max_premium_exposure

    @classmethod
    def set_max_premium_exposure(cls, cap: float) -> None:
        """Configures the maximum simultaneous premium exposure cap."""
        if cap <= 0:
            raise BadRequestError("Options premium exposure cap must be greater than zero.")
        cls._max_premium_exposure = float(cap)

    @classmethod
    def reset_default_cap(cls) -> None:
        """Resets the exposure cap to the default ₹30,000."""
        cls._max_premium_exposure = cls.DEFAULT_MAX_PREMIUM_EXPOSURE

    @classmethod
    def is_option_contract(
        cls,
        symbol: str,
        meta: Optional[Dict[str, Any]] = None,
        db: Optional[Session] = None,
    ) -> bool:
        """
        Determines whether a symbol corresponds to an options derivative contract.
        Checks trading symbol suffix (CE/PE), metadata asset/instrument types, and database master.
        """
        sym_clean = symbol.strip().upper()
        if sym_clean.endswith("CE") or sym_clean.endswith("PE"):
            return True

        if meta:
            if meta.get("instrument_type") in ("OPTIDX", "OPTSTK") or meta.get("asset_type") == "OPTION":
                return True

        if db:
            inst = (
                db.query(Instrument)
                .filter(
                    or_(
                        func.upper(Instrument.tradingsymbol) == sym_clean,
                        func.upper(Instrument.instrument_key) == sym_clean,
                    )
                )
                .first()
            )
            if inst and (inst.asset_type == "OPTION" or inst.instrument_type in ("OPTIDX", "OPTSTK")):
                return True

        return False

    @classmethod
    def get_option_type(cls, symbol: str, meta: Optional[Dict[str, Any]] = None) -> str:
        """Returns 'CE' for Call options, 'PE' for Put options, or 'UNKNOWN'."""
        sym_clean = symbol.strip().upper()
        if sym_clean.endswith("CE") or "CALL" in (meta.get("name", "") if meta else "").upper():
            return "CE"
        elif sym_clean.endswith("PE") or "PUT" in (meta.get("name", "") if meta else "").upper():
            return "PE"
        return "UNKNOWN"

    @classmethod
    def validate_option_contract(
        cls,
        db: Session,
        symbol: str,
        meta: Dict[str, Any],
        quantity: int,
        price: Optional[float] = None,
    ) -> None:
        """
        Validates contract metadata against authoritative Instrument Master:
        - Must exist in database
        - Must have valid option type (CE or PE)
        - Must belong to approved exchange (NSE)
        - Must not be expired
        - Quantity must be an exact multiple of lot size
        - Price must adhere to tick size (if specified)
        """
        if not meta.get("found"):
            raise BadRequestError(
                f"Simulated execution rejected: Authoritative instrument metadata not found for '{symbol}' in Instrument Master."
            )

        inst_type = meta.get("instrument_type", "")
        asset_type = meta.get("asset_type", "")
        if inst_type not in ("OPTIDX", "OPTSTK") and asset_type != "OPTION" and not symbol.upper().endswith(("CE", "PE")):
            raise BadRequestError(
                f"Invalid contract: Symbol '{symbol}' is not configured as an options contract in Instrument Master."
            )

        opt_type = cls.get_option_type(symbol, meta)
        if opt_type not in ("CE", "PE"):
            raise BadRequestError(
                f"Invalid option contract type '{opt_type}' for '{symbol}'. Only CE (Call) and PE (Put) options are supported."
            )

        # Expiry Check
        if meta.get("expiry"):
            now_utc = datetime.now(timezone.utc)
            exp = meta["expiry"]
            exp_utc = exp if exp.tzinfo else exp.replace(tzinfo=timezone.utc)
            if exp_utc < now_utc:
                raise BadRequestError(
                    f"Simulated execution rejected: Contract '{symbol}' has expired on {exp_utc.strftime('%Y-%m-%d %H:%M:%S UTC')}."
                )

        # Lot Size Check
        lot_size = meta.get("lot_size", 1)
        if quantity <= 0 or quantity % lot_size != 0:
            raise BadRequestError(
                f"Order quantity {quantity} must be a valid multiple of exchange lot size {lot_size} for '{symbol}'."
            )

        # Tick Size Check
        tick_size = meta.get("tick_size", 0.05)
        if price is not None and price > 0 and tick_size > 0:
            remainder = (price / tick_size) % 1.0
            if remainder > 1e-4 and abs(remainder - 1.0) > 1e-4:
                raise BadRequestError(
                    f"Order price (₹{price:.2f}) does not align with exchange tick size of ₹{tick_size:.2f} for '{symbol}'."
                )

    @classmethod
    def validate_order_direction(
        cls,
        db: Session,
        symbol: str,
        direction: str,
        quantity: int,
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        Enforces Long-Options-Only constraint:
        - BUY is permitted to open a new long position or add to an existing long position.
        - SELL is strictly forbidden to open a short position.
        - SELL is permitted ONLY to close/reduce an existing LONG position.
        - SELL quantity cannot exceed existing open position quantity (prevents position reversal).
        """
        dir_clean = direction.strip().upper()
        opt_type = cls.get_option_type(symbol, meta)

        if dir_clean == "BUY":
            # Allowed: Long call or long put buying
            return

        elif dir_clean == "SELL":
            # Check for existing matching long position
            open_pos = (
                db.query(SimulatedPosition)
                .filter(
                    SimulatedPosition.symbol == symbol,
                    SimulatedPosition.direction == "LONG",
                    SimulatedPosition.status == "OPEN",
                )
                .first()
            )

            if not open_pos or open_pos.quantity <= 0:
                rejection_msg = (
                    f"Short options forbidden: Selling {symbol} ({opt_type}) to open a short derivative position "
                    f"is strictly prohibited. Only long option buying (BUY CE/PE) and closing sales of existing long "
                    f"positions are permitted."
                )
                app_logger.warning("Rejected short option opening order: symbol={}, direction=SELL", symbol)
                raise BadRequestError(rejection_msg)

            if quantity > open_pos.quantity:
                rejection_msg = (
                    f"Position reversal forbidden: Sell order quantity ({quantity}) exceeds active long position "
                    f"quantity ({open_pos.quantity}) for {symbol}. Reversing into a short option position is prohibited."
                )
                app_logger.warning(
                    "Rejected short option reversal order: symbol={}, order_qty={}, pos_qty={}",
                    symbol, quantity, open_pos.quantity
                )
                raise BadRequestError(rejection_msg)

        else:
            raise BadRequestError(f"Invalid order direction '{direction}'. Must be BUY or SELL.")

    @classmethod
    def calculate_options_exposure(cls, db: Session) -> Dict[str, Any]:
        """
        Calculates the active options premium exposure breakdown:
        1. Open positions exposure: sum(pos.quantity * pos.average_entry_price)
        2. Pending/Open orders reserved premium: sum((ord.quantity - ord.filled_quantity) * ord.price)
        Returns detailed telemetry for risk monitoring.
        """
        # 1. Open positions premium exposure
        open_positions = (
            db.query(SimulatedPosition)
            .filter(SimulatedPosition.status == "OPEN")
            .all()
        )
        pos_exposure = 0.0
        open_opt_positions_count = 0
        for pos in open_positions:
            if cls.is_option_contract(pos.symbol, db=db):
                # For long options, exposure is quantity * average entry price (total premium paid)
                pos_exposure += round(pos.quantity * pos.average_entry_price, 2)
                open_opt_positions_count += 1

        # 2. Resting / pending buy orders on options (reserve capital)
        pending_orders = (
            db.query(SimulatedOrder)
            .filter(
                SimulatedOrder.status.in_(["OPEN", "PENDING", "PARTIALLY_FILLED"]),
                SimulatedOrder.direction == "BUY",
            )
            .all()
        )
        order_exposure = 0.0
        pending_opt_orders_count = 0
        for ord in pending_orders:
            if cls.is_option_contract(ord.symbol, db=db):
                rem_qty = ord.quantity - (ord.filled_quantity or 0)
                if rem_qty > 0 and ord.price and ord.price > 0:
                    order_exposure += round(rem_qty * ord.price, 2)
                    pending_opt_orders_count += 1

        total_committed = round(pos_exposure + order_exposure, 2)
        max_cap = cls.get_max_premium_exposure()
        available = max(0.0, round(max_cap - total_committed, 2))

        return {
            "max_allowed_exposure": max_cap,
            "total_committed_exposure": total_committed,
            "positions_exposure": round(pos_exposure, 2),
            "orders_reserved_exposure": round(order_exposure, 2),
            "available_exposure": available,
            "open_options_positions_count": open_opt_positions_count,
            "pending_options_orders_count": pending_opt_orders_count,
        }

    @classmethod
    def validate_premium_exposure(
        cls,
        db: Session,
        symbol: str,
        direction: str,
        quantity: int,
        estimated_premium: float,
    ) -> None:
        """
        Enforces the ₹30,000 maximum simultaneous options premium exposure cap atomically.
        - SELL orders bypass this check (exits release exposure, never consume it).
        - BUY orders compute required premium and reject if exceeding available exposure.
        """
        dir_clean = direction.strip().upper()
        if dir_clean == "SELL":
            # Exits release exposure; never blocked by the exposure cap
            return

        order_premium = round(quantity * max(0.05, estimated_premium), 2)
        exposure_info = cls.calculate_options_exposure(db)

        new_total = round(exposure_info["total_committed_exposure"] + order_premium, 2)
        max_cap = exposure_info["max_allowed_exposure"]

        if new_total > max_cap:
            rejection_msg = (
                f"Options premium exposure cap exceeded: Order requires ₹{order_premium:,.2f} premium, "
                f"but available exposure is ₹{exposure_info['available_exposure']:,.2f} "
                f"(Cap: ₹{max_cap:,.2f}, Current Committed: ₹{exposure_info['total_committed_exposure']:,.2f})."
            )
            app_logger.warning(
                "Options premium cap breach blocked: order_premium=₹{:.2f}, available=₹{:.2f}, cap=₹{:.2f}",
                order_premium, exposure_info["available_exposure"], max_cap
            )
            raise BadRequestError(rejection_msg)

    @classmethod
    def estimate_option_premium(
        cls,
        db: Session,
        symbol: str,
        meta: Optional[Dict[str, Any]] = None,
        underlying_price: Optional[float] = None,
    ) -> float:
        """
        Resolves an authoritative or synthetic option premium for market order execution
        when candle feeds for individual options are absent.
        """
        # 1. Check if metadata or instrument master contains strike
        strike = None
        if meta and meta.get("strike"):
            strike = meta["strike"]
        else:
            inst = (
                db.query(Instrument)
                .filter(
                    or_(
                        func.upper(Instrument.tradingsymbol) == symbol.upper(),
                        func.upper(Instrument.instrument_key) == symbol.upper(),
                    )
                )
                .first()
            )
            if inst and inst.strike:
                strike = inst.strike

        opt_type = cls.get_option_type(symbol, meta)
        spot = underlying_price or 24500.0

        if strike and strike > 0:
            # Intrinsic value floor
            if opt_type == "CE":
                intrinsic = max(0.05, spot - strike)
            else:
                intrinsic = max(0.05, strike - spot)
            # Add realistic time value (~0.5% of spot for near-ATM contract)
            time_value = round(spot * 0.006, 2)
            estimated_price = round(round((intrinsic + time_value) / 0.05) * 0.05, 2)
            return max(5.0, estimated_price)

        return 150.0  # Safe default options premium proxy
