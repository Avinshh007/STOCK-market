"""
Resilient API Client for communicating with the FastAPI backend.
"""

from typing import Any, Dict, List, Optional
from datetime import datetime
import requests
from frontend.streamlit.config import BACKEND_API_BASE_URL, REQUEST_TIMEOUT_SECONDS


class BackendAPIClient:
    """Client for querying the Market Analyzer backend REST endpoints."""

    def __init__(self, base_url: str = BACKEND_API_BASE_URL, timeout: int = REQUEST_TIMEOUT_SECONDS):
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def check_connection(self) -> bool:
        """Verifies whether the backend server is reachable."""
        try:
            res = requests.get(f"{self.base_url}/health", timeout=self.timeout)
            return res.status_code == 200
        except Exception:
            return False

    def get_health(self) -> Optional[Dict[str, Any]]:
        """Queries basic health status."""
        try:
            res = requests.get(f"{self.base_url}/health", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_detailed_health(self) -> Optional[Dict[str, Any]]:
        """Queries detailed system and database health."""
        try:
            res = requests.get(f"{self.base_url}/health/detailed", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_system_overview(self) -> Optional[Dict[str, Any]]:
        """Queries system overview and module health."""
        try:
            res = requests.get(f"{self.base_url}/system/overview", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_modules(self) -> List[Dict[str, Any]]:
        """Queries all registered system modules."""
        try:
            res = requests.get(f"{self.base_url}/system/modules", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def get_intelligence_sources(self, category: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Queries Market Intelligence Hub sources."""
        params = {}
        if category and category != "All":
            params["category"] = category
        try:
            res = requests.get(f"{self.base_url}/intelligence/sources", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def toggle_source(self, source_id: int, is_enabled: bool) -> bool:
        """Toggles an intelligence source status."""
        try:
            res = requests.post(
                f"{self.base_url}/intelligence/sources/{source_id}/toggle",
                json={"is_enabled": is_enabled},
                timeout=self.timeout,
            )
            return res.status_code == 200
        except Exception:
            return False

    # --- Upstox Authentication Endpoints ---

    def get_upstox_status(self) -> Optional[Dict[str, Any]]:
        """Queries current Upstox session and token validity status."""
        try:
            res = requests.get(f"{self.base_url}/upstox/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_upstox_auth_url(self) -> Optional[Dict[str, Any]]:
        """Fetches the official Upstox OAuth2 dialog authorization URL."""
        try:
            res = requests.get(f"{self.base_url}/upstox/auth/url", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def upstox_logout(self) -> bool:
        """Deactivates active Upstox session."""
        try:
            res = requests.post(f"{self.base_url}/upstox/auth/logout", timeout=self.timeout)
            return res.status_code == 200
        except Exception:
            return False

    # --- Instrument Master Endpoints ---

    def get_instrument_status(self) -> Optional[Dict[str, Any]]:
        """Queries instrument master telemetry and counts."""
        try:
            res = requests.get(f"{self.base_url}/instruments/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def search_instruments(
        self,
        query: str,
        asset_type: Optional[str] = None,
        exchange: Optional[str] = None,
        limit: int = 50,
    ) -> Optional[Dict[str, Any]]:
        """Searches tradable instruments by symbol or company name."""
        params = {"q": query, "limit": limit}
        if asset_type and asset_type != "All":
            params["asset_type"] = asset_type
        if exchange and exchange != "All":
            params["exchange"] = exchange
        try:
            res = requests.get(f"{self.base_url}/instruments/search", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_instruments(
        self,
        page: int = 1,
        page_size: int = 50,
        asset_type: Optional[str] = None,
        exchange: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Queries paginated instruments catalog."""
        params = {"page": page, "page_size": page_size}
        if asset_type and asset_type != "All":
            params["asset_type"] = asset_type
        if exchange and exchange != "All":
            params["exchange"] = exchange
        try:
            res = requests.get(f"{self.base_url}/instruments", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def refresh_instruments(self) -> Optional[Dict[str, Any]]:
        """Triggers a download and index refresh of the Upstox instrument master."""
        try:
            res = requests.post(f"{self.base_url}/instruments/refresh", timeout=30.0)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_instrument_by_key(self, instrument_key: str) -> Optional[Dict[str, Any]]:
        """Retrieves details for a specific instrument key."""
        try:
            res = requests.get(f"{self.base_url}/instruments/{instrument_key}", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    # --- Market Data & Simulated Live Feed Endpoints ---

    def get_market_feed_status(self) -> Optional[Dict[str, Any]]:
        """Queries live feed connection status and simulation parameters."""
        try:
            res = requests.get(f"{self.base_url}/market/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_market_candles(
        self,
        instrument_key: str = "NSE_INDEX|Nifty 50",
        timeframe: str = "1m",
        page: int = 1,
        page_size: int = 100,
    ) -> Optional[Dict[str, Any]]:
        """Queries historical OHLCV candles."""
        params = {
            "instrument_key": instrument_key,
            "timeframe": timeframe,
            "page": page,
            "page_size": page_size,
        }
        try:
            res = requests.get(f"{self.base_url}/market/candles", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_market_latest(self, instrument_key: Optional[str] = None) -> List[Dict[str, Any]]:
        """Queries latest quote snapshot(s)."""
        params = {}
        if instrument_key:
            params["instrument_key"] = instrument_key
        try:
            res = requests.get(f"{self.base_url}/market/latest", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def get_market_instruments(self) -> List[str]:
        """Queries list of active instruments in market feed."""
        try:
            res = requests.get(f"{self.base_url}/market/instruments", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def get_market_data_quality(self, instrument_key: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Queries data quality telemetry and anomalies."""
        params = {}
        if instrument_key:
            params["instrument_key"] = instrument_key
        try:
            res = requests.get(f"{self.base_url}/market/data-quality", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def start_market_simulation(self) -> bool:
        """Starts the simulated market feed."""
        try:
            res = requests.post(f"{self.base_url}/market/simulation/start", timeout=self.timeout)
            return res.status_code == 200
        except Exception:
            return False

    def stop_market_simulation(self) -> bool:
        """Stops the simulated market feed."""
        try:
            res = requests.post(f"{self.base_url}/market/simulation/stop", timeout=self.timeout)
            return res.status_code == 200
        except Exception:
            return False

    # --- Analytics & Technical Indicators Endpoints ---

    def get_indicators(
        self,
        instrument_key: str = "NSE_INDEX|Nifty 50",
        timeframe: str = "5m",
        limit: int = 250,
    ) -> Optional[Dict[str, Any]]:
        """Queries computed technical indicators."""
        params = {"instrument_key": instrument_key, "timeframe": timeframe, "limit": limit}
        try:
            res = requests.get(f"{self.base_url}/analytics/indicators", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_market_structure(
        self,
        instrument_key: str = "NSE_INDEX|Nifty 50",
        timeframe: str = "5m",
    ) -> Optional[Dict[str, Any]]:
        """Queries complete market structure summary."""
        params = {"instrument_key": instrument_key, "timeframe": timeframe}
        try:
            res = requests.get(f"{self.base_url}/analytics/market-structure", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_support_resistance(
        self,
        instrument_key: str = "NSE_INDEX|Nifty 50",
        timeframe: str = "5m",
        window: int = 2,
    ) -> Optional[Dict[str, Any]]:
        """Queries confirmed support and resistance zones."""
        params = {"instrument_key": instrument_key, "timeframe": timeframe, "window": window}
        try:
            res = requests.get(f"{self.base_url}/analytics/support-resistance", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_pivots(self, instrument_key: str = "NSE_INDEX|Nifty 50") -> Optional[Dict[str, Any]]:
        """Queries daily pivot points."""
        params = {"instrument_key": instrument_key}
        try:
            res = requests.get(f"{self.base_url}/analytics/pivots", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_candle_patterns(
        self,
        instrument_key: str = "NSE_INDEX|Nifty 50",
        timeframe: str = "5m",
        limit: int = 200,
    ) -> Optional[Dict[str, Any]]:
        """Queries detected candlestick patterns."""
        params = {"instrument_key": instrument_key, "timeframe": timeframe, "limit": limit}
        try:
            res = requests.get(f"{self.base_url}/analytics/candle-patterns", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_trend(
        self,
        instrument_key: str = "NSE_INDEX|Nifty 50",
        timeframe: str = "5m",
    ) -> Optional[Dict[str, Any]]:
        """Queries multi-factor trend classification."""
        params = {"instrument_key": instrument_key, "timeframe": timeframe}
        try:
            res = requests.get(f"{self.base_url}/analytics/trend", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    # --- Options Analytics & Derivatives Endpoints ---

    def get_option_chain(
        self,
        underlying_key: str = "NSE_INDEX|Nifty 50",
        expiry: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Queries full option chain with CE/PE matrix and Greeks."""
        params = {"underlying_key": underlying_key}
        if expiry:
            params["expiry"] = expiry
        try:
            res = requests.get(f"{self.base_url}/options/chain", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_option_greeks(
        self,
        underlying_key: str = "NSE_INDEX|Nifty 50",
        expiry: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Queries option Greeks table."""
        params = {"underlying_key": underlying_key}
        if expiry:
            params["expiry"] = expiry
        try:
            res = requests.get(f"{self.base_url}/options/greeks", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_option_pcr(
        self,
        underlying_key: str = "NSE_INDEX|Nifty 50",
        expiry: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Queries Put-Call Ratio analytics."""
        params = {"underlying_key": underlying_key}
        if expiry:
            params["expiry"] = expiry
        try:
            res = requests.get(f"{self.base_url}/options/pcr", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_option_max_pain(
        self,
        underlying_key: str = "NSE_INDEX|Nifty 50",
        expiry: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Queries Max Pain strike and payout distribution table."""
        params = {"underlying_key": underlying_key}
        if expiry:
            params["expiry"] = expiry
        try:
            res = requests.get(f"{self.base_url}/options/max-pain", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_option_oi_analysis(
        self,
        underlying_key: str = "NSE_INDEX|Nifty 50",
        expiry: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Queries Open Interest distribution, concentration, and buildup."""
        params = {"underlying_key": underlying_key}
        if expiry:
            params["expiry"] = expiry
        try:
            res = requests.get(f"{self.base_url}/options/oi-analysis", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_option_iv_analysis(
        self,
        underlying_key: str = "NSE_INDEX|Nifty 50",
        expiry: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        """Queries Implied Volatility skew, ATM IV, and percentile."""
        params = {"underlying_key": underlying_key}
        if expiry:
            params["expiry"] = expiry
        try:
            res = requests.get(f"{self.base_url}/options/iv-analysis", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_option_expiry_analysis(
        self,
        underlying_key: str = "NSE_INDEX|Nifty 50",
    ) -> Optional[Dict[str, Any]]:
        """Queries comparative metrics across upcoming expiries."""
        params = {"underlying_key": underlying_key}
        try:
            res = requests.get(f"{self.base_url}/options/expiry-analysis", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def start_options_simulation(self) -> bool:
        """Starts options simulation feed."""
        try:
            res = requests.post(f"{self.base_url}/options/simulation/start", timeout=self.timeout)
            return res.status_code == 200
        except Exception:
            return False

    def stop_options_simulation(self) -> bool:
        """Stops options simulation feed."""
        try:
            res = requests.post(f"{self.base_url}/options/simulation/stop", timeout=self.timeout)
            return res.status_code == 200
        except Exception:
            return False

    # --- News Intelligence & Sentiment Endpoints ---

    def get_news_sources(self, category: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Queries all registered intelligence sources with operational status."""
        params = {}
        if category and category != "All":
            params["category"] = category
        try:
            res = requests.get(f"{self.base_url}/news/sources", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def toggle_news_source(self, source_id: int, is_enabled: bool) -> bool:
        """Toggles an intelligence source enabled/disabled state."""
        try:
            res = requests.post(
                f"{self.base_url}/news/sources/{source_id}/toggle",
                json={"is_enabled": is_enabled},
                timeout=self.timeout,
            )
            return res.status_code == 200
        except Exception:
            return False

    def sync_news(self, source_id: Optional[int] = None) -> Optional[Dict[str, Any]]:
        """Triggers news feed ingestion sync."""
        params = {}
        if source_id:
            params["source_id"] = source_id
        try:
            res = requests.post(f"{self.base_url}/news/sync", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_news_articles(
        self,
        page: int = 1,
        page_size: int = 20,
        source_name: Optional[str] = None,
        category: Optional[str] = None,
        ticker: Optional[str] = None,
        sentiment_label: Optional[str] = None,
        impact_rating: Optional[str] = None,
        min_sentiment: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        """Queries paginated financial news articles with filters."""
        params: Dict[str, Any] = {"page": page, "page_size": page_size}
        if source_name and source_name != "All":
            params["source_name"] = source_name
        if category and category != "All":
            params["category"] = category
        if ticker and ticker != "All":
            params["ticker"] = ticker
        if sentiment_label and sentiment_label != "All":
            params["sentiment_label"] = sentiment_label
        if impact_rating and impact_rating != "All":
            params["impact_rating"] = impact_rating
        if min_sentiment is not None:
            params["min_sentiment"] = min_sentiment

        try:
            res = requests.get(f"{self.base_url}/news/articles", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_market_sentiment_summary(self, time_window_hours: int = 24) -> Optional[Dict[str, Any]]:
        """Queries overall Market News Sentiment Index and breakdown."""
        params = {"time_window_hours": time_window_hours}
        try:
            res = requests.get(f"{self.base_url}/news/sentiment/summary", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_market_events(self, limit: int = 20) -> Optional[Dict[str, Any]]:
        """Queries detected corporate and macroeconomic events."""
        params = {"limit": limit}
        try:
            res = requests.get(f"{self.base_url}/news/events", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_news_status(self) -> Optional[Dict[str, Any]]:
        """Queries comprehensive news system status and source verification audit."""
        try:
            res = requests.get(f"{self.base_url}/news/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_entities_intelligence(self) -> Optional[Dict[str, Any]]:
        """Queries aggregated entity tracking and sentiment intelligence."""
        try:
            res = requests.get(f"{self.base_url}/news/entities", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_impact_analysis(self, time_window_hours: int = 48) -> Optional[Dict[str, Any]]:
        """Queries news articles grouped by impact horizon (Intraday, Short-term, Structural)."""
        params = {"time_window_hours": time_window_hours}
        try:
            res = requests.get(f"{self.base_url}/news/impact", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_news_digest(self, time_window_hours: int = 24) -> Optional[Dict[str, Any]]:
        """Queries executive daily or intraday financial intelligence digest."""
        params = {"time_window_hours": time_window_hours}
        try:
            res = requests.get(f"{self.base_url}/news/digest", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_news_sync_logs(self, page: int = 1, page_size: int = 20) -> Optional[Dict[str, Any]]:
        """Queries audit trail of feed synchronization attempts."""
        params = {"page": page, "page_size": page_size}
        try:
            res = requests.get(f"{self.base_url}/news/sync-logs", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    # =========================================================================
    # Phase 6: Global Market & Institutional Flow Endpoints
    # =========================================================================

    def get_global_status(self) -> Optional[Dict[str, Any]]:
        """Queries global market & flow system telemetry (Module 10 & 11)."""
        try:
            res = requests.get(f"{self.base_url}/global/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_global_instruments(self, category: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Queries registered global instruments."""
        params = {}
        if category:
            params["category"] = category
        try:
            res = requests.get(f"{self.base_url}/global/instruments", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_global_snapshots(
        self, symbol: Optional[str] = None, page: int = 1, page_size: int = 50
    ) -> Optional[Dict[str, Any]]:
        """Queries historical global market quote snapshots."""
        params = {"page": page, "page_size": page_size}
        if symbol:
            params["symbol"] = symbol
        try:
            res = requests.get(f"{self.base_url}/global/snapshots", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_global_summary(self) -> Optional[Dict[str, Any]]:
        """Queries categorized overview of US indices, commodities, currencies, volatility, and GIFT Nifty."""
        try:
            res = requests.get(f"{self.base_url}/global/summary", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_global_cues(self) -> Optional[Dict[str, Any]]:
        """Queries explainable multi-factor global risk synthesis and Indian market bias."""
        try:
            res = requests.get(f"{self.base_url}/global/cues", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_global_sync_logs(
        self, page: int = 1, page_size: int = 20, provider: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        """Queries provider synchronization telemetry logs."""
        params = {"page": page, "page_size": page_size}
        if provider:
            params["provider"] = provider
        try:
            res = requests.get(f"{self.base_url}/global/sync-logs", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def sync_global_market(self) -> Optional[Dict[str, Any]]:
        """Triggers synchronization across all global providers and institutional flows."""
        try:
            res = requests.post(f"{self.base_url}/global/sync", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_flow_status(self) -> Optional[Dict[str, Any]]:
        """Queries institutional flow current status."""
        try:
            res = requests.get(f"{self.base_url}/flows/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_latest_flow(self) -> Optional[Dict[str, Any]]:
        """Queries most recent official or test daily institutional cash flow record."""
        try:
            res = requests.get(f"{self.base_url}/flows/latest", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_flow_history(
        self,
        page: int = 1,
        page_size: int = 20,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None,
        market_segment: str = "CASH",
    ) -> Optional[Dict[str, Any]]:
        """Queries paginated daily institutional cash flows."""
        params = {"page": page, "page_size": page_size, "market_segment": market_segment}
        if start_date:
            params["start_date"] = start_date
        if end_date:
            params["end_date"] = end_date
        try:
            res = requests.get(f"{self.base_url}/flows/history", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_flow_summary(self, market_segment: str = "CASH") -> Optional[Dict[str, Any]]:
        """Queries 5d/10d/20d cumulative flows, trend directions, and institutional divergence."""
        params = {"market_segment": market_segment}
        try:
            res = requests.get(f"{self.base_url}/flows/summary", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    # =========================================================================
    # Phase 7: Multi-Factor Market Bias Engine Endpoints (Module 12)
    # =========================================================================

    def get_bias_status(self) -> Optional[Dict[str, Any]]:
        """Queries Module 12 status, supported instruments, and evaluation count."""
        try:
            res = requests.get(f"{self.base_url}/bias/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_latest_bias(
        self, symbol: str = "NIFTY 50", force_refresh: bool = False
    ) -> Optional[Dict[str, Any]]:
        """Queries latest directional bias, scores, conviction, and scenarios."""
        params = {"symbol": symbol, "force_refresh": force_refresh}
        try:
            res = requests.get(f"{self.base_url}/bias/latest", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_bias_for_instrument(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Queries bias evaluation for a specific symbol."""
        try:
            res = requests.get(f"{self.base_url}/bias/instrument/{symbol}", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_timeframe_analysis(self, symbol: str) -> Optional[List[Dict[str, Any]]]:
        """Queries multi-timeframe directional assessments (5m, 15m, 30m, 1h, 1d)."""
        try:
            res = requests.get(f"{self.base_url}/bias/timeframes/{symbol}", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_market_scenarios(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Queries conditional Bullish, Bearish, and Neutral market scenarios."""
        try:
            res = requests.get(f"{self.base_url}/bias/scenarios/{symbol}", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_bias_factors(self, symbol: str) -> Optional[List[Dict[str, Any]]]:
        """Queries breakdown across all 7 intelligence factors."""
        try:
            res = requests.get(f"{self.base_url}/bias/factors/{symbol}", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_bias_history(
        self, symbol: Optional[str] = None, page: int = 1, page_size: int = 20
    ) -> Optional[Dict[str, Any]]:
        """Queries historical market bias evaluation snapshot records."""
        params = {"page": page, "page_size": page_size}
        if symbol:
            params["symbol"] = symbol
        try:
            res = requests.get(f"{self.base_url}/bias/history", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def evaluate_market_bias(
        self, symbol: str = "NIFTY 50", timeframe: str = "COMPOSITE"
    ) -> Optional[Dict[str, Any]]:
        """Triggers fresh on-demand multi-factor evaluation."""
        payload = {"symbol": symbol, "timeframe": timeframe, "force_refresh": True}
        try:
            res = requests.post(f"{self.base_url}/bias/evaluate", json=payload, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_bias_config(self) -> Optional[Dict[str, Any]]:
        """Queries active scoring framework profile, weights, and thresholds."""
        try:
            res = requests.get(f"{self.base_url}/bias/config", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    # -------------------------------------------------------------
    # Module 13 & 14: Backtesting Engine & Strategy Validation (Phase 8)
    # -------------------------------------------------------------
    def get_backtest_status(self) -> Optional[Dict[str, Any]]:
        """Queries operational telemetry for Modules 13 and 14."""
        try:
            res = requests.get(f"{self.base_url}/backtest/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_backtest_datasets(self) -> Optional[List[Dict[str, Any]]]:
        """Queries catalog of registered historical datasets."""
        try:
            res = requests.get(f"{self.base_url}/backtest/datasets", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_backtest_strategies(self) -> Optional[List[Dict[str, Any]]]:
        """Queries registered strategy templates."""
        try:
            res = requests.get(f"{self.base_url}/backtest/strategies", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def run_backtest(self, payload: Dict[str, Any], persist: bool = True) -> Optional[Dict[str, Any]]:
        """Executes event-driven backtesting run."""
        try:
            res = requests.post(f"{self.base_url}/backtest/run", json=payload, params={"persist": persist}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_backtest_runs(self, skip: int = 0, limit: int = 20) -> Optional[List[Dict[str, Any]]]:
        """Queries past backtest execution run history."""
        try:
            res = requests.get(f"{self.base_url}/backtest/runs", params={"skip": skip, "limit": limit}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_backtest_run_details(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Queries detailed results for a specific backtest run."""
        try:
            res = requests.get(f"{self.base_url}/backtest/runs/{run_id}", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_backtest_trades(self, run_id: str, skip: int = 0, limit: int = 100) -> Optional[List[Dict[str, Any]]]:
        """Queries individual simulated trades for a run."""
        try:
            res = requests.get(f"{self.base_url}/backtest/runs/{run_id}/trades", params={"skip": skip, "limit": limit}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_backtest_metrics(self, run_id: str) -> Optional[Dict[str, Any]]:
        """Queries performance and risk metrics for a run."""
        try:
            res = requests.get(f"{self.base_url}/backtest/runs/{run_id}/metrics", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def evaluate_predictions(self, symbol: str = "NIFTY 50", horizons: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Evaluates historical bias snapshots against realized future prices."""
        params = {"symbol": symbol}
        if horizons:
            params["horizons"] = horizons
        try:
            res = requests.post(f"{self.base_url}/backtest/evaluate-predictions", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def run_walk_forward(self, payload: Dict[str, Any], num_windows: int = 3) -> Optional[Dict[str, Any]]:
        """Executes walk-forward rolling window out-of-sample validation."""
        try:
            res = requests.post(f"{self.base_url}/backtest/walk-forward", json=payload, params={"num_windows": num_windows}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_benchmarks(self, symbol: str = "NIFTY 50", timeframe: str = "15m") -> Optional[List[Dict[str, Any]]]:
        """Queries baseline benchmark strategies (Buy & Hold, No-Trade, EMA Crossover)."""
        try:
            res = requests.get(f"{self.base_url}/backtest/benchmarks", params={"symbol": symbol, "timeframe": timeframe}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    # -----------------------------------------------------------------
    # Module 15: Real-Time Alerts & Opportunity Notifications
    # -----------------------------------------------------------------

    def get_alerts_status(self) -> Optional[Dict[str, Any]]:
        """Queries real-time alerting engine status and metrics."""
        try:
            res = requests.get(f"{self.base_url}/alerts/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_alert_rules(self, category: Optional[str] = None, is_enabled: Optional[bool] = None) -> List[Dict[str, Any]]:
        """Queries configurable alert rules."""
        params = {}
        if category:
            params["category"] = category
        if is_enabled is not None:
            params["is_enabled"] = is_enabled
        try:
            res = requests.get(f"{self.base_url}/alerts/rules", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def get_latest_alerts(self, limit: int = 50) -> List[Dict[str, Any]]:
        """Queries latest active and acknowledged alert events."""
        try:
            res = requests.get(f"{self.base_url}/alerts/latest", params={"limit": limit}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def get_alert_history(self, symbol: Optional[str] = None, category: Optional[str] = None, state: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
        """Queries historical alert events."""
        params: Dict[str, Any] = {"limit": limit}
        if symbol:
            params["symbol"] = symbol
        if category:
            params["category"] = category
        if state:
            params["state"] = state
        try:
            res = requests.get(f"{self.base_url}/alerts/history", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def evaluate_alerts(self, symbol: str = "NIFTY 50", timeframe: str = "15m") -> Optional[Dict[str, Any]]:
        """Triggers an on-demand scan of market conditions and dispatches alerts."""
        try:
            res = requests.post(f"{self.base_url}/alerts/evaluate", json={"symbol": symbol, "timeframe": timeframe}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def acknowledge_alert(self, alert_id: str, note: Optional[str] = None, operator: str = "OPERATOR") -> Optional[Dict[str, Any]]:
        """Acknowledges an alert event."""
        try:
            res = requests.post(f"{self.base_url}/alerts/{alert_id}/acknowledge", json={"operator": operator, "note": note}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def snooze_alert(self, alert_id: str, duration_minutes: int = 30, reason: Optional[str] = None, operator: str = "OPERATOR") -> Optional[Dict[str, Any]]:
        """Snoozes an alert event."""
        try:
            res = requests.post(f"{self.base_url}/alerts/{alert_id}/snooze", json={"duration_minutes": duration_minutes, "operator": operator, "reason": reason}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def resolve_alert(self, alert_id: str, target_state: str = "RESOLVED", reason: str = "", operator: str = "OPERATOR") -> Optional[Dict[str, Any]]:
        """Resolves or invalidates an alert event."""
        try:
            res = requests.post(f"{self.base_url}/alerts/{alert_id}/resolve", json={"target_state": target_state, "reason": reason, "operator": operator}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_alert_scheduler_status(self) -> Optional[Dict[str, Any]]:
        """Queries background alert scheduler status and next execution."""
        try:
            res = requests.get(f"{self.base_url}/alerts/scheduler/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def pause_alert_scheduler(self, operator: str = "OPERATOR", reason: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Pauses the background recurring alert scheduler."""
        try:
            res = requests.post(f"{self.base_url}/alerts/scheduler/pause", json={"operator": operator, "reason": reason}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def resume_alert_scheduler(self, operator: str = "OPERATOR", reason: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Resumes the paused background recurring alert scheduler."""
        try:
            res = requests.post(f"{self.base_url}/alerts/scheduler/resume", json={"operator": operator, "reason": reason}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def trigger_alert_scheduler(self, force: bool = True, operator: str = "OPERATOR") -> Optional[Dict[str, Any]]:
        """Triggers an immediate evaluation scan cycle."""
        try:
            res = requests.post(f"{self.base_url}/alerts/scheduler/trigger", json={"force": force, "operator": operator}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    # -----------------------------------------------------------------
    # Module 16: Independent Risk Management & Safety Guardrails
    # -----------------------------------------------------------------

    def get_risk_status(self) -> Optional[Dict[str, Any]]:
        """Queries risk management module health and limits."""
        try:
            res = requests.get(f"{self.base_url}/risk/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_risk_profile(self) -> Optional[Dict[str, Any]]:
        """Queries the active independent risk configuration profile."""
        try:
            res = requests.get(f"{self.base_url}/risk/profile", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def assess_hypothetical_proposal(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Submits a hypothetical trade proposal to the 12-rule independent risk gate."""
        try:
            res = requests.post(f"{self.base_url}/risk/assess", json=payload, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_risk_limit_usage(self) -> Optional[Dict[str, Any]]:
        """Queries daily risk utilization and consecutive loss tracking."""
        try:
            res = requests.get(f"{self.base_url}/risk/limits", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_risk_exposure(self) -> Optional[Dict[str, Any]]:
        """Queries current simulated portfolio exposure."""
        try:
            res = requests.get(f"{self.base_url}/risk/exposure", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_safety_status(self) -> Optional[Dict[str, Any]]:
        """Queries emergency kill switch and safety pause state."""
        try:
            res = requests.get(f"{self.base_url}/safety/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def trip_kill_switch(self, operator: str, reason: str) -> Optional[Dict[str, Any]]:
        """Engages the emergency kill switch."""
        try:
            res = requests.post(f"{self.base_url}/safety/kill-switch", json={"operator": operator, "reason": reason}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def resume_kill_switch(self, operator: str, reason: str, acknowledgement: str) -> Optional[Dict[str, Any]]:
        """Resumes operations from emergency kill switch after manual validation."""
        try:
            res = requests.post(f"{self.base_url}/safety/resume", json={"operator": operator, "reason": reason, "acknowledgement": acknowledgement}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    # --- Phase 10: Daily Intelligence & Operations ---

    def _auth_headers(self, token: Optional[str] = None) -> Dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        return headers

    def get_morning_brief_latest(self) -> Optional[Dict[str, Any]]:
        try:
            res = requests.get(f"{self.base_url}/operations/morning-brief/latest", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def generate_morning_brief(self, symbols: Optional[List[str]] = None, force_refresh: bool = False, token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(
                f"{self.base_url}/operations/morning-brief/generate",
                json={"symbols": symbols or ["NIFTY 50", "BANK NIFTY"], "force_refresh": force_refresh},
                headers=self._auth_headers(token),
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_eod_summary_latest(self) -> Optional[Dict[str, Any]]:
        try:
            res = requests.get(f"{self.base_url}/operations/eod-summary/latest", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def generate_eod_summary(self, symbols: Optional[List[str]] = None, force_refresh: bool = False, token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(
                f"{self.base_url}/operations/eod-summary/generate",
                json={"symbols": symbols or ["NIFTY 50", "BANK NIFTY"], "force_refresh": force_refresh},
                headers=self._auth_headers(token),
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_intraday_monitor_status(self) -> Optional[Dict[str, Any]]:
        try:
            res = requests.get(f"{self.base_url}/operations/intraday-monitor/status", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def run_intraday_monitor_cycle(self, token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(
                f"{self.base_url}/operations/intraday-monitor/cycle",
                headers=self._auth_headers(token),
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_operational_jobs(self) -> List[Dict[str, Any]]:
        try:
            res = requests.get(f"{self.base_url}/operations/jobs", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def get_job_history(self, job_id: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        try:
            params = {"limit": limit}
            if job_id:
                params["job_id"] = job_id
            res = requests.get(f"{self.base_url}/operations/jobs/history", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def trigger_operational_job(self, job_id: str, force: bool = True, token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(
                f"{self.base_url}/operations/jobs/{job_id}/trigger",
                params={"force": force},
                headers=self._auth_headers(token),
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_prediction_eval(self, symbol: str = "NIFTY 50") -> Optional[Dict[str, Any]]:
        try:
            res = requests.get(f"{self.base_url}/operations/prediction-eval/latest", params={"symbol": symbol}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def run_prediction_eval(self, symbols: Optional[List[str]] = None, token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(
                f"{self.base_url}/operations/prediction-eval/run",
                params={"symbols": symbols or ["NIFTY 50", "BANK NIFTY"]},
                headers=self._auth_headers(token),
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_journal_entries(
        self,
        session_date: Optional[str] = None,
        symbol: Optional[str] = None,
        status: Optional[str] = None,
        direction: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        try:
            params: Dict[str, Any] = {"limit": limit}
            if session_date:
                params["session_date"] = session_date
            if symbol:
                params["symbol"] = symbol
            if status:
                params["status"] = status
            if direction:
                params["direction"] = direction
            res = requests.get(f"{self.base_url}/operations/journal", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def get_journal_summary(self, session_date: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            params = {}
            if session_date:
                params["session_date"] = session_date
            res = requests.get(f"{self.base_url}/operations/journal/summary", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def create_journal_entry(self, data: Dict[str, Any], token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(
                f"{self.base_url}/operations/journal",
                json=data,
                headers=self._auth_headers(token),
                timeout=self.timeout,
            )
            if res.status_code == 201:
                return res.json()
        except Exception:
            pass
        return None

    def update_journal_entry(self, entry_id: str, data: Dict[str, Any], token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.put(
                f"{self.base_url}/operations/journal/{entry_id}",
                json=data,
                headers=self._auth_headers(token),
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_operations_health(self) -> Optional[Dict[str, Any]]:
        try:
            res = requests.get(f"{self.base_url}/operations/system-health", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    # --- Phase 11: Paper Trading & Strategy Management ---

    def get_strategies(self, include_archived: bool = False) -> List[Dict[str, Any]]:
        try:
            res = requests.get(f"{self.base_url}/paper-trading/strategies", params={"include_archived": include_archived}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def create_strategy(self, data: Dict[str, Any], token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(f"{self.base_url}/paper-trading/strategies", json=data, headers=self._auth_headers(token), timeout=self.timeout)
            if res.status_code in (200, 201):
                return res.json()
        except Exception:
            pass
        return None

    def update_strategy(self, strategy_id: str, data: Dict[str, Any], token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.put(f"{self.base_url}/paper-trading/strategies/{strategy_id}", json=data, headers=self._auth_headers(token), timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def duplicate_strategy(self, strategy_id: str, data: Dict[str, Any], token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(f"{self.base_url}/paper-trading/strategies/{strategy_id}/duplicate", json=data, headers=self._auth_headers(token), timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def archive_strategy(self, strategy_id: str, token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.delete(f"{self.base_url}/paper-trading/strategies/{strategy_id}", headers=self._auth_headers(token), timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_strategy_versions(self, strategy_id: str) -> List[Dict[str, Any]]:
        try:
            res = requests.get(f"{self.base_url}/paper-trading/strategies/{strategy_id}/versions", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def get_strategy_signals(
        self, symbol: Optional[str] = None, strategy_id: Optional[str] = None, limit: int = 50
    ) -> List[Dict[str, Any]]:
        try:
            params: Dict[str, Any] = {"limit": limit}
            if symbol:
                params["symbol"] = symbol
            if strategy_id:
                params["strategy_id"] = strategy_id
            res = requests.get(f"{self.base_url}/paper-trading/signals", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def evaluate_signals(self, payload: Dict[str, Any], token: Optional[str] = None) -> List[Dict[str, Any]]:
        try:
            res = requests.post(f"{self.base_url}/paper-trading/signals/evaluate", json=payload, headers=self._auth_headers(token), timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def get_simulated_orders(
        self, status: Optional[str] = None, symbol: Optional[str] = None, strategy_id: Optional[str] = None, limit: int = 50
    ) -> List[Dict[str, Any]]:
        try:
            params: Dict[str, Any] = {"limit": limit}
            if status:
                params["status"] = status
            if symbol:
                params["symbol"] = symbol
            if strategy_id:
                params["strategy_id"] = strategy_id
            res = requests.get(f"{self.base_url}/paper-trading/orders", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def submit_simulated_order(self, data: Dict[str, Any], token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(f"{self.base_url}/paper-trading/orders", json=data, headers=self._auth_headers(token), timeout=self.timeout)
            if res.status_code in (200, 201):
                return res.json()
        except Exception:
            pass
        return None

    def cancel_simulated_order(self, order_id: str, reason: str = "Operator cancellation", token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.delete(f"{self.base_url}/paper-trading/orders/{order_id}", params={"reason": reason}, headers=self._auth_headers(token), timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def expire_simulated_orders(self, token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(f"{self.base_url}/paper-trading/orders/expire", headers=self._auth_headers(token), timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_simulated_positions(self, symbol: Optional[str] = None, strategy_id: Optional[str] = None) -> List[Dict[str, Any]]:
        try:
            params: Dict[str, Any] = {}
            if symbol:
                params["symbol"] = symbol
            if strategy_id:
                params["strategy_id"] = strategy_id
            res = requests.get(f"{self.base_url}/paper-trading/positions", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def close_simulated_position(self, position_id: str, data: Dict[str, Any], token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(f"{self.base_url}/paper-trading/positions/{position_id}/close", json=data, headers=self._auth_headers(token), timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def square_off_all_positions(self, token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(f"{self.base_url}/paper-trading/positions/square-off", headers=self._auth_headers(token), timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_simulated_trades(self, strategy_id: Optional[str] = None, symbol: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        try:
            params: Dict[str, Any] = {"limit": limit}
            if strategy_id:
                params["strategy_id"] = strategy_id
            if symbol:
                params["symbol"] = symbol
            res = requests.get(f"{self.base_url}/paper-trading/trades", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def get_paper_portfolio_snapshot(self) -> Optional[Dict[str, Any]]:
        try:
            res = requests.get(f"{self.base_url}/paper-trading/portfolio", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def get_strategy_performance(self, strategy_id: str, as_of_date: Optional[str] = None) -> Optional[Dict[str, Any]]:
        try:
            params: Dict[str, Any] = {}
            if as_of_date:
                params["as_of_date"] = as_of_date
            res = requests.get(f"{self.base_url}/paper-trading/performance/{strategy_id}", params=params, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def compare_strategies(self, strategy_ids: List[str]) -> Optional[Dict[str, Any]]:
        try:
            res = requests.post(f"{self.base_url}/paper-trading/compare", json={"strategy_ids": strategy_ids}, timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    # --- Phase 12A Production Readiness & Observability ---

    def get_monitoring_dashboard(self) -> Optional[Dict[str, Any]]:
        """Queries the 14-dimension operational monitoring and observability dashboard."""
        try:
            res = requests.get(f"{self.base_url}/operations/monitoring-dashboard", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def create_database_backup(self, label: Optional[str] = None, token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Creates an atomic SQLite database backup."""
        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            res = requests.post(
                f"{self.base_url}/operations/backup/create",
                json={"label": label} if label else {},
                headers=headers,
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def list_database_backups(self) -> List[Dict[str, Any]]:
        """Retrieves list of all available database backups."""
        try:
            res = requests.get(f"{self.base_url}/operations/backup/list", timeout=self.timeout)
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return []

    def verify_database_backup(self, backup_filename: str) -> Optional[Dict[str, Any]]:
        """Verifies integrity and SHA-256 hash of a backup file."""
        try:
            res = requests.post(
                f"{self.base_url}/operations/backup/verify",
                json={"backup_filename": backup_filename},
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None

    def restore_database_backup(self, backup_filename: str, token: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Restores database from a verified backup (requires ADMIN role)."""
        headers = {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            res = requests.post(
                f"{self.base_url}/operations/backup/restore",
                json={"backup_filename": backup_filename},
                headers=headers,
                timeout=self.timeout,
            )
            if res.status_code == 200:
                return res.json()
        except Exception:
            pass
        return None


# Singleton client instance
api_client = BackendAPIClient()
