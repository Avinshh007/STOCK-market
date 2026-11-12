"""
Lot-Constrained Position Sizing & Risk Calculator (Module 16).
Integrates authoritative Instrument Master records for dynamic lot sizes, tick sizes,
freeze quantities, instrument types, contract expiries, and statutory costs.
"""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Tuple, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_, func

from backend.app.services.backtest.cost_model import CostModelEngine, SEGMENT_TARIFFS
from backend.app.schemas.backtest import CostModelConfig
from backend.app.core.logging import app_logger


@dataclass
class PositionSizingResult:
    """Detailed result of lot-constrained position sizing with authoritative metadata."""

    quantity: int
    lot_size: int
    num_lots: int
    risk_amount: float
    max_monetary_loss: float
    notional_exposure: float
    reward_to_risk_ratio: float
    estimated_costs: float
    estimated_slippage: float
    is_valid: bool
    rejection_reason: Optional[str] = None
    tick_size: float = 0.05
    freeze_quantity: Optional[int] = None
    instrument_type: Optional[str] = None
    expiry: Optional[datetime] = None
    tradingsymbol: Optional[str] = None
    metadata_source: str = "FALLBACK_REGISTRY"


class PositionSizer:
    """Calculates risk-budgeted and lot-constrained position sizes."""

    BASELINE_LOT_SIZES = {
        "NIFTY 50": 50,
        "BANK NIFTY": 15,
        "FINNIFTY": 25,
        "MIDCPNIFTY": 50,
        "DEFAULT": 1,
    }

    @classmethod
    def resolve_instrument_metadata(
        cls,
        symbol: str,
        db: Optional[Session] = None,
        segment: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Resolves authoritative instrument master metadata from SQLite database.
        Returns dictionary containing lot_size, tick_size, freeze_quantity, expiry, etc.
        """
        if db is not None:
            try:
                from backend.app.models.instrument import Instrument
                sym_clean = symbol.strip().upper()

                # Match by tradingsymbol, underlying_symbol, instrument_key, or name
                inst = (
                    db.query(Instrument)
                    .filter(
                        or_(
                            func.upper(Instrument.tradingsymbol) == sym_clean,
                            func.upper(Instrument.underlying_symbol) == sym_clean,
                            func.upper(Instrument.instrument_key) == sym_clean,
                            func.upper(Instrument.name) == sym_clean,
                            func.upper(Instrument.name).like(f"%{sym_clean}%"),
                        )
                    )
                    .first()
                )

                if inst:
                    lot = inst.lot_size if inst.lot_size and inst.lot_size > 0 else 1
                    # If matched instrument is an underlying index with unit lot size,
                    # resolve standard index derivative lot size for sizing calculations
                    if inst.instrument_type == "INDEX" and lot == 1:
                        for k, v in cls.BASELINE_LOT_SIZES.items():
                            if k != "DEFAULT" and (k in sym_clean or k in inst.name.upper() or k in inst.tradingsymbol.upper()):
                                lot = v
                                break

                    return {
                        "found": True,
                        "tradingsymbol": inst.tradingsymbol,
                        "lot_size": lot,
                        "tick_size": inst.tick_size if inst.tick_size and inst.tick_size > 0 else 0.05,
                        "freeze_quantity": inst.freeze_quantity,
                        "instrument_type": inst.instrument_type,
                        "expiry": inst.expiry,
                        "source": "INSTRUMENT_MASTER",
                    }
            except Exception as exc:
                app_logger.warning("Error querying Instrument Master for '{}': {}", symbol, exc)

        # Baseline fallback
        lot = 1
        for k, v in cls.BASELINE_LOT_SIZES.items():
            if k != "DEFAULT" and k in symbol.upper():
                lot = v
                break

        return {
            "found": False,
            "tradingsymbol": symbol,
            "lot_size": lot,
            "tick_size": 0.05,
            "freeze_quantity": 1800 if "NIFTY" in symbol.upper() else None,
            "instrument_type": "INDEX" if "NIFTY" in symbol.upper() else "EQUITY",
            "expiry": None,
            "source": "FALLBACK_REGISTRY",
        }

    @classmethod
    def get_lot_size(cls, symbol: str, segment: Optional[str] = None, db: Optional[Session] = None) -> int:
        """Determines exchange lot size using authoritative Instrument Master if available."""
        meta = cls.resolve_instrument_metadata(symbol=symbol, db=db, segment=segment)
        return meta["lot_size"]

    @classmethod
    def calculate_sizing(
        cls,
        capital: float,
        risk_per_trade_pct: float,
        entry_price: float,
        stop_loss_price: float,
        target_price: float,
        symbol: str,
        direction: str = "BUY",
        segment: str = "NSE_EQUITY_INTRADAY",
        max_exposure_pct: float = 25.0,
        db: Optional[Session] = None,
        require_instrument_master: bool = False,
    ) -> PositionSizingResult:
        """
        Calculates optimal quantity conforming to lot constraints, tick size, freeze limits,
        contract expiry, and statutory risk charges.
        """
        meta = cls.resolve_instrument_metadata(symbol=symbol, db=db, segment=segment)

        # 1. Require Instrument Master Check
        if require_instrument_master and not meta["found"]:
            return PositionSizingResult(
                quantity=0, lot_size=1, num_lots=0, risk_amount=0.0,
                max_monetary_loss=0.0, notional_exposure=0.0, reward_to_risk_ratio=0.0,
                estimated_costs=0.0, estimated_slippage=0.0, is_valid=False,
                rejection_reason=f"Authoritative instrument metadata not found for '{symbol}' in Instrument Master.",
                metadata_source="REJECTED_MISSING_METADATA",
            )

        lot_size = meta["lot_size"]
        tick_size = meta["tick_size"]
        freeze_qty = meta["freeze_quantity"]
        expiry = meta["expiry"]
        tradingsymbol = meta["tradingsymbol"]
        meta_source = meta["source"]
        inst_type = meta["instrument_type"]

        # 2. Contract Expiry Check
        if expiry:
            now_utc = datetime.now(timezone.utc)
            exp_utc = expiry if expiry.tzinfo else expiry.replace(tzinfo=timezone.utc)
            if exp_utc < now_utc:
                return PositionSizingResult(
                    quantity=0, lot_size=lot_size, num_lots=0, risk_amount=0.0,
                    max_monetary_loss=0.0, notional_exposure=0.0, reward_to_risk_ratio=0.0,
                    estimated_costs=0.0, estimated_slippage=0.0, is_valid=False,
                    rejection_reason=f"Instrument contract '{tradingsymbol}' has expired on {exp_utc.strftime('%Y-%m-%d')}.",
                    tick_size=tick_size, freeze_quantity=freeze_qty, instrument_type=inst_type,
                    expiry=exp_utc, tradingsymbol=tradingsymbol, metadata_source=meta_source,
                )

        # 3. Tick Size Conformance Check
        if tick_size > 0:
            for p_name, p_val in [("Entry", entry_price), ("Stop-Loss", stop_loss_price), ("Target", target_price)]:
                remainder = (p_val / tick_size) % 1.0
                if remainder > 1e-4 and abs(remainder - 1.0) > 1e-4:
                    return PositionSizingResult(
                        quantity=0, lot_size=lot_size, num_lots=0, risk_amount=0.0,
                        max_monetary_loss=0.0, notional_exposure=0.0, reward_to_risk_ratio=0.0,
                        estimated_costs=0.0, estimated_slippage=0.0, is_valid=False,
                        rejection_reason=f"{p_name} price (₹{p_val:.2f}) does not align with exchange tick size of ₹{tick_size:.2f}.",
                        tick_size=tick_size, freeze_quantity=freeze_qty, instrument_type=inst_type,
                        expiry=expiry, tradingsymbol=tradingsymbol, metadata_source=meta_source,
                    )

        # 4. Stop Distance & R:R Check
        stop_distance = abs(entry_price - stop_loss_price)
        target_distance = abs(target_price - entry_price)

        if stop_distance <= 0:
            return PositionSizingResult(
                quantity=0, lot_size=lot_size, num_lots=0, risk_amount=0.0,
                max_monetary_loss=0.0, notional_exposure=0.0, reward_to_risk_ratio=0.0,
                estimated_costs=0.0, estimated_slippage=0.0, is_valid=False,
                rejection_reason="Stop distance is zero or negative.",
                tick_size=tick_size, freeze_quantity=freeze_qty, instrument_type=inst_type,
                expiry=expiry, tradingsymbol=tradingsymbol, metadata_source=meta_source,
            )

        rr_ratio = round(target_distance / stop_distance, 2)
        risk_budget = capital * (risk_per_trade_pct / 100.0)

        # 5. Raw Quantity & Lot Constraints
        raw_quantity = int(risk_budget // stop_distance)
        if raw_quantity <= 0:
            raw_quantity = lot_size

        num_lots = max(1, raw_quantity // lot_size)
        qty = num_lots * lot_size

        # 6. Exposure Cap: Notional cannot exceed max_exposure_pct of capital
        max_exposure = capital * (max_exposure_pct / 100.0)
        notional = qty * entry_price
        if notional > max_exposure:
            max_qty = int(max_exposure // entry_price)
            num_lots = max(1, max_qty // lot_size)
            qty = num_lots * lot_size
            notional = qty * entry_price

        # 7. Freeze Quantity Constraint
        if freeze_qty and freeze_qty > 0 and qty > freeze_qty:
            allowed_lots = freeze_qty // lot_size
            if allowed_lots <= 0:
                return PositionSizingResult(
                    quantity=0, lot_size=lot_size, num_lots=0, risk_amount=0.0,
                    max_monetary_loss=0.0, notional_exposure=0.0, reward_to_risk_ratio=0.0,
                    estimated_costs=0.0, estimated_slippage=0.0, is_valid=False,
                    rejection_reason=f"Minimum lot quantity ({lot_size}) exceeds exchange freeze limit of {freeze_qty}.",
                    tick_size=tick_size, freeze_quantity=freeze_qty, instrument_type=inst_type,
                    expiry=expiry, tradingsymbol=tradingsymbol, metadata_source=meta_source,
                )
            qty = allowed_lots * lot_size
            num_lots = allowed_lots
            notional = qty * entry_price
            app_logger.info("Quantity clamped to exchange freeze limit: {} units for {}", qty, symbol)

        # 8. Modeled Statutory Costs via CostModelEngine
        cost_cfg = CostModelConfig(market_segment=segment, lot_size=lot_size)
        cost_breakdown = CostModelEngine.calculate_trade_costs(
            entry_price=entry_price,
            exit_price=stop_loss_price,
            quantity=qty,
            direction=direction,
            config=cost_cfg,
        )

        statutory_costs = cost_breakdown.total_statutory_and_brokerage
        slippage_costs = cost_breakdown.entry_slippage_cost + cost_breakdown.exit_slippage_cost
        max_loss = round((qty * stop_distance) + cost_breakdown.total_execution_costs, 2)

        return PositionSizingResult(
            quantity=qty,
            lot_size=lot_size,
            num_lots=num_lots,
            risk_amount=round(qty * stop_distance, 2),
            max_monetary_loss=max_loss,
            notional_exposure=round(notional, 2),
            reward_to_risk_ratio=rr_ratio,
            estimated_costs=statutory_costs,
            estimated_slippage=slippage_costs,
            is_valid=True,
            rejection_reason=None,
            tick_size=tick_size,
            freeze_quantity=freeze_qty,
            instrument_type=inst_type,
            expiry=expiry,
            tradingsymbol=tradingsymbol,
            metadata_source=meta_source,
        )
