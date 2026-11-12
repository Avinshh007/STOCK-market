"""
Base interfaces and data structures for Global Market Data and Institutional Flow Providers.
"""

from abc import ABC, abstractmethod
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime, date, timezone
from pydantic import BaseModel, ConfigDict


class GlobalQuoteItem(BaseModel):
    """Normalized quote item for an international index, commodity, currency, or volatility gauge."""

    model_config = ConfigDict(from_attributes=True)

    symbol: str
    display_name: str
    category: str  # US_EQUITY, COMMODITY, CURRENCY, VOLATILITY, INDEX_DERIVATIVE
    price: float
    previous_close: float
    change: float
    change_pct: float
    market_timestamp: datetime
    retrieval_timestamp: datetime = datetime.now(timezone.utc)
    freshness: str = "FRESH"
    data_source: str
    is_simulated: bool = False
    raw_metadata: Optional[Dict[str, Any]] = None


class FlowItem(BaseModel):
    """Normalized institutional cash market flow figure in ₹ Crores."""

    model_config = ConfigDict(from_attributes=True)

    trading_date: date
    fii_buy: float
    fii_sell: float
    fii_net: float
    dii_buy: float
    dii_sell: float
    dii_net: float
    combined_net: float
    market_segment: str = "CASH"
    publication_time: datetime
    source: str
    is_simulated: bool = False
    notes: Optional[str] = None


class GlobalDataProvider(ABC):
    """Abstract interface for international market data and institutional flow providers."""

    def __init__(
        self,
        name: str,
        is_enabled: bool = True,
        license_required: bool = False,
        timeout_seconds: float = 6.0,
    ):
        self.name = name
        self.is_enabled = is_enabled
        self.license_required = license_required
        self.timeout_seconds = timeout_seconds

    @abstractmethod
    def fetch_quotes(self) -> Tuple[List[GlobalQuoteItem], Optional[int], Optional[str], float]:
        """
        Fetches latest quotes from data provider.
        Returns: (items, http_status_code, error_message, duration_ms)
        """
        pass

    @abstractmethod
    def health_check(self) -> Dict[str, Any]:
        """Performs a lightweight endpoint health diagnostic."""
        pass
