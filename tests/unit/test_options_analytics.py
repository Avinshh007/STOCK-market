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
    code, desc = OptionsAnalyticsService._classify_buildup(price_change=+10.0, oi_change=+500)
    assert code == "LONG_BUILDUP"
    assert "Price Up & OI Up" in desc

    # 2. Short Buildup: Price Down, OI Up
    code, desc = OptionsAnalyticsService._classify_buildup(price_change=-10.0, oi_change=+500)
    assert code == "SHORT_BUILDUP"
    assert "Price Down & OI Up" in desc

    # 3. Short Covering: Price Up, OI Down
    code, desc = OptionsAnalyticsService._classify_buildup(price_change=+10.0, oi_change=-500)
    assert code == "SHORT_COVERING"
    assert "Price Up & OI Down" in desc

    # 4. Long Unwinding: Price Down, OI Down
    code, desc = OptionsAnalyticsService._classify_buildup(price_change=-10.0, oi_change=-500)
    assert code == "LONG_UNWINDING"
    assert "Price Down & OI Down" in desc

    # 5. Neutral
    code, desc = OptionsAnalyticsService._classify_buildup(price_change=0.0, oi_change=0)
    assert code == "NEUTRAL"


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


def test_max_pain_multiple_lot_sizes_and_quantities():
    """Validates that Max Pain payout scales linearly with lot size and computes contract vs quantity."""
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

    # Lot size 1
    pain_1, min_loss_1, table_1 = OptionsAnalyticsService.calculate_max_pain(
        strikes=strikes, calls=calls, puts=puts, lot_size=1
    )
    # Lot size 25
    pain_25, min_loss_25, table_25 = OptionsAnalyticsService.calculate_max_pain(
        strikes=strikes, calls=calls, puts=puts, lot_size=25
    )
    # Lot size 250
    pain_250, min_loss_250, table_250 = OptionsAnalyticsService.calculate_max_pain(
        strikes=strikes, calls=calls, puts=puts, lot_size=250
    )

    assert pain_1 == pain_25 == pain_250 == 105.0
    assert min_loss_25 == min_loss_1 * 25
    assert min_loss_250 == min_loss_1 * 250

    # Verify contracts vs underlying quantity fields in payout table
    item_at_105 = next(item for item in table_25 if item["strike"] == 105.0)
    assert item_at_105["call_contracts_itm"] == 1000  # Strike 100 CE is ITM
    assert item_at_105["call_quantity_itm"] == 1000 * 25
    assert item_at_105["put_contracts_itm"] == 1000   # Strike 110 PE is ITM
    assert item_at_105["put_quantity_itm"] == 1000 * 25


def test_max_pain_tie_breaking_closest_to_spot():
    """
    When two candidate strikes result in identical aggregate loss,
    the engine selects the strike closest to the current spot price.
    """
    # Symmetric setup: strikes 100 and 110 will have equal total loss
    strikes = [90.0, 100.0, 110.0, 120.0]
    calls = [
        {"strike": 90.0, "open_interest": 100},
        {"strike": 100.0, "open_interest": 0},
        {"strike": 110.0, "open_interest": 0},
        {"strike": 120.0, "open_interest": 0},
    ]
    puts = [
        {"strike": 90.0, "open_interest": 0},
        {"strike": 100.0, "open_interest": 0},
        {"strike": 110.0, "open_interest": 0},
        {"strike": 120.0, "open_interest": 100},
    ]

    # If spot is 108.0 (closer to 110 than to 100), tie-breaking must choose 110.0
    pain_strike_110, _, _ = OptionsAnalyticsService.calculate_max_pain(
        strikes=strikes, calls=calls, puts=puts, spot_price=108.0, lot_size=1
    )
    assert pain_strike_110 == 110.0

    # If spot is 102.0 (closer to 100 than to 110), tie-breaking must choose 100.0
    pain_strike_100, _, _ = OptionsAnalyticsService.calculate_max_pain(
        strikes=strikes, calls=calls, puts=puts, spot_price=102.0, lot_size=1
    )
    assert pain_strike_100 == 100.0


