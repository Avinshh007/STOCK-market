"""
Unit and integration tests for Phase 6: Global Market Cues, Institutional Flows (FII/DII),
Multi-Asset Risk Engine, and Exchange Licensing Compliance.
"""

import pytest
from datetime import datetime, date, timedelta, timezone
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from backend.app.models.global_market import (
    GlobalMarketInstrument,
    GlobalMarketSnapshot,
    InstitutionalFlow,
    GlobalCueSnapshot,
    GlobalDataSyncLog,
)
from backend.app.models.system import ModuleStatus
from backend.app.services.global_market.simulated_provider import SimulatedGlobalProvider, INSTRUMENT_SPECS
from backend.app.services.global_market.gift_nifty_provider import GiftNiftyProvider
from backend.app.services.global_market.flow_service import FlowService
from backend.app.services.global_market.cue_engine import GlobalCueEngine
from backend.app.services.global_market.global_market_service import GlobalMarketService
from backend.app.services.global_market.provider_base import GlobalQuoteItem


# ==============================================================================
# 1. INSTRUMENT REGISTRY & PROVENANCE TESTS
# ==============================================================================

def test_instrument_registry_specification(db_session: Session):
    """Verify all 9 mandated global benchmarks are seeded with accurate asset categories."""
    instruments = db_session.query(GlobalMarketInstrument).all()
    symbols = {inst.symbol: inst for inst in instruments}

    expected_symbols = [
        "SPX", "IXIC", "DJI", "BRENT", "WTI", "GOLD", "USDINR", "INDIA_VIX", "GIFT_NIFTY"
    ]
    for sym in expected_symbols:
        assert sym in symbols, f"Mandated instrument {sym} missing from registry"

    # Category checks
    assert symbols["SPX"].category == "US_EQUITY"
    assert symbols["IXIC"].category == "US_EQUITY"
    assert symbols["DJI"].category == "US_EQUITY"
    assert symbols["BRENT"].category == "COMMODITY"
    assert symbols["WTI"].category == "COMMODITY"
    assert symbols["GOLD"].category == "COMMODITY"
    assert symbols["USDINR"].category == "CURRENCY"
    assert symbols["INDIA_VIX"].category == "VOLATILITY"
    assert symbols["GIFT_NIFTY"].category == "INDEX_DERIVATIVE"


def test_gift_nifty_license_enforcement(db_session: Session):
    """Verify GIFT Nifty is strictly flagged LICENSE_REQUIRED and distributor compliance is enforced."""
    gift = db_session.query(GlobalMarketInstrument).filter(GlobalMarketInstrument.symbol == "GIFT_NIFTY").first()
    assert gift is not None
    assert gift.license_required is True
    assert "NSE" in gift.license_notes

    # Provider compliance check (without authorized commercial key)
    provider = GiftNiftyProvider()
    assert provider.license_required is True
    quotes, http_code, error_msg, duration_ms = provider.fetch_quotes()
    assert len(quotes) == 0
    assert "LICENSE_REQUIRED" in error_msg
    assert "distributor" in error_msg.lower()


# ==============================================================================
# 2. SNAPSHOT STORAGE & DEDUPLICATION TESTS
# ==============================================================================

def test_snapshot_storage_and_deduplication(db_session: Session):
    """Verify snapshot persistence handles duplicate (symbol, data_source, timestamp) correctly."""
    now = datetime(2026, 11, 12, 10, 0, 0, tzinfo=timezone.utc)
    item = GlobalQuoteItem(
        symbol="SPX",
        display_name="S&P 500 Index",
        category="US_EQUITY",
        price=5900.0,
        previous_close=5850.0,
        change=50.0,
        change_pct=0.85,
        market_timestamp=now,
        data_source="TEST_PROVIDER",
        is_simulated=True,
    )

    # First insert
    GlobalMarketService._upsert_snapshot(db_session, item)
    db_session.commit()

    count_1 = db_session.query(GlobalMarketSnapshot).filter(
        GlobalMarketSnapshot.symbol == "SPX",
        GlobalMarketSnapshot.market_timestamp == now,
    ).count()
    assert count_1 == 1

    # Update with new price at exact same timestamp
    item_updated = GlobalQuoteItem(
        symbol="SPX",
        display_name="S&P 500 Index",
        category="US_EQUITY",
        price=5920.0,
        previous_close=5850.0,
        change=70.0,
        change_pct=1.20,
        market_timestamp=now,
        data_source="TEST_PROVIDER",
        is_simulated=True,
    )
    GlobalMarketService._upsert_snapshot(db_session, item_updated)
    db_session.commit()

    count_2 = db_session.query(GlobalMarketSnapshot).filter(
        GlobalMarketSnapshot.symbol == "SPX",
        GlobalMarketSnapshot.market_timestamp == now,
    ).count()
    assert count_2 == 1  # Deduplication enforced

    snap = db_session.query(GlobalMarketSnapshot).filter(
        GlobalMarketSnapshot.symbol == "SPX",
        GlobalMarketSnapshot.market_timestamp == now,
    ).first()
    assert snap.price == 5920.0
    assert snap.change == 70.0


