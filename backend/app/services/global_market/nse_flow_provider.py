"""
NSE Official Institutional Cash Market Flow Provider.
Retrieves official end-of-day FII and DII gross purchases, gross sales, and net cash flow values.
Does not treat intraday numbers as definitive until official EOD publication.
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, date, timezone
import requests
from backend.app.core.logging import app_logger
from backend.app.services.global_market.provider_base import FlowItem


class NSEFlowProvider:
    """Fetches official daily FII and DII investment activity directly from NSE India disclosures."""

    def __init__(self, timeout_seconds: float = 6.0):
        self.name = "NSE_OFFICIAL_FLOWS"
        self.endpoint_url = "https://www.nseindia.com/api/fiidiiTradeReact"
        self.timeout_seconds = timeout_seconds
        self._user_agent = (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )

    def fetch_latest_flows(self) -> Tuple[Optional[FlowItem], Optional[int], Optional[str], float]:
        """
        Retrieves official daily cash market FII & DII figures.
        Returns: (flow_item, http_status_code, error_message, duration_ms)
        """
        start_time = datetime.now(timezone.utc)
        headers = {
            "User-Agent": self._user_agent,
            "Accept": "application/json, text/plain, */*",
            "Accept-Language": "en-US,en;q=0.9",
        }

        try:
            # First acquire a lightweight session cookie from base URL
            session = requests.Session()
            session.get("https://www.nseindia.com", headers=headers, timeout=self.timeout_seconds)

            resp = session.get(self.endpoint_url, headers=headers, timeout=self.timeout_seconds)
            duration_ms = round((datetime.now(timezone.utc) - start_time).total_seconds() * 1000.0, 1)

            if resp.status_code != 200:
                app_logger.warning("NSE FII/DII flow fetch returned HTTP {}: {}", resp.status_code, self.endpoint_url)
                return None, resp.status_code, f"HTTP {resp.status_code}", duration_ms

            data = resp.json()
            if not isinstance(data, list):
                return None, resp.status_code, "Invalid JSON structure from NSE API", duration_ms

            # Expected JSON structure:
            # [{'category': 'FII/FPI *', 'date': '12-Nov-2026', 'buyValue': '12500.5', 'sellValue': '14200.2', 'netValue': '-1699.7'},
            #  {'category': 'DII **', 'date': '12-Nov-2026', 'buyValue': '13800.0', 'sellValue': '11200.0', 'netValue': '2600.0'}]

            fii_record = None
            dii_record = None
            flow_date = None

            for row in data:
                cat = str(row.get("category", "")).upper()
                date_str = row.get("date", "")
                if "FII" in cat or "FPI" in cat:
                    fii_record = row
                    flow_date = date_str
                elif "DII" in cat:
                    dii_record = row
                    flow_date = date_str or flow_date

            if not fii_record or not dii_record:
                return None, resp.status_code, "Incomplete FII/DII categorization in NSE payload", duration_ms

            # Parse date (format: '12-Nov-2026')
            parsed_date = date.today()
            if flow_date:
                try:
                    parsed_date = datetime.strptime(flow_date.strip(), "%d-%b-%Y").date()
                except Exception:
                    pass

            def clean_val(v: Any) -> float:
                if v is None:
                    return 0.0
                if isinstance(v, (int, float)):
                    return float(v)
                s = str(v).replace(",", "").strip()
                return float(s) if s else 0.0

            f_buy = clean_val(fii_record.get("buyValue"))
            f_sell = clean_val(fii_record.get("sellValue"))
            f_net = clean_val(fii_record.get("netValue")) or round(f_buy - f_sell, 2)

            d_buy = clean_val(dii_record.get("buyValue"))
            d_sell = clean_val(dii_record.get("sellValue"))
            d_net = clean_val(dii_record.get("netValue")) or round(d_buy - d_sell, 2)

            comb_net = round(f_net + d_net, 2)
            now = datetime.now(timezone.utc)

            item = FlowItem(
                trading_date=parsed_date,
                fii_buy=f_buy,
                fii_sell=f_sell,
                fii_net=f_net,
                dii_buy=d_buy,
                dii_sell=d_sell,
                dii_net=d_net,
                combined_net=comb_net,
                market_segment="CASH",
                publication_time=now,
                source="NSE_INDIA_OFFICIAL",
                is_simulated=False,
                notes=f"Official cash market EOD trade figures for {parsed_date.isoformat()}.",
            )
            return item, 200, None, duration_ms
        except requests.exceptions.Timeout:
            dur = round((datetime.now(timezone.utc) - start_time).total_seconds() * 1000.0, 1)
            return None, None, f"Timeout after {self.timeout_seconds}s connecting to NSE API", dur
        except Exception as exc:
            dur = round((datetime.now(timezone.utc) - start_time).total_seconds() * 1000.0, 1)
            app_logger.debug("NSE FII/DII flow fetch skipped: {}", exc)
            return None, None, str(exc), dur