def test_max_pain_with_missing_strikes():
    """Validates Max Pain computation handles non-contiguous/missing strikes cleanly."""
    strikes = [100.0, 120.0, 150.0]  # Missing 110, 130, 140
    calls = [
        {"strike": 100.0, "open_interest": 500},
        {"strike": 120.0, "open_interest": 200},
        {"strike": 150.0, "open_interest": 50},
    ]
    puts = [
        {"strike": 100.0, "open_interest": 50},
        {"strike": 120.0, "open_interest": 300},
        {"strike": 150.0, "open_interest": 800},
    ]

    pain_strike, min_loss, table = OptionsAnalyticsService.calculate_max_pain(
        strikes=strikes, calls=calls, puts=puts, lot_size=50
    )
    assert pain_strike in strikes
    assert min_loss > 0
    assert len(table) == 3


def test_neutral_buildup_descriptions():
    """Validates neutral, objective buildup description strings."""
    assert "Price Up & OI Up" in OptionsAnalyticsService.get_buildup_description("LONG_BUILDUP")
    assert "Price Down & OI Up" in OptionsAnalyticsService.get_buildup_description("SHORT_BUILDUP")
    assert "Price Up & OI Down" in OptionsAnalyticsService.get_buildup_description("SHORT_COVERING")
    assert "Price Down & OI Down" in OptionsAnalyticsService.get_buildup_description("LONG_UNWINDING")
    assert "Negligible" in OptionsAnalyticsService.get_buildup_description("NEUTRAL")


def test_safe_pcr_zero_division():
    """
    Confirms safe handling of zero Call OI or zero Call Volume without ZeroDivisionError.
    """
    # 0 Call OI -> None
    pcr_oi_none = OptionsAnalyticsService.calculate_pcr(call_metric=0, put_metric=1000)
    assert pcr_oi_none is None

    # Normal PCR
    pcr_valid = OptionsAnalyticsService.calculate_pcr(call_metric=1000, put_metric=1200)
    assert pcr_valid == 1.20


def test_configurable_pcr_interpretation():
    """Validates configurable thresholds and heuristic labeling for PCR."""
    # Default thresholds (oversold=1.30, overbought=0.70)
    assert "Oversold" in OptionsAnalyticsService.interpret_pcr(1.45)
    assert "Overbought" in OptionsAnalyticsService.interpret_pcr(0.55)
    assert "Neutral" in OptionsAnalyticsService.interpret_pcr(1.00)
    assert "Insufficient" in OptionsAnalyticsService.interpret_pcr(None)

    # Custom thresholds (oversold=1.15, overbought=0.85)
    assert "Oversold" in OptionsAnalyticsService.interpret_pcr(1.20, oversold_threshold=1.15, overbought_threshold=0.85)
    assert "Neutral" in OptionsAnalyticsService.interpret_pcr(1.10, oversold_threshold=1.15, overbought_threshold=0.85)
    assert "Overbought" in OptionsAnalyticsService.interpret_pcr(0.80, oversold_threshold=1.15, overbought_threshold=0.85)


def test_contract_spec_resolution():
    """Validates configurable contract specs and resolution for indices and equities."""
    # NIFTY Index
    nifty_spec = OptionsAnalyticsService.resolve_contract_spec("NSE_INDEX|Nifty 50")
    assert nifty_spec["lot_size"] == 25
    assert nifty_spec["settlement_type"] == "CASH_SETTLED"
    assert nifty_spec["strike_step"] == 50.0

    # RELIANCE Equity
    reliance_spec = OptionsAnalyticsService.resolve_contract_spec("NSE_EQ|INE002A01018")
    assert reliance_spec["lot_size"] == 250
    assert reliance_spec["settlement_type"] == "PHYSICAL_DELIVERY"
    assert reliance_spec["strike_step"] == 20.0

    # Custom caller override
    custom_spec = OptionsAnalyticsService.resolve_contract_spec(
        "NSE_INDEX|Nifty 50", custom_spec={"lot_size": 75}
    )
    assert custom_spec["lot_size"] == 75
    assert custom_spec["spec_source"] == "CUSTOM_OVERRIDE"

