"""
Simulated Live Market Feed Provider.
Generates realistic streaming price ticks, forms live multi-timeframe candles,
manages WebSocket broadcast connections, tracks connection states, and detects stale data.
Modular architecture allowing seamless swap to official Upstox WebSocket later.
"""

import asyncio
import json
import random
from abc import ABC, abstractmethod
from typing import Dict, List, Set, Optional, Any
from datetime import datetime, timezone, timedelta
from fastapi import WebSocket
from sqlalchemy.orm import Session

from backend.app.core.database import SessionLocal
from backend.app.core.logging import app_logger
from backend.app.models.system import ModuleStatus
from backend.app.models.market_data import MarketFeedState
from backend.app.services.data_quality_service import DataQualityService
from backend.app.services.historical_data_service import BASE_PRICES, HistoricalDataService
from backend.app.schemas.market_data import (
    LatestQuoteSchema,
    MarketFeedStatusResponse,
)

DEFAULT_FEED_INSTRUMENTS = [
    ("NSE_INDEX|Nifty 50", "NIFTY", 24500.0, 0.05),
    ("NSE_INDEX|Nifty Bank", "BANKNIFTY", 52200.0, 0.05),
    ("NSE_EQ|INE002A01018", "RELIANCE", 2980.0, 0.05),
    ("NSE_EQ|INE467B01029", "TCS", 4120.0, 0.05),
    ("NSE_EQ|INE040A01034", "HDFCBANK", 1690.0, 0.05),
    ("NSE_EQ|INE009A01021", "INFY", 1840.0, 0.05),
]


class BaseMarketFeedProvider(ABC):
    """Abstract interface for market feed providers (Simulated or Upstox WebSocket)."""

    @abstractmethod
    async def start(self) -> None:
        pass

    @abstractmethod
    async def stop(self) -> None:
        pass

    @abstractmethod
    def get_status(self) -> MarketFeedStatusResponse:
        pass


