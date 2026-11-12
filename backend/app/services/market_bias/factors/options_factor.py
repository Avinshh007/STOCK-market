"""
Module 6: Options Analytics & Derivative Intelligence Factor Evaluator.
Evaluates Put-Call Ratio (PCR OI & Volume), Call/Put Open Interest Walls,
Max Pain settlement pull, IV skew, and derivative buildup classifications.
"""

from typing import List, Dict, Any, Optional
from backend.app.services.options_service import OptionsAnalyticsService
from backend.app.services.market_bias.scoring_framework import FactorEvaluation


class OptionsFactorEvaluator:
    """Evaluates option chain open interest distribution and derivative sentiment."""

    @classmethod
    def evaluate(cls, symbol: str, spot_price: float) -> FactorEvaluation:
        # Resolve option key
        supported = OptionsAnalyticsService.get_supported_underlyings()
        underlying_key = None
        for key, info in supported.items():
            if symbol.upper() in info.get("name", "").upper() or symbol.upper() in key.upper():
                underlying_key = key
                break

        if not underlying_key:
            # Fallback mapping
            if "BANK" in symbol.upper():
                underlying_key = "NSE_INDEX|Nifty Bank"
            elif "FIN" in symbol.upper():
                underlying_key = "NSE_INDEX|Nifty Fin Service"
            else:
                underlying_key = "NSE_INDEX|Nifty 50"

        try:
            expiries = OptionsAnalyticsService.get_upcoming_expiries(underlying_key)
            if not expiries:
                return FactorEvaluation(
                    factor_name="options",
                    display_name="Options Analytics",
                    score=0.0,
                    confidence=0.0,
                    freshness="MISSING",
                    is_available=False,
                    missing_reason="No derivative option chain contracts available for symbol.",
                )

            near_expiry = expiries[0] if not isinstance(expiries[0], dict) else expiries[0].get("expiry_date")
            chain = OptionsAnalyticsService.generate_synthetic_chain(
                underlying_key=underlying_key,
                expiry=near_expiry,
                spot_price=spot_price,
            )

            pcr_oi = float(chain.get("pcr_oi", 1.0))
            pcr_vol = float(chain.get("pcr_volume", 1.0))
            max_pain = float(chain.get("max_pain", spot_price))
            call_wall = float(chain.get("call_wall", spot_price * 1.02))
            put_wall = float(chain.get("put_wall", spot_price * 0.98))

            sub_scores: List[float] = []
            supporting: List[str] = []
            conflicting: List[str] = []
            metrics: Dict[str, Any] = {
                "pcr_oi": pcr_oi,
                "pcr_vol": pcr_vol,
                "max_pain": max_pain,
                "call_wall": call_wall,
                "put_wall": put_wall,
            }

            # 1. Put-Call Ratio (PCR OI)
            if pcr_oi >= 1.25:
                sub_scores.append(30.0)
                supporting.append(f"PCR(OI) is strongly BULLISH at {pcr_oi:.2f} (Heavy Put writing / Floor support)")
            elif pcr_oi >= 1.05:
                sub_scores.append(15.0)
                supporting.append(f"PCR(OI) in constructive bullish territory ({pcr_oi:.2f})")
            elif pcr_oi <= 0.75:
                sub_scores.append(-30.0)
                conflicting.append(f"PCR(OI) is strongly BEARISH at {pcr_oi:.2f} (Heavy Call writing / Resistance ceiling)")
            elif pcr_oi <= 0.90:
                sub_scores.append(-15.0)
                conflicting.append(f"PCR(OI) tilted bearish ({pcr_oi:.2f})")
            else:
                sub_scores.append(0.0)
                supporting.append(f"PCR(OI) is neutral/balanced at {pcr_oi:.2f}")

            # 2. Max Pain Proximity
            dist_max_pain = (spot_price - max_pain) / spot_price * 100.0
            metrics["dist_max_pain_pct"] = round(dist_max_pain, 2)
            if dist_max_pain > 1.2:
                # Trading well above Max Pain -> Gravitational pull downwards into expiry
                sub_scores.append(-15.0)
                conflicting.append(f"Spot is {dist_max_pain:+.1f}% above Max Pain strike ({max_pain:,.0f}) — Gravitational expiry pull")
            elif dist_max_pain < -1.2:
                # Trading well below Max Pain -> Pull upwards
                sub_scores.append(15.0)
                supporting.append(f"Spot is {dist_max_pain:+.1f}% below Max Pain strike ({max_pain:,.0f}) — Potential upward pull")
            else:
                sub_scores.append(5.0)
                supporting.append(f"Spot aligned tightly with Max Pain strike ({max_pain:,.0f})")

            # 3. Call and Put OI Walls Distance
            dist_call_wall = (call_wall - spot_price) / spot_price * 100.0
            dist_put_wall = (spot_price - put_wall) / spot_price * 100.0
            metrics["dist_call_wall_pct"] = round(dist_call_wall, 2)
            metrics["dist_put_wall_pct"] = round(dist_put_wall, 2)

            if dist_call_wall < 0.4:
                sub_scores.append(-20.0)
                conflicting.append(f"Spot pressing directly against Call Wall ceiling at {call_wall:,.0f}")
            elif dist_put_wall < 0.4:
                sub_scores.append(20.0)
                supporting.append(f"Spot testing Put Wall support floor at {put_wall:,.0f}")
            elif dist_call_wall > dist_put_wall:
                sub_scores.append(10.0)
                supporting.append(f"Adequate upside room to Call Wall ({call_wall:,.0f}, +{dist_call_wall:.1f}%)")
            else:
                sub_scores.append(-10.0)
                conflicting.append(f"Closer proximity to overhead resistance than downside floor")

            # 4. Prevailing Buildup in Strikes Near ATM
            strikes = chain.get("strikes", [])
            atm_strike = chain.get("atm_strike", spot_price)
            near_strikes = [s for s in strikes if abs(s.get("strike", 0.0) - atm_strike) <= (spot_price * 0.015)]
            
            long_buildup_count = sum(1 for s in near_strikes if "LONG_BUILDUP" in s.get("call_buildup", "") or "SHORT_COVERING" in s.get("put_buildup", ""))
            short_buildup_count = sum(1 for s in near_strikes if "SHORT_BUILDUP" in s.get("call_buildup", "") or "LONG_UNWINDING" in s.get("put_buildup", ""))

            if long_buildup_count > short_buildup_count:
                sub_scores.append(15.0)
                supporting.append("Near-ATM derivative strikes show Long Buildup and Short Covering")
            elif short_buildup_count > long_buildup_count:
                sub_scores.append(-15.0)
                conflicting.append("Near-ATM derivative strikes show Short Buildup and Long Unwinding")

            total_raw = sum(sub_scores)
            score = round(max(-100.0, min(100.0, total_raw)), 1)

            pos_cnt = sum(1 for s in sub_scores if s > 0)
            neg_cnt = sum(1 for s in sub_scores if s < 0)
            agreement = max(pos_cnt, neg_cnt) / max(1, len(sub_scores))
            confidence = round(min(0.95, max(0.40, 0.50 + 0.45 * agreement)), 2)

            # Inherit provenance from option chain data
            if isinstance(chain, dict):
                is_sim_val = chain.get("is_simulated")
            else:
                is_sim_val = getattr(chain, "is_simulated", None)

            if is_sim_val is None:
                provenance = "UNKNOWN"
                is_sim = True
            elif is_sim_val is True:
                provenance = "SIMULATED"
                is_sim = True
            elif is_sim_val is False:
                provenance = "REAL"
                is_sim = False
            else:
                provenance = "UNKNOWN"
                is_sim = True

            metrics["provenance"] = provenance
            metrics["is_simulated"] = is_sim

            return FactorEvaluation(
                factor_name="options",
                display_name="Options Analytics",
                score=score,
                confidence=confidence,
                freshness="FRESH",
                is_available=True,
                supporting_observations=supporting,
                conflicting_observations=conflicting,
                metrics=metrics,
                is_simulated=is_sim,
                provenance=provenance,
                correlation_cluster="DERIVATIVES_POSITIONING",
                overlap_notes="Measures option writer positioning (PCR, Call/Put Walls); heuristic only: options positioning cannot alone confirm an underlying breakout without sustained price acceptance and volume.",
            )
        except Exception as exc:
            return FactorEvaluation(
                factor_name="options",
                display_name="Options Analytics",
                score=0.0,
                confidence=0.0,
                freshness="MISSING",
                is_available=False,
                missing_reason=f"Failed to compute option chain metrics: {exc}",
            )
