"""
Yahoo Finance Global Market Data Provider.
Retrieves public international quotes for US indices, global commodities, and foreign exchange
using permitted public quote queries with rate-limit respect and timeout isolation.
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timezone
import requests
from backend.app.core.logging import app_logger
from backend.app.services.global_market.provider_base import GlobalDataProvider, GlobalQuoteItem

# Mapping of canonical symbols to Yahoo Finance ticker identifiers
TICKER_MAP = {
    "SPX": ("^GSPC", "S&P 500 Index", "US_EQUITY"),
    "IXIC": ("^IXIC", "Nasdaq Composite", "US_EQUITY"),
    "DJI": ("^DJI", "Dow Jones Industrial Average", "US_EQUITY"),
    "BRENT": ("BZ=F", "Brent Crude Oil", "COMMODITY"),
    "WTI": ("CL=F", "WTI Crude Oil", "COMMODITY"),
    "GOLD": ("GC=F", "Gold (COMEX)", "COMMODITY"),
    "USDINR": ("INR=X", "USD / INR", "CURRENCY"),
}


class YahooFinanceGlobalProvider(GlobalDataProvider):
    """Fetches public market quotes for international equity and commodity benchmarks."""

    def __init__(self):
        super().__init__(
            name="YAHOO_FINANCE_GLOBAL",
            is_enabled=True,
            license_required=False,
            timeout_seconds=6.0,
        )
        self._user_agent = "MarketAnalyzer/0.1.0 (Personal Research; Permitted Global Benchmarks)"

    def fetch_quotes(self) -> Tuple[List[GlobalQuoteItem], Optional[int], Optional[str], float]:
        """
        Polls quotes for US indices, commodities, and currency benchmarks.
        Returns: (items, http_status_code, error_message, duration_ms)
        """
        items: List[GlobalQuoteItem] = []
        start_time = datetime.now(timezone.utc)
        headers = {"User-Agent": self._user_agent, "Accept": "application/json"}

        symbols_param = ",".join(ticker for ticker, _, _ in TICKER_MAP.values())
        url = f"https://query1.finance.yahoo.com/v7/finance/quote?symbols={symbols_param}"

        try:
            resp = requests.get(url, headers=headers, timeout=self.timeout_seconds)
            duration_ms = round((datetime.now(timezone.utc) - start_time).total_seconds() * 1000.0, 1)

            if resp.status_code != 200:
                app_logger.warning("Yahoo Finance quote query returned HTTP {}: {}", resp.status_code, url)
                return [], resp.status_code, f"HTTP {resp.status_code}", duration_ms

            data = resp.json()
            quote_results = data.get("quoteResponse", {}).get("result", [])

            # Reverse map ticker -> (symbol, name, cat)
            reverse_map = {ticker: (sym, name, cat) for sym, (ticker, name, cat) in TICKER_MAP.items()}

            now = datetime.now(timezone.utc)
            for q in quote_results:
                ticker = q.get("symbol")
                if ticker in reverse_map:
                    canonical_sym, display_name, cat = reverse_map[ticker]
                    price = float(q.get("regularMarketPrice", 0.0))
                    prev = float(q.get("regularMarketPreviousClose", price))
                    chg = round(float(q.get("regularMarketChange", price - prev)), 2)
                    pct = round(float(q.get("regularMarketChangePercent", (chg / prev * 100.0) if prev > 0 else 0.0)), 2)

                    market_time_epoch = q.get("regularMarketTime")
                    mkt_dt = datetime.fromtimestamp(market_time_epoch, tz=timezone.utc) if market_time_epoch else now

                    items.append(
                        GlobalQuoteItem(
                            symbol=canonical_sym,
                            display_name=display_name,
                            category=cat,
                            price=price,
                            previous_close=prev,
                            change=chg,
                            change_pct=pct,
                            market_timestamp=mkt_dt,
                            retrieval_timestamp=now,
                            freshness="FRESH",
                            data_source="YAHOO_FINANCE_PUBLIC",
                            is_simulated=False,
                            raw_metadata={"regularMarketTime": market_time_epoch},
                        )
                    )

            return items, resp.status_code, None, duration_ms
        except requests.exceptions.Timeout:
            dur = round((datetime.now(timezone.utc) - start_time).total_seconds() * 1000.0, 1)
            return [], None, f"Timeout after {self.timeout_seconds}s", dur
        except Exception as exc:
            dur = round((datetime.now(timezone.utc) - start_time).total_seconds() * 1000.0, 1)
            app_logger.debug("Network error fetching Yahoo Finance global quotes: {}", exc)
            return [], None, str(exc), dur

    def health_check(self) -> Dict[str, Any]:
        """Performs endpoint reachability check."""
        try:
            start = datetime.now(timezone.utc)
            resp = requests.head(
                "https://query1.finance.yahoo.com/v7/finance/quote?symbols=^GSPC",
                timeout=self.timeout_seconds,
                headers={"User-Agent": self._user_agent},
            )
            lat = round((datetime.now(timezone.utc) - start).total_seconds() * 1000.0, 1)
            if resp.status_code in (200, 301, 302):
                return {"status": "HEALTHY", "provider": self.name, "latency_ms": lat, "error": None}
            return {"status": "DEGRADED", "provider": self.name, "latency_ms": lat, "error": f"HTTP {resp.status_code}"}
        except Exception as exc:
            return {"status": "ERROR", "provider": self.name, "latency_ms": None, "error": str(exc)}