class SimulatedWebSocketFeed(BaseMarketFeedProvider):
    """Simulated WebSocket Market Data Provider."""

    def __init__(self):
        self.is_running: bool = False
        self.is_interrupted: bool = False
        self.connection_status: str = "disconnected"
        self._task: Optional[asyncio.Task] = None
        self._clients: Set[WebSocket] = set()
        self.last_tick_at: Optional[datetime] = None
        self.error_count: int = 0
        self.last_error: Optional[str] = None
        self.stale_threshold_seconds: int = 10

        # Live State: instrument_key -> Quote dict
        self._quotes: Dict[str, Dict[str, Any]] = {}
        # In-progress 1m candle formation: instrument_key -> Candle dict
        self._in_progress_candles: Dict[str, Dict[str, Any]] = {}

        self._initialize_instruments()

    def _initialize_instruments(self):
        """Initializes baseline quotes and candle state for supported instruments."""
        now = datetime.now(timezone.utc)
        for key, sym, base_px, tick_sz in DEFAULT_FEED_INSTRUMENTS:
            self._quotes[key] = {
                "instrument_key": key,
                "tradingsymbol": sym,
                "last_price": base_px,
                "change": 0.0,
                "change_percent": 0.0,
                "open": base_px,
                "high": base_px,
                "low": base_px,
                "close": base_px,
                "volume": 0.0,
                "tick_size": tick_sz,
                "timestamp": now,
                "is_simulated": True,
                "source": "SIMULATED_FEED",
            }
            # Start current 1m bar
            self._in_progress_candles[key] = {
                "instrument_key": key,
                "timeframe": "1m",
                "timestamp": now.replace(second=0, microsecond=0),
                "open": base_px,
                "high": base_px,
                "low": base_px,
                "close": base_px,
                "volume": 0.0,
                "is_simulated": True,
                "source": "SIMULATED_FEED",
            }

    async def connect_client(self, websocket: WebSocket) -> None:
        """Registers a new active WebSocket subscriber."""
        await websocket.accept()
        self._clients.add(websocket)
        app_logger.info("New WebSocket client connected. Active clients: {}", len(self._clients))
        # Send initial snapshot of all quotes
        try:
            snapshot = {
                "type": "SNAPSHOT",
                "is_simulated": True,
                "label": "SIMULATED TEST DATA - NOT REAL MARKET PRICES",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "quotes": list(self._quotes.values()),
            }
            await websocket.send_text(json.dumps(snapshot, default=str))
        except Exception as exc:
            app_logger.warning("Error sending initial snapshot to client: {}", exc)

    def disconnect_client(self, websocket: WebSocket) -> None:
        """Removes a WebSocket client upon disconnect."""
        self._clients.discard(websocket)
        app_logger.info("WebSocket client disconnected. Remaining clients: {}", len(self._clients))

    async def _broadcast(self, message: Dict[str, Any]) -> None:
        """Broadcasts a JSON payload to all connected clients."""
        if not self._clients:
            return

        msg_text = json.dumps(message, default=str)
        dead_clients = set()

        for client in self._clients:
            try:
                await client.send_text(msg_text)
            except Exception:
                dead_clients.add(client)

        for dead in dead_clients:
            self._clients.discard(dead)

    async def _simulation_loop(self) -> None:
        """Async loop generating continuous realistic price updates every 1.0 second."""
        app_logger.info("Simulated WebSocket Feed generator loop started.")
        self.connection_status = "connected"

        while self.is_running:
            try:
                now = datetime.now(timezone.utc)
                self.last_tick_at = now
                ticks_payload = []

                for key, quote in self._quotes.items():
                    tick_sz = quote["tick_size"]
                    # Small random walk with drift
                    delta_ticks = random.choice([-2, -1, 0, 1, 2])
                    price_delta = delta_ticks * tick_sz
                    new_price = round(max(1.0, quote["last_price"] + price_delta), 2)

                    quote["last_price"] = new_price
                    quote["change"] = round(new_price - quote["open"], 2)
                    quote["change_percent"] = round((quote["change"] / quote["open"]) * 100, 2)
                    quote["high"] = max(quote["high"], new_price)
                    quote["low"] = min(quote["low"], new_price)
                    quote["volume"] += random.randint(10, 250)
                    quote["timestamp"] = now

                    # Form current 1-minute candle
                    bar = self._in_progress_candles[key]
                    bar_start = bar["timestamp"]
                    # If 60 seconds have elapsed, finalize candle and roll over
                    if (now - bar_start).total_seconds() >= 60.0:
                        # Finalize candle
                        finalized_bar = dict(bar)
                        # Save in database in background thread
                        try:
                            db: Session = SessionLocal()
                            HistoricalDataService.store_candles(db, [finalized_bar])
                            db.close()
                        except Exception as e:
                            app_logger.warning("Error saving finalized live candle: {}", e)

                        # Broadcast finalized bar event
                        await self._broadcast({
                            "type": "CANDLE_CLOSED",
                            "candle": finalized_bar,
                        })

                        # Begin new candle bar
                        self._in_progress_candles[key] = {
                            "instrument_key": key,
                            "timeframe": "1m",
                            "timestamp": now.replace(second=0, microsecond=0),
                            "open": new_price,
                            "high": new_price,
                            "low": new_price,
                            "close": new_price,
                            "volume": 0.0,
                            "is_simulated": True,
                            "source": "SIMULATED_FEED",
                        }
                    else:
                        # Update current candle
                        bar["high"] = max(bar["high"], new_price)
                        bar["low"] = min(bar["low"], new_price)
                        bar["close"] = new_price
                        bar["volume"] += random.randint(10, 250)

                    ticks_payload.append(quote)

                # Broadcast live tick batch
                await self._broadcast({
                    "type": "TICK",
                    "is_simulated": True,
                    "label": "SIMULATED TEST DATA - NOT REAL MARKET PRICES",
                    "timestamp": now.isoformat(),
                    "ticks": ticks_payload,
                })

                await asyncio.sleep(1.0)

            except asyncio.CancelledError:
                break
            except Exception as exc:
                self.error_count += 1
                self.last_error = str(exc)
                app_logger.error("Error in simulated market feed loop: {}", exc)
                await asyncio.sleep(1.0)

        self.connection_status = "disconnected"
        app_logger.info("Simulated WebSocket Feed generator loop stopped.")

    async def start(self) -> None:
        """Starts the background simulated feed loop."""
        if self.is_running:
            return

        self.is_running = True
        self.connection_status = "connected"
        self._task = asyncio.create_task(self._simulation_loop())

        # Update Module 4 status in database
        try:
            db: Session = SessionLocal()
            mod4 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 4).first()
            if mod4:
                mod4.status = "operational"
                mod4.last_heartbeat = datetime.now(timezone.utc)
                mod4.details = "Simulated WebSocket feed active"
                db.commit()
            db.close()
        except Exception:
            pass

        app_logger.info("Simulated Live Market Feed service started.")

    async def stop(self) -> None:
        """Stops the simulated feed loop."""
        if not self.is_running:
            return

        self.is_running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None

        self.connection_status = "disconnected"

        # Update Module 4 status in database
        try:
            db: Session = SessionLocal()
            mod4 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 4).first()
            if mod4:
                mod4.status = "ready"
                mod4.last_heartbeat = datetime.now(timezone.utc)
                mod4.details = "Simulated WebSocket feed stopped"
                db.commit()
            db.close()
        except Exception:
            pass

        app_logger.info("Simulated Live Market Feed service stopped.")

    def get_latest_quote(self, instrument_key: str) -> Optional[LatestQuoteSchema]:
        """Returns the latest quote for a specific instrument."""
        quote = self._quotes.get(instrument_key)
        if not quote:
            return None
        return LatestQuoteSchema.model_validate(quote)

    def get_all_latest_quotes(self) -> List[LatestQuoteSchema]:
        """Returns latest quotes for all active instruments."""
        return [LatestQuoteSchema.model_validate(q) for q in self._quotes.values()]

    def get_status(self) -> MarketFeedStatusResponse:
        """Returns feed telemetry, stale indicator, and connection state."""
        is_stale, stale_secs = DataQualityService.check_stale(
            self.last_tick_at, self.stale_threshold_seconds
        )

        return MarketFeedStatusResponse(
            is_simulating=self.is_running,
            connection_status=self.connection_status,
            active_instruments=list(self._quotes.keys()),
            last_tick_at=self.last_tick_at,
            error_count=self.error_count,
            last_error=self.last_error,
            is_stale=is_stale if self.is_running else False,
            stale_seconds=stale_secs,
            feed_provider="SimulatedWebSocketFeedProvider",
            is_simulated=True,
        )


# Singleton feed instance
simulated_feed = SimulatedWebSocketFeed()
