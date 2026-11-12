"""
Lot-Constrained Position Sizing & Risk Calculator (Module 16).
Computes position sizing based on portfolio capital, max risk allowance,
stop-loss distance, instrument lot constraints, and statutory costs.
"""

from dataclasses import dataclass
from typing import Tuple, Dict, Any, Optional
from backend.app.services.backtest.cost_model import CostModelEngine, SEGMENT_TARIFFS
from backend.app.schemas.backtest import CostModelConfig


@dataclass
class PositionSizingResult:
    """Detailed result of lot-constrained position sizing."""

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


class PositionSizer:
    """Calculates risk-budgeted and lot-constrained position sizes."""

    LOT_SIZES = {
        "NIFTY 50": 50,
        "BANK NIFTY": 15,
        "FINNIFTY": 25,
        "MIDCPNIFTY": 50,
        "DEFAULT": 1,
    }

    @classmethod
    def get_lot_size(cls, symbol: str, segment: Optional[str] = None) -> int:
        """Determines exchange lot size based on symbol and segment."""
        # Index instruments in India must conform to mandatory exchange derivative lot sizes
        for k, v in cls.LOT_SIZES.items():
            if k != "DEFAULT" and k in symbol.upper():
                return v

        if segment and "EQUITY" in segment.upper() and "INDEX" not in segment.upper() and "FUTURES" not in segment.upper() and "OPTIONS" not in segment.upper():
            return 1  # Cash equity trades in single shares

        return 1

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
    ) -> PositionSizingResult:
        """
        Calculates optimal quantity conforming to lot constraints and statutory risk.
        """
        lot_size = cls.get_lot_size(symbol, segment)
        risk_budget = capital * (risk_per_trade_pct / 100.0)

        stop_distance = abs(entry_price - stop_loss_price)
        target_distance = abs(target_price - entry_price)

        if stop_distance <= 0:
            return PositionSizingResult(
                quantity=0, lot_size=lot_size, num_lots=0, risk_amount=0.0,
                max_monetary_loss=0.0, notional_exposure=0.0, reward_to_risk_ratio=0.0,
                estimated_costs=0.0, estimated_slippage=0.0, is_valid=False,
                rejection_reason="Stop distance is zero or negative.",
            )

        rr_ratio = round(target_distance / stop_distance, 2)

        # 1. Raw quantity from risk budget: Risk = Quantity * Stop_Distance
        raw_quantity = int(risk_budget // stop_distance)
        if raw_quantity <= 0:
            raw_quantity = lot_size

        # 2. Integer multiple of exchange lot size
        num_lots = max(1, raw_quantity // lot_size)
        qty = num_lots * lot_size

        # 3. Exposure Cap: Notional cannot exceed max_exposure_pct of capital
        max_exposure = capital * (max_exposure_pct / 100.0)
        notional = qty * entry_price
        if notional > max_exposure:
            max_qty = int(max_exposure // entry_price)
            num_lots = max(1, max_qty // lot_size)
            qty = num_lots * lot_size
            notional = qty * entry_price

        # 4. Compute modeled statutory execution costs via Module 13 CostModelEngine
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
        )
