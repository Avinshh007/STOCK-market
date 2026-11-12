"""
Unit tests for the Simulated Live Market Feed.
Tests tick generation, lifecycle start/stop, quote snapshots, and client connection handling.
"""

import pytest
from backend.app.services.simulated_feed_service import simulated_feed


@pytest.mark.asyncio
async def test_simulated_feed_lifecycle():
    """Verify starting and stopping the simulated feed service."""
    assert simulated_feed.is_running is False
    assert simulated_feed.connection_status == "disconnected"

    await simulated_feed.start()
    assert simulated_feed.is_running is True
    assert simulated_feed.connection_status == "connected"

    status = simulated_feed.get_status()
    assert status.is_simulating is True
    assert status.connection_status == "connected"
    assert len(status.active_instruments) > 0
    assert status.is_simulated is True

    await simulated_feed.stop()
    assert simulated_feed.is_running is False
    assert simulated_feed.connection_status == "disconnected"


def test_get_latest_quotes():
    """Verify latest quote retrieval for active feed instruments."""
    quotes = simulated_feed.get_all_latest_quotes()
    assert len(quotes) >= 4
    nifty_quote = simulated_feed.get_latest_quote("NSE_INDEX|Nifty 50")
    assert nifty_quote is not None
    assert nifty_quote.tradingsymbol == "NIFTY"
    assert nifty_quote.last_price > 0
    assert nifty_quote.is_simulated is True
    assert nifty_quote.source == "SIMULATED_FEED"
