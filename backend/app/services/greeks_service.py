"""
Option Greeks Engine & Black-Scholes Analytics.
Calculates Black-Scholes European call/put theoretical prices, Greeks (Delta, Gamma,
Theta per calendar day, Vega per 1% vol, Rho per 1% rate), and numerical IV inversion.
Strictly handles numerical edge cases, boundaries, and zero/negative expiries.
"""

import math
from typing import Dict, Any, Optional, Tuple


class OptionGreeksEngine:
    """
    Quantitative Options Greeks & Implied Volatility Engine.

    Exchange Contract Specifications & Exercise Style:
    - Both NSE Index Options (e.g. NIFTY, BANKNIFTY) and NSE Single Stock Options
      (e.g. RELIANCE, TCS) trade as European-style options ('CE' and 'PE') under
      current National Stock Exchange of India (NSE) regulations.
    - Settlement Convention:
      * Index derivatives are cash-settled against the closing index computation.
      * Individual stock derivatives are subject to mandatory PHYSICAL SETTLEMENT
        upon expiration for in-the-money (ITM) positions, requiring full delivery
        or receipt of the underlying equity shares.

    Black-Scholes-Merton (BSM) Model Assumptions & Limitations:
    1. European-style exercise: Evaluates theoretical value strictly at maturity T.
       (Because current NSE equity derivatives are European-style, the BSM analytical
       formulation applies consistently across both indices and single stocks).
    2. Asset price dynamics: Underlying follows geometric Brownian motion with
       constant drift and lognormal returns distribution.
    3. Constant parameters: Risk-free rate (r) and volatility (sigma) are assumed
       constant over the option lifecycle.
    4. Market friction: Ignores physical delivery margins, securities transaction tax
       (STT), borrow fees, and execution slippage.

    Standard Greek Units:
    - Delta (Δ): Currency sensitivity (₹ change in option price per ₹1.00 move in spot).
    - Gamma (Γ): Delta rate of change (change in Delta per ₹1.00 move in spot).
    - Theta (Θ): Time decay reported PER CALENDAR DAY (1/365 of annualized theta).
    - Vega (V): Volatility sensitivity PER 1% (0.01) CHANGE in annualized IV.
    - Rho (ρ): Interest rate sensitivity PER 1% (0.01) CHANGE in risk-free rate.
    """

    @staticmethod
    def norm_cdf(x: float) -> float:
        """Standard normal cumulative distribution function N(x)."""
        return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))

    @staticmethod
    def norm_pdf(x: float) -> float:
        """Standard normal probability density function N'(x)."""
        return (1.0 / math.sqrt(2.0 * math.pi)) * math.exp(-0.5 * x * x)

    @classmethod
    def calculate_d1_d2(
        cls, s: float, k: float, t: float, r: float, q: float, sigma: float
    ) -> Tuple[float, float]:
        """Calculates Black-Scholes d1 and d2 parameters with numerical safeguarding."""
        if s <= 0 or k <= 0 or t <= 0 or sigma <= 0:
            return 0.0, 0.0

        sigma_sqrt_t = sigma * math.sqrt(t)
        numerator = math.log(s / k) + (r - q + 0.5 * sigma * sigma) * t
        d1 = numerator / sigma_sqrt_t
        d2 = d1 - sigma_sqrt_t

        # Clamp to avoid float overflow in math.exp
        d1 = max(-35.0, min(35.0, d1))
        d2 = max(-35.0, min(35.0, d2))
        return d1, d2

    @classmethod
    def black_scholes_price(
        cls,
        option_type: str,
        s: float,
        k: float,
        t: float,
        r: float = 0.07,
        q: float = 0.0,
        sigma: float = 0.20,
    ) -> float:
        """
        Calculates theoretical Black-Scholes European option price.
        option_type: 'CE' (Call) or 'PE' (Put)
        s: Underlying spot price (>0)
        k: Strike price (>0)
        t: Time to expiry in years (>0)
        r: Annualized risk-free interest rate (e.g. 0.07)
        q: Annualized continuous dividend yield (e.g. 0.0)
        sigma: Annualized implied volatility (e.g. 0.20)
        """
        is_call = option_type.upper().startswith("C")

        # Expiry or zero time edge case
        if t <= 0.0:
            if is_call:
                return max(0.0, s - k)
            else:
                return max(0.0, k - s)

        # Zero volatility edge case
        if sigma <= 0.0001:
            disc_s = s * math.exp(-q * t)
            disc_k = k * math.exp(-r * t)
            if is_call:
                return max(0.0, disc_s - disc_k)
            else:
                return max(0.0, disc_k - disc_s)

        d1, d2 = cls.calculate_d1_d2(s, k, t, r, q, sigma)
        exp_qt = math.exp(-q * t)
        exp_rt = math.exp(-r * t)

        if is_call:
            price = (s * exp_qt * cls.norm_cdf(d1)) - (k * exp_rt * cls.norm_cdf(d2))
        else:
            price = (k * exp_rt * cls.norm_cdf(-d2)) - (s * exp_qt * cls.norm_cdf(-d1))

        return max(0.0, price)

    @classmethod
    def calculate_greeks(
        cls,
        option_type: str,
        s: float,
        k: float,
        t: float,
        r: float = 0.07,
        q: float = 0.0,
        sigma: float = 0.20,
    ) -> Dict[str, float]:
        """
        Calculates Delta, Gamma, Theta (per calendar day), Vega (per 1% IV),
        and Rho (per 1% interest rate) with consistent units.
        """
        is_call = option_type.upper().startswith("C")

        # Expiry edge case
        if t <= 0.00001 or s <= 0 or k <= 0:
            if is_call:
                delta = 1.0 if s > k else 0.0
                intrinsic = max(0.0, s - k)
            else:
                delta = -1.0 if s < k else 0.0
                intrinsic = max(0.0, k - s)
            return {
                "delta": delta,
                "gamma": 0.0,
                "theta": 0.0,
                "vega": 0.0,
                "rho": 0.0,
                "theoretical_price": intrinsic,
            }

        # Zero or invalid volatility
        if sigma <= 0.0001:
            price = cls.black_scholes_price(option_type, s, k, t, r, q, sigma)
            if is_call:
                delta = math.exp(-q * t) if s > k else 0.0
            else:
                delta = -math.exp(-q * t) if s < k else 0.0
            return {
                "delta": delta,
                "gamma": 0.0,
                "theta": 0.0,
                "vega": 0.0,
                "rho": 0.0,
                "theoretical_price": price,
            }

        d1, d2 = cls.calculate_d1_d2(s, k, t, r, q, sigma)
        exp_qt = math.exp(-q * t)
        exp_rt = math.exp(-r * t)
        pdf_d1 = cls.norm_pdf(d1)
        sqrt_t = math.sqrt(t)

        # 1. Delta
        if is_call:
            delta = exp_qt * cls.norm_cdf(d1)
        else:
            delta = exp_qt * (cls.norm_cdf(d1) - 1.0)  # = -exp_qt * norm_cdf(-d1)

        # 2. Gamma (same for Call and Put)
        gamma = (exp_qt * pdf_d1) / (s * sigma * sqrt_t)

        # 3. Theta (annual rate -> divided by 365 for calendar day decay)
        first_term = -(s * exp_qt * pdf_d1 * sigma) / (2.0 * sqrt_t)
        if is_call:
            annual_theta = (
                first_term
                - (r * k * exp_rt * cls.norm_cdf(d2))
                + (q * s * exp_qt * cls.norm_cdf(d1))
            )
        else:
            annual_theta = (
                first_term
                + (r * k * exp_rt * cls.norm_cdf(-d2))
                - (q * s * exp_qt * cls.norm_cdf(-d1))
            )
        theta_per_day = annual_theta / 365.0

        # 4. Vega (annual -> scaled per 1% change in IV: multiply by 0.01)
        raw_vega = s * exp_qt * pdf_d1 * sqrt_t
        vega_per_pct = raw_vega * 0.01

        # 5. Rho (annual -> scaled per 1% change in rate: multiply by 0.01)
        if is_call:
            raw_rho = k * t * exp_rt * cls.norm_cdf(d2)
        else:
            raw_rho = -k * t * exp_rt * cls.norm_cdf(-d2)
        rho_per_pct = raw_rho * 0.01

        theo_price = cls.black_scholes_price(option_type, s, k, t, r, q, sigma)

        return {
            "delta": round(delta, 4),
            "gamma": round(gamma, 6),
            "theta": round(theta_per_day, 4),
            "vega": round(vega_per_pct, 4),
            "rho": round(rho_per_pct, 4),
            "theoretical_price": round(theo_price, 2),
        }

    @classmethod
    def calculate_implied_volatility(
        cls,
        option_type: str,
        market_price: float,
        s: float,
        k: float,
        t: float,
        r: float = 0.07,
        q: float = 0.0,
        max_iterations: int = 100,
        tolerance: float = 1e-4,
    ) -> Optional[float]:
        """
        Inverts Black-Scholes formula using hybrid Newton-Raphson / Bisection solver.
        Returns annualized implied volatility (e.g. 0.22 = 22%), or None if unsolveable.
        """
        is_call = option_type.upper().startswith("C")

        # Boundary checks
        if market_price <= 0.0 or s <= 0 or k <= 0 or t <= 0.0001:
            return None

        # Theoretical lower bound (discounted intrinsic)
        disc_s = s * math.exp(-q * t)
        disc_k = k * math.exp(-r * t)
        intrinsic = max(0.0, (disc_s - disc_k) if is_call else (disc_k - disc_s))

        if market_price < intrinsic - tolerance:
            # Price violates non-arbitrage lower bound
            return None

        # Upper bound check (Call cannot exceed S, Put cannot exceed K)
        if is_call and market_price >= s:
            return None
        if not is_call and market_price >= k:
            return None

        # Initial volatility bracket for bisection
        sigma_low = 0.001
        sigma_high = 5.0  # 500% vol max

        # Newton-Raphson starting point
        sigma = 0.25

        for _ in range(max_iterations):
            price = cls.black_scholes_price(option_type, s, k, t, r, q, sigma)
            diff = price - market_price

            if abs(diff) < tolerance:
                return round(sigma, 4)

            # Update bisection bracket
            if diff > 0:
                sigma_high = sigma
            else:
                sigma_low = sigma

            # Compute Vega for Newton-Raphson step
            d1, _ = cls.calculate_d1_d2(s, k, t, r, q, sigma)
            vega = s * math.exp(-q * t) * cls.norm_pdf(d1) * math.sqrt(t)

            if vega > 1e-6:
                sigma_new = sigma - (diff / vega)
                # If Newton step stays within bracket, use it; otherwise bisect
                if sigma_low < sigma_new < sigma_high:
                    sigma = sigma_new
                else:
                    sigma = 0.5 * (sigma_low + sigma_high)
            else:
                # Bisection fallback
                sigma = 0.5 * (sigma_low + sigma_high)

            if abs(sigma_high - sigma_low) < tolerance:
                return round(sigma, 4)

        return round(sigma, 4)
