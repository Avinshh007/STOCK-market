"""
GIFT Nifty Data Provider Interface.
Strictly enforces exchange licensing requirements (NSE International Exchange / NSE IX).
Marked LICENSE_REQUIRED until authorized data vendor distributor credentials are provided.
Does not attempt paywall or authentication bypass.
"""

from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, timezone
from backend.app.core.config import settings
from backend.app.core.logging import app_logger
from backend.app.services.global_market.provider_base import GlobalDataProvider, GlobalQuoteItem


class GiftNiftyProvider(GlobalDataProvider):
    """
    NSE IX GIFT Nifty futures market data integration interface.
    Adheres to exchange commercial data distributor licensing rules.
    """

    def __init__(self):
        super().__init__(
            name="GIFT_NIFTY_PROVIDER",
            is_enabled=True,
            license_required=True,
            timeout_seconds=5.0,
        )
        self.endpoint_url = "https://www.nseix.com/api/gift-nifty-feed"

    def fetch_quotes(self) -> Tuple[List[GlobalQuoteItem], Optional[int], Optional[str], float]:
        """
        Polls GIFT Nifty feed if authorized commercial distributor credentials are configured.
        Otherwise returns structured LICENSE_REQUIRED status without unauthorized scraping.
        """
        # Check for authorized data vendor credentials
        vendor_key = getattr(settings, "GIFT_NIFTY_API_KEY", None)
        if not vendor_key:
            return (
                [],
                None,
                "LICENSE_REQUIRED: Requires authorized NSE International Exchange (NSE IX) market data distributor credentials.",
                0.0,
            )

        # Authorized distributor path
        try:
            import requests

            start_time = datetime.now(timezone.utc)
            headers = {
                "Authorization": f"Bearer {vendor_key}",
                "Accept": "application/json",
                "User-Agent": "MarketAnalyzer/0.1.0 (Authorized Vendor Integration)",
            }
            resp = requests.get(self.endpoint_url, headers=headers, timeout=self.timeout_seconds)
            duration_ms = round((datetime.now(timezone.utc) - start_time).total_seconds() * 1000.0, 1)

            if resp.status_code == 200:
                data = resp.json()
                price = float(data.get("lastPrice", 0.0))
                prev = float(data.get("previousClose", price))
                chg = round(price - prev, 2)
                pct = round((chg / prev) * 100.0, 2) if prev > 0 else 0.0

                item = GlobalQuoteItem(
                    symbol="GIFT_NIFTY",
                    display_name="GIFT Nifty 50 Futures",
                    category="INDEX_DERIVATIVE",
                    price=price,
                    previous_close=prev,
                    change=chg,
                    change_pct=pct,
                    market_timestamp=datetime.now(timezone.utc),
                    retrieval_timestamp=datetime.now(timezone.utc),
                    freshness="FRESH",
                    data_source="NSE_IX_LICENSED",
                    is_simulated=False,
                    raw_metadata=data,
                )
                return [item], 200, None, duration_ms
            else:
                return [], resp.status_code, f"HTTP {resp.status_code} from NSE IX", duration_ms
        except Exception as exc:
            app_logger.warning("Error fetching licensed GIFT Nifty feed: {}", exc)
            return [], None, str(exc), 0.0

    def health_check(self) -> Dict[str, Any]:
        """Checks configuration and licensing authorization status."""
        vendor_key = getattr(settings, "GIFT_NIFTY_API_KEY", None)
        has_license = bool(vendor_key)
        return {
            "status": "OPERATIONAL" if has_license else "LICENSE_REQUIRED",
            "provider": self.name,
            "has_authorized_license": has_license,
            "endpoint_url": self.endpoint_url,
            "license_notes": "Proprietary NSE International Exchange index futures feed. Commercial data vendor contract required.",
            "error": None if has_license else "Requires authorized NSE IX distributor credentials",
        }