# ==============================================================================
# 3. INSTITUTIONAL CASH FLOW (FII/DII) ENGINE TESTS
# ==============================================================================

def test_fii_dii_net_calculation(db_session: Session):
    """Verify that net values strictly equal buy minus sell and combined equals FII + DII net."""
    today = date(2026, 11, 12)
    existing = db_session.query(InstitutionalFlow).filter(InstitutionalFlow.trading_date == today).first()
    if existing:
        existing.fii_buy_value = 12450.50
        existing.fii_sell_value = 14200.75
        existing.fii_net_value = round(12450.50 - 14200.75, 2)
        existing.dii_buy_value = 13800.00
        existing.dii_sell_value = 11100.25
        existing.dii_net_value = round(13800.00 - 11100.25, 2)
        existing.combined_net_value = round(-1750.25 + 2699.75, 2)
        existing.market_segment = "CASH"
        existing.source_name = "TEST_DISCLOSURE"
        existing.is_simulated = True
    else:
        flow = InstitutionalFlow(
            trading_date=today,
            fii_buy_value=12450.50,
            fii_sell_value=14200.75,
            fii_net_value=round(12450.50 - 14200.75, 2),  # -1750.25
            dii_buy_value=13800.00,
            dii_sell_value=11100.25,
            dii_net_value=round(13800.00 - 11100.25, 2),  # +2699.75
            combined_net_value=round(-1750.25 + 2699.75, 2),  # +949.50
            market_segment="CASH",
            publication_timestamp=datetime.now(timezone.utc),
            source_name="TEST_DISCLOSURE",
            is_simulated=True,
        )
        db_session.add(flow)
    db_session.commit()

    retrieved = db_session.query(InstitutionalFlow).filter(InstitutionalFlow.trading_date == today).first()
    assert retrieved.fii_net_value == -1750.25
    assert retrieved.dii_net_value == 2699.75
    assert retrieved.combined_net_value == 949.50
    assert retrieved.fii_net_value == round(retrieved.fii_buy_value - retrieved.fii_sell_value, 2)
    assert retrieved.dii_net_value == round(retrieved.dii_buy_value - retrieved.dii_sell_value, 2)
    assert retrieved.combined_net_value == round(retrieved.fii_net_value + retrieved.dii_net_value, 2)


def test_cumulative_flow_sums_and_trend(db_session: Session):
    """Verify 5-day, 10-day, and 20-day cumulative sums and trend categorization."""
    summary = FlowService.get_flow_summary(db_session)
    assert summary.latest_trading_date is not None
    assert summary.market_segment == "CASH"

    # Query last 5 days directly to verify cumulative sum math
    flows_5d = (
        db_session.query(InstitutionalFlow)
        .order_by(InstitutionalFlow.trading_date.desc())
        .limit(5)
        .all()
    )
    expected_fii_5d = round(sum(f.fii_net_value for f in flows_5d), 2)
    expected_dii_5d = round(sum(f.dii_net_value for f in flows_5d), 2)
    expected_comb_5d = round(expected_fii_5d + expected_dii_5d, 2)

    assert abs(summary.cum_5d_fii_net - expected_fii_5d) < 0.05
    assert abs(summary.cum_5d_dii_net - expected_dii_5d) < 0.05
    assert abs(summary.cum_5d_combined_net - expected_comb_5d) < 0.05


def test_flow_divergence_classification(db_session: Session):
    """Verify institutional divergence logic identifies domestic absorption when FII sells."""
    # When FII 5d net is negative and DII 5d net is positive
    div_text = FlowService._classify_divergence(fii_5d=-3500.0, dii_5d=4200.0)
    assert "DIVERGENT" in div_text
    assert "absorbed" in div_text.lower() or "buying" in div_text.lower()

    # When both are buying
    div_both_buy = FlowService._classify_divergence(fii_5d=1500.0, dii_5d=2000.0)
    assert "CONCURRENT_INFLOW" in div_both_buy


