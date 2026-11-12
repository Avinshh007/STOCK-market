"""
Transaction Cost & Slippage Engine (Indian Market Structure).
Computes realistic statutory, exchange, broker, and execution slippage charges
for Indian equities and index derivatives.
"""

from dataclasses import dataclass
from typing import Dict, Any
from backend.app.schemas.backtest import CostModelConfig


@dataclass
class TradeCostBreakdown:
    """Itemized breakdown of all execution and regulatory costs for a trade."""

    turnover: float
    brokerage: float
    stt: float
    exchange_charges: float
    gst: float
    stamp_duty: float
    sebi_charges: float
    total_statutory_and_brokerage: float
    entry_slippage_cost: float
    exit_slippage_cost: float
    total_execution_costs: float  # All fees + slippage impact
    cost_model_label: str


class CostModelEngine:
    """Calculates realistic transaction costs adhering to current Indian exchange regulations."""

    @classmethod
    def calculate_trade_costs(
        cls,
        entry_price: float,
        exit_price: float,
        quantity: int,
        direction: str = "BUY",
        config: CostModelConfig = CostModelConfig(),
    ) -> TradeCostBreakdown:
        """
        Calculates complete round-trip costs:
        - Entry leg: Brokerage, Exchange Txn, Stamp Duty (on buy), GST, SEBI fee, Slippage
        - Exit leg: Brokerage, STT (on sell), Exchange Txn, GST, SEBI fee, Slippage
        """
        entry_turnover = entry_price * quantity
        exit_turnover = exit_price * quantity
        total_turnover = entry_turnover + exit_turnover

        # 1. Brokerage (flat ₹20 or 0.05% per executed order leg, whichever is lower)
        entry_brokerage = min(config.brokerage_flat, entry_turnover * config.brokerage_pct)
        exit_brokerage = min(config.brokerage_flat, exit_turnover * config.brokerage_pct)
        total_brokerage = round(entry_brokerage + exit_brokerage, 2)

        # 2. STT (Securities Transaction Tax) - Charged on SELL turn in intraday equity
        if direction.upper() == "BUY":
            # Long trade: Exit leg is the Sell turn
            stt = round(exit_turnover * config.stt_rate, 2)
        else:
            # Short trade: Entry leg is the Sell turn
            stt = round(entry_turnover * config.stt_rate, 2)

        # 3. Exchange Transaction Charges (NSE)
        exchange_charges = round(total_turnover * config.exchange_txn_rate, 2)

        # 4. Stamp Duty (Charged on BUY turn)
        if direction.upper() == "BUY":
            stamp_duty = round(entry_turnover * config.stamp_duty_rate, 2)
        else:
            stamp_duty = round(exit_turnover * config.stamp_duty_rate, 2)

        # 5. SEBI Turnover Fee (₹10 / crore or 0.0001%)
        sebi_charges = round(total_turnover * config.sebi_turnover_rate, 2)

        # 6. GST (18% on Brokerage + Exchange Txn Charges + SEBI Fees)
        taxable_services = total_brokerage + exchange_charges + sebi_charges
        gst = round(taxable_services * config.gst_rate, 2)

        total_statutory = round(total_brokerage + stt + exchange_charges + gst + stamp_duty + sebi_charges, 2)

        # 7. Execution Slippage and Half-Spread Impact
        # Modeled as basis points of execution price
        entry_slip_rate = (config.slippage_bps + config.spread_bps) / 10000.0
        exit_slip_rate = (config.slippage_bps + config.spread_bps) / 10000.0

        entry_slippage_cost = round(entry_turnover * entry_slip_rate, 2)
        exit_slippage_cost = round(exit_turnover * exit_slip_rate, 2)
        total_slippage = round(entry_slippage_cost + exit_slippage_cost, 2)

        return TradeCostBreakdown(
            turnover=round(total_turnover, 2),
            brokerage=total_brokerage,
            stt=stt,
            exchange_charges=exchange_charges,
            gst=gst,
            stamp_duty=stamp_duty,
            sebi_charges=sebi_charges,
            total_statutory_and_brokerage=total_statutory,
            entry_slippage_cost=entry_slippage_cost,
            exit_slippage_cost=exit_slippage_cost,
            total_execution_costs=round(total_statutory + total_slippage, 2),
            cost_model_label=config.cost_model_label,
        )

    @classmethod
    def apply_slippage_to_fill(
        cls,
        raw_price: float,
        direction: str,
        is_entry: bool,
        config: CostModelConfig = CostModelConfig(),
    ) -> float:
        """
        Simulates realistic fill price factoring in bid/ask spread and market impact:
        - Buying (Long entry or Short exit): Fill occurs higher than mid-price (adverse).
        - Selling (Long exit or Short entry): Fill occurs lower than mid-price (adverse).
        """
        slip_pct = (config.slippage_bps + config.spread_bps) / 10000.0

        if (direction.upper() == "BUY" and is_entry) or (direction.upper() == "SELL" and not is_entry):
            # Buying leg -> Fill price moves upward
            fill_price = raw_price * (1.0 + slip_pct)
        else:
            # Selling leg -> Fill price moves downward
            fill_price = raw_price * (1.0 - slip_pct)

        return round(fill_price, 2)
