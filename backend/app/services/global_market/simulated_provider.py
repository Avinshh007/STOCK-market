"""
Simulated Global Market and Institutional Flow Data Provider.
Generates mathematically consistent, realistic test quotes and FII/DII cash flows
with explicit simulated provenance for offline, testing, and sandbox environments.
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, date, timedelta, timezone
from backend.app.services.global_market.provider_base import GlobalDataProvider, GlobalQuoteItem, FlowItem


# Baseline specification of all 9 tracked global instruments
INSTRUMENT_SPECS = [
    {
        "symbol": "SPX",
        "display_name": "S&P 500 Index",
        "category": "US_EQUITY",
        "exchange": "CBOE",
        "currency": "USD",
        "base_price": 5864.67,
        "prev_close": 5842.49,
        "license_required": False,
    },
    {
        "symbol": "IXIC",
        "display_name": "Nasdaq Composite",
        "category": "US_EQUITY",
        "exchange": "NASDAQ",
        "currency": "USD",
        "base_price": 18367.19,
        "prev_close": 18276.65,
        "license_required": False,
    },
    {
        "symbol": "DJI",
        "display_name": "Dow Jones Industrial Average",
        "category": "US_EQUITY",
        "exchange": "NYSE",
        "currency": "USD",
        "base_price": 42863.86,
        "prev_close": 42790.31,
        "license_required": False,
    },
    {
        "symbol": "BRENT",
        "display_name": "Brent Crude Oil",
        "category": "COMMODITY",
        "exchange": "ICE",
        "currency": "USD",
        "base_price": 74.29,
        "prev_close": 74.85,
        "license_required": False,
    },
    {
        "symbol": "WTI",
        "display_name": "WTI Crude Oil",
        "category": "COMMODITY",
        "exchange": "NYMEX",
        "currency": "USD",
        "base_price": 70.38,
        "prev_close": 70.82,
        "license_required": False,
    },
    {
        "symbol": "GOLD",
        "display_name": "Gold (COMEX)",
        "category": "COMMODITY",
        "exchange": "COMEX",
        "currency": "USD",
        "base_price": 2684.50,
        "prev_close": 2679.20,
        "license_required": False,
    },
    {
        "symbol": "USDINR",
        "display_name": "USD / INR",
        "category": "CURRENCY",
        "exchange": "FX",
        "currency": "INR",
        "base_price": 84.38,
        "prev_close": 84.34,
        "license_required": False,
    },
    {
        "symbol": "INDIA_VIX",
        "display_name": "India VIX",
        "category": "VOLATILITY",
        "exchange": "NSE",
        "currency": "INR",
        "base_price": 14.18,
        "prev_close": 14.52,
        "license_required": False,
    },
    {
        "symbol": "GIFT_NIFTY",
        "display_name": "GIFT Nifty 50 Futures",
        "category": "INDEX_DERIVATIVE",
        "exchange": "NSE_IX",
        "currency": "USD",
        "base_price": 24815.00,
        "prev_close": 24730.00,
        "license_required": True,
        "license_notes": "Requires NSE IX Market Data Vendor Agreement.",
    },
]


class SimulatedGlobalProvider(GlobalDataProvider):
    """Generates synthetic multi-asset quotes and FII/DII cash flow datasets."""

    def __init__(self):
        super().__init__(
            name="SIMULATED_GLOBAL_FEED",
            is_enabled=True,
            license_required=False,
            timeout_seconds=1.0,
        )

    def fetch_quotes(self) -> Tuple[List[GlobalQuoteItem], Optional[int], Optional[str], float]:
        """Returns realistic point-in-time quotes for all 9 instruments."""
        now = datetime.now(timezone.utc)
        items: List[GlobalQuoteItem] = []

        for spec in INSTRUMENT_SPECS:
            price = spec["base_price"]
            prev = spec["prev_close"]
            change = round(price - prev, 2)
            pct = round((change / prev) * 100.0, 2)

            items.append(
                GlobalQuoteItem(
                    symbol=spec["symbol"],
                    display_name=spec["display_name"],
                    category=spec["category"],
                    price=price,
                    previous_close=prev,
                    change=change,
                    change_pct=pct,
                    market_timestamp=now,
                    retrieval_timestamp=now,
                    freshness="FRESH",
                    data_source="SIMULATED_TEST_PROVIDER",
                    is_simulated=True,
                    raw_metadata={"note": "Synthesized benchmark test quote for testing & offline sandbox"},
                )
            )

        return items, 200, None, 4.5

    def generate_flow_history(self, days: int = 25) -> List[FlowItem]:
        """
        Generates realistic historical daily FII and DII cash market net figures.
        Models typical institutional dynamics: FII selling absorbed by domestic institutional funds.
        """
        flows: List[FlowItem] = []
        today = date.today()
        # Seed realistic pattern
        fii_daily_patterns = [
            (-2345.50, 10250.00, 12595.50),
            (-1890.20, 11400.00, 13290.20),
            (-3120.80, 9850.00, 12970.80),
            (1450.60, 14200.00, 12749.40),
            (-2870.40, 10500.00, 13370.40),
            (-1450.00, 11800.00, 13250.00),
            (-2100.30, 10900.00, 13000.30),
            (850.20, 13100.00, 12249.80),
            (-3450.70, 9500.00, 12950.70),
            (-1780.50, 11200.00, 12980.50),
            (-2650.00, 10400.00, 13050.00),
            (1200.40, 13800.00, 12599.60),
            (-1950.80, 11100.00, 13050.80),
            (-3200.10, 9700.00, 12900.10),
            (620.50, 12900.00, 12279.50),
            (-2410.20, 10600.00, 13010.20),
            (-1580.40, 11500.00, 13080.40),
            (-2890.60, 10100.00, 12990.60),
            (1780.00, 14500.00, 12720.00),
            (-2150.50, 10800.00, 12950.50),
            (-3600.20, 9400.00, 13000.20),
            (-1250.30, 11700.00, 12950.30),
            (940.80, 13300.00, 12359.20),
            (-2740.10, 10300.00, 13040.10),
            (-1820.60, 11300.00, 13120.60),
        ]

        dii_daily_patterns = [
            (2980.40, 13450.00, 10469.60),
            (2450.80, 12800.00, 10349.20),
            (3680.10, 14100.00, 10419.90),
            (-450.20, 10900.00, 11350.20),
            (3120.50, 13600.00, 10479.50),
            (2100.70, 12400.00, 10299.30),
            (2750.00, 13100.00, 10350.00),
            (-210.40, 11200.00, 11410.40),
            (3890.30, 14500.00, 10609.70),
            (2340.60, 12700.00, 10359.40),
            (3050.20, 13500.00, 10449.80),
            (-680.50, 10600.00, 11280.50),
            (2580.40, 12900.00, 10319.60),
            (3720.80, 14200.00, 10479.20),
            (-120.30, 11400.00, 11520.30),
            (2890.50, 13300.00, 10409.50),
            (2150.20, 12500.00, 10349.80),
            (3340.70, 13800.00, 10459.30),
            (-890.10, 10400.00, 11290.10),
            (2670.30, 13000.00, 10329.70),
            (4120.60, 14800.00, 10679.40),
            (1980.40, 12300.00, 10319.60),
            (-340.20, 11100.00, 11440.20),
            (3250.80, 13700.00, 10449.20),
            (2480.10, 12800.00, 10319.90),
        ]

        cal_day = today
        idx = 0
        while len(flows) < days:
            cal_day -= timedelta(days=1)
            # Skip Saturday and Sunday
            if cal_day.weekday() >= 5:
                continue

            f_net, f_buy, f_sell = fii_daily_patterns[idx % len(fii_daily_patterns)]
            d_net, d_buy, d_sell = dii_daily_patterns[idx % len(dii_daily_patterns)]
            comb_net = round(f_net + d_net, 2)

            pub_time = datetime.combine(cal_day, datetime.min.time(), tzinfo=timezone.utc).replace(hour=18, minute=30)

            flows.append(
                FlowItem(
                    trading_date=cal_day,
                    fii_buy=f_buy,
                    fii_sell=f_sell,
                    fii_net=f_net,
                    dii_buy=d_buy,
                    dii_sell=d_sell,
                    dii_net=d_net,
                    combined_net=comb_net,
                    market_segment="CASH",
                    publication_time=pub_time,
                    source="SIMULATED_TEST_FIXTURE",
                    is_simulated=True,
                    notes="Synthesized end-of-day cash market institutional flow fixture for validation.",
                )
            )
            idx += 1

        flows.sort(key=lambda x: x.trading_date)
        return flows

    def health_check(self) -> Dict[str, Any]:
        """Diagnostic state check."""
        return {
            "status": "HEALTHY",
            "provider": self.name,
            "latency_ms": 1.5,
            "instruments_available": len(INSTRUMENT_SPECS),
            "error": None,
        }