# ==============================================================================
# 4. GLOBAL CUE RISK ENGINE SYNTHESIS TESTS
# ==============================================================================

def test_cue_engine_risk_on_synthesis(db_session: Session):
    """Verify that bullish US equities, lower crude oil, and subdued VIX synthesize into RISK_ON."""
    now = datetime.now(timezone.utc)

    # Insert strongly supportive snapshots
    test_quotes = [
        ("SPX", 5900.0, 5800.0, 100.0, 1.72),
        ("IXIC", 18500.0, 18200.0, 300.0, 1.65),
        ("DJI", 43200.0, 42800.0, 400.0, 0.93),
        ("BRENT", 72.00, 74.00, -2.00, -2.70),  # Crude drop is positive for India
        ("USDINR", 84.10, 84.30, -0.20, -0.24),  # Rupee strengthening is positive
        ("INDIA_VIX", 13.00, 14.50, -1.50, -10.34),  # VIX drop is positive
    ]
    for sym, price, prev, chg, pct in test_quotes:
        snap = GlobalMarketSnapshot(
            symbol=sym,
            price=price,
            previous_close=prev,
            change=chg,
            change_pct=pct,
            market_timestamp=now + timedelta(minutes=1),
            retrieval_timestamp=now,
            freshness="FRESH",
            data_source="TEST_SCENARIO",
            is_simulated=True,
        )
        db_session.add(snap)
    db_session.commit()

    cues = GlobalCueEngine.evaluate_cues(db_session)
    assert cues.risk_environment == "RISK_ON"
    assert cues.external_bias == "POSITIVE"
    assert cues.confidence_score >= 0.60
    assert len(cues.supporting_observations) >= 3


def test_cue_engine_risk_off_synthesis(db_session: Session):
    """Verify that falling US equities, surging crude oil, and rising VIX synthesize into RISK_OFF."""
    now = datetime.now(timezone.utc)

    test_quotes = [
        ("SPX", 5700.0, 5850.0, -150.0, -2.56),
        ("IXIC", 17800.0, 18300.0, -500.0, -2.73),
        ("DJI", 41800.0, 42500.0, -700.0, -1.65),
        ("BRENT", 78.50, 75.00, 3.50, 4.67),  # Crude surge is negative for India
        ("USDINR", 84.75, 84.30, 0.45, 0.53),  # Rupee depreciation is negative
        ("INDIA_VIX", 18.50, 15.00, 3.50, 23.33),  # VIX spike is negative
    ]
    for sym, price, prev, chg, pct in test_quotes:
        snap = GlobalMarketSnapshot(
            symbol=sym,
            price=price,
            previous_close=prev,
            change=chg,
            change_pct=pct,
            market_timestamp=now + timedelta(minutes=2),
            retrieval_timestamp=now,
            freshness="FRESH",
            data_source="TEST_SCENARIO_OFF",
            is_simulated=True,
        )
        db_session.add(snap)
    db_session.commit()

    cues = GlobalCueEngine.evaluate_cues(db_session)
    assert cues.risk_environment == "RISK_OFF"
    assert cues.external_bias == "NEGATIVE"
    assert cues.confidence_score >= 0.60
    assert len(cues.conflicting_observations) >= 3


# ==============================================================================
# 5. REST API ENDPOINTS INTEGRATION TESTS
# ==============================================================================

def test_api_global_status_endpoint(client: TestClient):
    """Verify GET /api/v1/global/status returns operational state for modules 10 & 11."""
    res = client.get("/api/v1/global/status")
    assert res.status_code == 200
    data = res.json()
    assert data["module_10_status"] == "operational"
    assert data["module_11_status"] == "operational"
    assert data["total_instruments"] >= 9
    assert data["gift_nifty_status"] == "LICENSE_REQUIRED"


def test_api_global_instruments_endpoint(client: TestClient):
    """Verify GET /api/v1/global/instruments lists all assets and filters by category."""
    res = client.get("/api/v1/global/instruments")
    assert res.status_code == 200
    data = res.json()
    assert data["total_instruments"] == 9
    assert len(data["instruments"]) == 9

    # Category filter
    res_eq = client.get("/api/v1/global/instruments?category=US_EQUITY")
    assert res_eq.status_code == 200
    eq_data = res_eq.json()
    assert eq_data["total_instruments"] == 3
    for inst in eq_data["instruments"]:
        assert inst["category"] == "US_EQUITY"


