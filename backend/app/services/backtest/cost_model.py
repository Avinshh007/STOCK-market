"""
Transaction Cost & Slippage Engine (Indian Market Structure).
Computes realistic statutory, exchange, broker, and execution slippage charges
across Indian market segments:
- NSE Equity Intraday
- NSE Equity Delivery
- NSE Index Futures
- NSE Index Options
- NSE Stock Futures
- NSE Stock Options

All statutory calculations are modeled estimates based on standard NSE/SEBI tariff circulars,
clearly labeled ESTIMATED_MODEL to preserve audit integrity.
"""

from dataclasses import dataclass
from typing import Dict, Any, Optional
from backend.app.schemas.backtest import CostModelConfig


# Statutory tariff specifications per Indian Exchange Segment (NSE / SEBI)
SEGMENT_TARIFFS: Dict[str, Dict[str, float]] = {
    "NSE_EQUITY_INTRADAY": {
        "stt_sell": 0.00025,       # 0.025% on sell turn
        "stt_buy": 0.0,
        "exchange_txn": 0.0000297,  # 0.00297% on both turns
        "stamp_duty_buy": 0.00003, # 0.003% on buy turn
        "brokerage_flat": 20.0,
        "brokerage_pct": 0.0005,   # 0.05% cap
        "sebi_turnover": 0.000001,  # ₹10 / crore (0.0001%)
    },
    "NSE_EQUITY_DELIVERY": {
        "stt_sell": 0.001,         # 0.1% on sell turn
        "stt_buy": 0.001,          # 0.1% on buy turn
        "exchange_txn": 0.0000297,  # 0.00297% on both turns
        "stamp_duty_buy": 0.00015, # 0.015% on buy turn
        "brokerage_flat": 20.0,
        "brokerage_pct": 0.0005,
        "sebi_turnover": 0.000001,
    },
    "NSE_INDEX_FUTURES": {
        "stt_sell": 0.0002,        # 0.02% on sell turn (Budget 2024 revised)
        "stt_buy": 0.0,
        "exchange_txn": 0.0000173, # 0.00173% on both turns
        "stamp_duty_buy": 0.00002, # 0.002% on buy turn
        "brokerage_flat": 20.0,
        "brokerage_pct": 0.0005,
        "sebi_turnover": 0.000001,
    },
    "NSE_INDEX_OPTIONS": {
        "stt_sell": 0.001,         # 0.1% on sell premium turnover
        "stt_buy": 0.0,
        "exchange_txn": 0.0003503, # 0.03503% on premium turnover
        "stamp_duty_buy": 0.00003, # 0.003% on buy premium turn
        "brokerage_flat": 20.0,
        "brokerage_pct": 0.0005,
        "sebi_turnover": 0.000001,
    },
    "NSE_STOCK_FUTURES": {
        "stt_sell": 0.0002,        # 0.02% on sell turn
        "stt_buy": 0.0,
        "exchange_txn": 0.0000173, # 0.00173% on both turns
        "stamp_duty_buy": 0.00002, # 0.002% on buy turn
        "brokerage_flat": 20.0,
        "brokerage_pct": 0.0005,
        "sebi_turnover": 0.000001,
    },
    "NSE_STOCK_OPTIONS": {
        "stt_sell": 0.001,         # 0.1% on sell premium turnover
        "stt_buy": 0.0,
        "exchange_txn": 0.0003503, # 0.03503% on premium turnover
        "stamp_duty_buy": 0.00003, # 0.003% on buy premium turn
        "brokerage_flat": 20.0,
        "brokerage_pct": 0.0005,
        "sebi_turnover": 0.000001,
    },
}


@dataclass
class TradeCostBreakdown:
    """Itemized breakdown of all execution and regulatory costs for a trade."""

    market_segment: str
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
    is_estimated_model: bool = True


class CostModelEngine:
    """Calculates realistic transaction costs adhering to Indian exchange regulations across segments."""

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
        Calculates complete round-trip costs according to market segment tariffs:
        - Entry leg: Brokerage, Exchange Txn, Stamp Duty (on buy), GST, SEBI fee, Slippage
        - Exit leg: Brokerage, STT (on sell), Exchange Txn, GST, SEBI fee, Slippage
        """
        segment = config.market_segment if config.market_segment in SEGMENT_TARIFFS else "NSE_EQUITY_INTRADAY"
        tariff = SEGMENT_TARIFFS[segment]

        entry_turnover = entry_price * quantity
        exit_turnover = exit_price * quantity
        total_turnover = entry_turnover + exit_turnover

        # 1. Brokerage (flat ₹20 or 0.05% per executed order leg, whichever is lower)
        entry_brokerage = min(config.brokerage_flat, entry_turnover * config.brokerage_pct)
        exit_brokerage = min(config.brokerage_flat, exit_turnover * config.brokerage_pct)
        total_brokerage = round(entry_brokerage + exit_brokerage, 2)

        # 2. STT (Securities Transaction Tax)
        stt_sell_rate = config.stt_rate if config.stt_rate is not None else tariff["stt_sell"]
        stt_buy_rate = tariff.get("stt_buy", 0.0)

        if direction.upper() == "BUY":
            # Long trade: Buy entry, Sell exit
            stt = (entry_turnover * stt_buy_rate) + (exit_turnover * stt_sell_rate)
        else:
            # Short trade: Sell entry, Buy exit
            stt = (entry_turnover * stt_sell_rate) + (exit_turnover * stt_buy_rate)
        stt = round(stt, 2)

        # 3. Exchange Transaction Charges (NSE)
        exch_rate = config.exchange_txn_rate if config.exchange_txn_rate is not None else tariff["exchange_txn"]
        exchange_charges = round(total_turnover * exch_rate, 2)

        # 4. Stamp Duty (Charged on BUY turn only)
        stamp_rate = config.stamp_duty_rate if config.stamp_duty_rate is not None else tariff["stamp_duty_buy"]
        if direction.upper() == "BUY":
            stamp_duty = round(entry_turnover * stamp_rate, 2)
        else:
            stamp_duty = round(exit_turnover * stamp_rate, 2)

        # 5. SEBI Turnover Fee (₹10 / crore or 0.0001%)
        sebi_charges = round(total_turnover * config.sebi_turnover_rate, 2)

        # 6. GST (18% on Brokerage + Exchange Txn Charges + SEBI Fees)
        taxable_services = total_brokerage + exchange_charges + sebi_charges
        gst = round(taxable_services * config.gst_rate, 2)

        total_statutory = round(total_brokerage + stt + exchange_charges + gst + stamp_duty + sebi_charges, 2)

        # 7. Execution Slippage and Half-Spread Impact
        entry_slip_rate = (config.slippage_bps + config.spread_bps) / 10000.0
        exit_slip_rate = (config.slippage_bps + config.spread_bps) / 10000.0

        entry_slippage_cost = round(entry_turnover * entry_slip_rate, 2)
        exit_slippage_cost = round(exit_turnover * exit_slip_rate, 2)
        total_slippage = round(entry_slippage_cost + exit_slippage_cost, 2)

        return TradeCostBreakdown(
            market_segment=segment,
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
            is_estimated_model=True,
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
            # Buying leg -> Fill price moves upward (paying Ask / slippage)
            fill_price = raw_price * (1.0 + slip_pct)
        else:
            # Selling leg -> Fill price moves downward (receiving Bid / slippage)
            fill_price = raw_price * (1.0 - slip_pct)

        return round(fill_price, 2)
