"""
Unit tests for OptionGreeksEngine & Black-Scholes analytics.
Validates Call/Put pricing against textbook references, Put-Call parity,
Delta, Gamma, Theta, Vega, Rho units, edge cases, and numerical IV inversion.
"""

import pytest
import math
from backend.app.services.greeks_service import OptionGreeksEngine


def test_black_scholes_known_reference_pricing():
    """
    Validates Black-Scholes theoretical call and put pricing against
    Hull's standard reference baseline:
    S=100, K=100, T=1.0 year, r=5%, q=0%, sigma=20%.
    Theoretical Call = 10.4506, Theoretical Put = 5.5735.
    """
    s, k, t, r, q, sigma = 100.0, 100.0, 1.0, 0.05, 0.0, 0.20

    call_price = OptionGreeksEngine.black_scholes_price("CE", s, k, t, r, q, sigma)
    put_price = OptionGreeksEngine.black_scholes_price("PE", s, k, t, r, q, sigma)

    assert pytest.approx(call_price, rel=1e-3) == 10.4506
    assert pytest.approx(put_price, rel=1e-3) == 5.5735


def test_put_call_parity():
    """
    Verifies European Put-Call Parity:
    C - P = S * exp(-q*T) - K * exp(-r*T)
    """
    s, k, t, r, q, sigma = 24500.0, 24000.0, 0.25, 0.07, 0.01, 0.15

    call = OptionGreeksEngine.black_scholes_price("CE", s, k, t, r, q, sigma)
    put = OptionGreeksEngine.black_scholes_price("PE", s, k, t, r, q, sigma)

    lhs = call - put
    rhs = (s * math.exp(-q * t)) - (k * math.exp(-r * t))

    assert pytest.approx(lhs, rel=1e-4) == rhs


def test_greeks_signs_and_bounds():
    """
    Validates analytical properties of First and Second Order Greeks:
    - Call Delta in (0, 1)
    - Put Delta in (-1, 0)
    - Gamma > 0 for both Call and Put
    - Theta < 0 (calendar decay)
    - Vega > 0
    - Call Rho > 0, Put Rho < 0
    """
    s, k, t, r, q, sigma = 100.0, 100.0, 0.5, 0.06, 0.0, 0.20

    call_g = OptionGreeksEngine.calculate_greeks("CE", s, k, t, r, q, sigma)
    put_g = OptionGreeksEngine.calculate_greeks("PE", s, k, t, r, q, sigma)

    # Delta bounds
    assert 0.0 < call_g["delta"] < 1.0
    assert -1.0 < put_g["delta"] < 0.0
    # Delta relation: Call Delta - Put Delta ~= exp(-q*T) = 1.0
    assert pytest.approx(call_g["delta"] - put_g["delta"], abs=1e-3) == 1.0

    # Gamma identical and strictly positive
    assert call_g["gamma"] > 0
    assert pytest.approx(call_g["gamma"], abs=1e-5) == put_g["gamma"]

    # Theta decay is negative for both standard long options
    assert call_g["theta"] < 0
    assert put_g["theta"] < 0

    # Vega positive and identical
    assert call_g["vega"] > 0
    assert pytest.approx(call_g["vega"], abs=1e-4) == put_g["vega"]

    # Rho signs
    assert call_g["rho"] > 0
    assert put_g["rho"] < 0


def test_edge_cases_expiry_and_zero_vol():
    """Validates behavior at expiry (T=0) and near-zero volatility."""
    s, k = 105.0, 100.0

    # 1. At Expiry (T=0)
    call_exp = OptionGreeksEngine.black_scholes_price("CE", s, k, t=0.0)
    put_exp = OptionGreeksEngine.black_scholes_price("PE", s, k, t=0.0)
    assert call_exp == 5.0   # S - K
    assert put_exp == 0.0    # OTM

    greeks_exp = OptionGreeksEngine.calculate_greeks("CE", s, k, t=0.0)
    assert greeks_exp["delta"] == 1.0
    assert greeks_exp["gamma"] == 0.0
    assert greeks_exp["theta"] == 0.0
    assert greeks_exp["vega"] == 0.0

    # 2. Zero Volatility (sigma <= 0.0001)
    call_zero_vol = OptionGreeksEngine.black_scholes_price("CE", s, k, t=0.5, sigma=0.0)
    assert call_zero_vol > 0.0
    greeks_zero_vol = OptionGreeksEngine.calculate_greeks("CE", s, k, t=0.5, sigma=0.0)
    assert greeks_zero_vol["gamma"] == 0.0
    assert greeks_zero_vol["vega"] == 0.0


def test_implied_volatility_solver_roundtrip():
    """
    Validates that Black-Scholes price inverted by the numerical IV solver
    recovers the exact original input volatility within 0.001 (0.1%).
    """
    s, k, t, r, q = 24500.0, 24600.0, 0.10, 0.07, 0.0
    true_sigma = 0.1850  # 18.5%

    call_price = OptionGreeksEngine.black_scholes_price("CE", s, k, t, r, q, true_sigma)
    inverted_iv = OptionGreeksEngine.calculate_implied_volatility("CE", call_price, s, k, t, r, q)

    assert inverted_iv is not None
    assert pytest.approx(inverted_iv, abs=1e-3) == true_sigma

    # Put side roundtrip
    put_price = OptionGreeksEngine.black_scholes_price("PE", s, k, t, r, q, true_sigma)
    inverted_put_iv = OptionGreeksEngine.calculate_implied_volatility("PE", put_price, s, k, t, r, q)

    assert inverted_put_iv is not None
    assert pytest.approx(inverted_put_iv, abs=1e-3) == true_sigma


def test_implied_volatility_arbitrage_violations():
    """Validates that price violating lower or upper bound returns None safely."""
    s, k, t = 100.0, 100.0, 1.0
    # Price = 0 or negative
    assert OptionGreeksEngine.calculate_implied_volatility("CE", 0.0, s, k, t) is None
    # Price >= S for Call (violates upper bound)
    assert OptionGreeksEngine.calculate_implied_volatility("CE", 105.0, s, k, t) is None