def test_api_global_summary_endpoint(client: TestClient):
    """Verify GET /api/v1/global/summary groups assets into correct card categories."""
    res = client.get("/api/v1/global/summary")
    assert res.status_code == 200
    data = res.json()
    assert "us_indices" in data
    assert "commodities" in data
    assert "currencies" in data
    assert "volatility" in data
    assert "gift_nifty" in data

    assert len(data["us_indices"]) == 3
    assert len(data["commodities"]) == 3
    assert len(data["currencies"]) == 1
    assert len(data["volatility"]) == 1
    assert data["gift_nifty"]["status_label"] == "LICENSE_REQUIRED"


def test_api_global_cues_endpoint(client: TestClient):
    """Verify GET /api/v1/global/cues returns explainable risk assessment."""
    res = client.get("/api/v1/global/cues")
    assert res.status_code == 200
    data = res.json()
    assert data["risk_environment"] in ["RISK_ON", "RISK_OFF", "MIXED"]
    assert data["external_bias"] in ["POSITIVE", "NEGATIVE", "MIXED", "INSUFFICIENT_DATA"]
    assert 0.0 <= data["confidence_score"] <= 1.0
    assert "disclaimer" in data
    assert isinstance(data["supporting_observations"], list)
    assert isinstance(data["conflicting_observations"], list)


def test_api_global_snapshots_endpoint(client: TestClient):
    """Verify GET /api/v1/global/snapshots with pagination and symbol filtering."""
    res = client.get("/api/v1/global/snapshots?page=1&page_size=5")
    assert res.status_code == 200
    data = res.json()
    assert data["total_snapshots"] > 0
    assert len(data["snapshots"]) <= 5

    res_brent = client.get("/api/v1/global/snapshots?symbol=BRENT")
    assert res_brent.status_code == 200
    b_data = res_brent.json()
    for s in b_data["snapshots"]:
        assert s["symbol"] == "BRENT"


def test_api_flows_status_and_summary_endpoints(client: TestClient):
    """Verify GET /api/v1/flows/status and GET /api/v1/flows/summary."""
    res = client.get("/api/v1/flows/status")
    assert res.status_code == 200
    data = res.json()
    assert data["market_segment"] == "CASH"
    assert "cum_5d_fii_net" in data
    assert "cum_10d_fii_net" in data
    assert "cum_20d_fii_net" in data
    assert "flow_divergence" in data

    res_sum = client.get("/api/v1/flows/summary?market_segment=CASH")
    assert res_sum.status_code == 200
    assert res_sum.json()["market_segment"] == "CASH"


def test_api_flows_history_and_latest_endpoints(client: TestClient):
    """Verify GET /api/v1/flows/history and GET /api/v1/flows/latest."""
    res_lat = client.get("/api/v1/flows/latest")
    assert res_lat.status_code == 200
    lat_data = res_lat.json()
    assert lat_data is not None
    assert "fii_net_value" in lat_data
    assert "dii_net_value" in lat_data
    assert "trading_date" in lat_data

    res_hist = client.get("/api/v1/flows/history?page=1&page_size=10")
    assert res_hist.status_code == 200
    hist_data = res_hist.json()
    assert hist_data["total_records"] >= 25
    assert len(hist_data["flows"]) == 10


def test_api_global_sync_endpoint(client: TestClient):
    """Verify POST /api/v1/global/sync runs multi-provider sync and returns telemetry."""
    res = client.post("/api/v1/global/sync")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] in ["SUCCESS", "PARTIAL"]
    assert data["providers_synced"] >= 2
    assert data["instruments_updated"] >= 7


def test_api_global_sync_logs_endpoint(client: TestClient):
    """Verify GET /api/v1/global/sync-logs returns recorded provider sync logs."""
    # Ensure at least one sync was executed
    client.post("/api/v1/global/sync")

    res = client.get("/api/v1/global/sync-logs?page=1&page_size=10")
    assert res.status_code == 200
    data = res.json()
    assert data["total_logs"] > 0
    assert len(data["logs"]) > 0

    first_log = data["logs"][0]
    assert "provider_name" in first_log
    assert "status" in first_log
    assert "sync_timestamp" in first_log
