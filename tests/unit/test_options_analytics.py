"""
Unit tests for OptionsAnalyticsService.
Validates ATM strike detection, buildup classification, Max Pain arithmetic,
synthetic chain consistency, and database snapshot persistence.
"""

import pytest
from datetime import datetime, timezone
from sqlalchemy.orm import Session

from backend.app.services.options_service import OptionsAnalyticsService
from backend.app.models.options import OptionChainSnapshot, OptionOIHistory, OptionGreek


def test_atm_strike_calculation():
    """Verify ATM strike closest rounding for 50-step and 100-step underlyings."""
    # NIFTY 50 step
    assert OptionsAnalyticsService.calculate_atm_strike(24523.0, 50.0) == 24500.0
    assert OptionsAnalyticsService.calculate_atm_strike(24535.0, 50.0) == 24550.0

    # BANK NIFTY 100 step
    assert OptionsAnalyticsService.calculate_atm_strike(52040.0, 100.0) == 52000.0
    assert OptionsAnalyticsService.calculate_atm_strike(52060.0, 100.0) == 52100.0


def test_buildup_classification_rules():
    """Verify transparent derivative buildup classification matrix."""
    # 1. Long Buildup: Price Up, OI Up
    assert OptionsAnalyticsService._classify_buildup(price_change=+10.0, oi_change=+500) == "LONG_BUILDUP"
    # 2. Short Buildup: Price Down, OI Up
    assert OptionsAnalyticsService._classify_buildup(price_change=-10.0, oi_change=+500) == "SHORT_BUILDUP"
    # 3. Short Covering: Price Up, OI Down
    assert OptionsAnalyticsService._classify_buildup(price_change=+10.0, oi_change=-500) == "SHORT_COVERING"
    # 4. Long Unwinding: Price Down, OI Down
    assert OptionsAnalyticsService._classify_buildup(price_change=-10.0, oi_change=-500) == "LONG_UNWINDING"
    # 5. Neutral
    assert OptionsAnalyticsService._classify_buildup(price_change=0.0, oi_change=0) == "NEUTRAL"


def test_max_pain_known_distribution():
    """
    Validates Max Pain arithmetic on a simplified 3-strike distribution:
    Strikes: 100, 105, 110. Lot size: 1.
    Calls:
      100 CE: 1000 OI
      105 CE: 500 OI
      110 CE: 100 OI
    Puts:
      100 PE: 100 OI
      105 PE: 500 OI
      110 PE: 1000 OI

    Payouts:
    At 100:
      Call Loss: 0
      Put Loss: (105-100)*500 + (110-100)*1000 = 2500 + 10000 = 12500
      Total: 12500
    At 105:
      Call Loss: (105-100)*1000 = 5000
      Put Loss: (110-105)*1000 = 5000
      Total: 10000  <-- MINIMUM PAYOUT (MAX PAIN!)
    At 110:
      Call Loss: (110-100)*1000 + (110-105)*500 = 10000 + 2500 = 12500
      Put Loss: 0
      Total: 12500
    """
    strikes = [100.0, 105.0, 110.0]
    calls = [
        {"strike": 100.0, "open_interest": 1000},
        {"strike": 105.0, "open_interest": 500},
        {"strike": 110.0, "open_interest": 100},
    ]
    puts = [
        {"strike": 100.0, "open_interest": 100},
        {"strike": 105.0, "open_interest": 500},
        {"strike": 110.0, "open_interest": 1000},
    ]

    max_pain, min_payout, payout_table = OptionsAnalyticsService.calculate_max_pain(
        strikes=strikes, calls=calls, puts=puts, lot_size=1
    )

    assert max_pain == 105.0
    assert min_payout == 10000.0
    assert len(payout_table) == 3


def test_synthetic_chain_generation_consistency():
    """Verify generated synthetic chain fields, moneyness, and Greek consistency."""
    chain = OptionsAnalyticsService.generate_synthetic_chain(
        underlying_key="NSE_INDEX|Nifty 50",
        spot_price=24500.0,
        num_strikes=10,
    )

    assert chain["underlying_symbol"] == "NIFTY"
    assert chain["underlying_price"] == 24500.0
    assert chain["atm_strike"] == 24500.0
    assert chain["is_simulated"] is True
    assert "SIMULATED" in chain["label"]
    assert len(chain["chain"]) == 21  # -10 to +10 strikes = 21

    # Check Call Wall and Put Wall
    assert chain["call_wall_strike"] >= 24500.0
    assert chain["put_wall_strike"] <= 24500.0

    # PCR is valid positive float
    assert chain["pcr_oi"] > 0
    assert chain["pcr_volume"] > 0

    # Moneyness validation
    atm_row = next(r for r in chain["chain"] if r["is_atm"])
    assert atm_row["call"]["moneyness"] == "ATM"
    assert atm_row["put"]["moneyness"] == "ATM"

    otm_call_row = chain["chain"][-1]
    assert otm_call_row["call"]["moneyness"] == "OTM"
    assert otm_call_row["put"]["moneyness"] == "ITM"


def test_snapshot_persistence_in_db(db_session: Session):
    """Verify that option chain snapshots, strike history, and Greeks persist to SQLite."""
    chain_data = OptionsAnalyticsService.generate_synthetic_chain(
        underlying_key="NSE_INDEX|Nifty 50",
        spot_price=24500.0,
        num_strikes=5,
    )

    snapshot_id = OptionsAnalyticsService.persist_snapshot(db_session, chain_data)
    assert snapshot_id.startswith("NIFTY_")

    # Verify header record
    header = db_session.query(OptionChainSnapshot).filter(OptionChainSnapshot.snapshot_id == snapshot_id).first()
    assert header is not None
    assert header.underlying_symbol == "NIFTY"
    assert header.total_call_oi > 0
    assert header.is_simulated is True

    # Verify strike OI records
    oi_count = db_session.query(OptionOIHistory).filter(OptionOIHistory.snapshot_id == snapshot_id).count()
    assert oi_count == 11 * 2  # 11 strikes * 2 (call + put) = 22

    # Verify Greeks records
    greeks_count = db_session.query(OptionGreek).filter(OptionGreek.snapshot_id == snapshot_id).count()
    assert greeks_count == 11 * 2

    # Verify duplicate insertion idempotency
    snapshot_id_dup = OptionsAnalyticsService.persist_snapshot(db_session, chain_data)
    assert snapshot_id_dup == snapshot_id
