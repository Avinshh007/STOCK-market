"""
Unit and integration tests for Phase 7: Multi-Factor Market Bias & Decision Intelligence Engine (Module 12).
Verifies factor extraction, dynamic weight renormalization, missing factor handling,
multi-timeframe alignment, conditional scenarios, immutable snapshot logging, and REST APIs.
"""

import pytest
from datetime import datetime, timezone
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from backend.app.models.market_bias import MarketBiasSnapshot, BiasEngineConfig
from backend.app.models.system import ModuleStatus
from backend.app.services.market_bias.scoring_framework import (
    ScoringFramework,
    FactorEvaluation,
    DEFAULT_WEIGHTS,
    DEFAULT_THRESHOLDS,
)
from backend.app.services.market_bias.factors.technical_factor import TechnicalFactorEvaluator
from backend.app.services.market_bias.factors.structure_factor import StructureFactorEvaluator
from backend.app.services.market_bias.factors.options_factor import OptionsFactorEvaluator
from backend.app.services.market_bias.factors.regime_factor import RegimeFactorEvaluator
from backend.app.services.market_bias.factors.news_factor import NewsFactorEvaluator
from backend.app.services.market_bias.factors.global_factor import GlobalFactorEvaluator
from backend.app.services.market_bias.factors.flows_factor import FlowsFactorEvaluator
from backend.app.services.market_bias.bias_engine import MarketBiasEngine
from backend.app.services.market_bias.bias_service import MarketBiasService


def _generate_test_candles(count: int = 50, trend: str = "BULLISH") -> pd.DataFrame:
    """Generates deterministic synthetic OHLCV candles for factor testing."""
    now = datetime(2026, 11, 12, 9, 15, 0, tzinfo=timezone.utc)
    timestamps = [now + pd.Timedelta(minutes=5 * i) for i in range(count)]
    
    base = 24500.0
    step = 5.0 if trend == "BULLISH" else (-5.0 if trend == "BEARISH" else 0.0)
    
    records = []
    for i, ts in enumerate(timestamps):
        c = base + (i * step) + (2.0 if i % 2 == 0 else -2.0)
        o = c - (2.0 if trend == "BULLISH" else -2.0)
        h = max(o, c) + 4.0
        l = min(o, c) - 4.0
        v = 15000 + (i * 100)
        records.append({
            "timestamp": ts,
            "open": o,
            "high": h,
            "low": l,
            "close": c,
            "volume": v,
        })
    return pd.DataFrame(records)


# ==============================================================================
# 1. INDIVIDUAL FACTOR EVALUATORS TESTS
# ==============================================================================

def test_technical_factor_bullish_and_empty():
    """Verify TechnicalFactorEvaluator generates bullish score on uptrend and handles empty candles."""
    # Uptrend candles
    df_bull = _generate_test_candles(50, trend="BULLISH")
    ev_bull = TechnicalFactorEvaluator.evaluate(df_bull)
    assert ev_bull.is_available is True
    assert ev_bull.score > 20.0
    assert ev_bull.confidence >= 0.50
    assert len(ev_bull.supporting_observations) > 0

    # Empty candles
    ev_empty = TechnicalFactorEvaluator.evaluate(pd.DataFrame())
    assert ev_empty.is_available is False
    assert ev_empty.freshness == "MISSING"
    assert "Insufficient" in ev_empty.missing_reason


def test_structure_factor_levels():
    """Verify StructureFactorEvaluator computes PDH/PDL and pivots."""
    df = _generate_test_candles(50, trend="BULLISH")
    ev = StructureFactorEvaluator.evaluate(df)
    assert ev.is_available is True
    assert -100.0 <= ev.score <= 100.0
    assert "close" in ev.metrics
    assert "pivot" in ev.metrics


def test_options_factor_evaluation():
    """Verify OptionsFactorEvaluator resolves chain, PCR, and Walls."""
    ev = OptionsFactorEvaluator.evaluate("NIFTY 50", spot_price=24800.0)
    assert ev.is_available is True
    assert -100.0 <= ev.score <= 100.0
    assert "pcr_oi" in ev.metrics
    assert "call_wall" in ev.metrics
    assert "put_wall" in ev.metrics
    assert ev.is_simulated is True


def test_regime_factor_evaluation():
    """Verify RegimeFactorEvaluator detects Bollinger bandwidth and regime."""
    df = _generate_test_candles(50, trend="BULLISH")
    ev = RegimeFactorEvaluator.evaluate(df)
    assert ev.is_available is True
    assert "bandwidth" in ev.metrics
    assert "regime" in ev.metrics


def test_news_factor_evaluation(db_session: Session):
    """Verify NewsFactorEvaluator queries sentiment summary and events."""
    ev = NewsFactorEvaluator.evaluate(db_session, "NIFTY 50")
    assert ev.is_available is True
    assert -100.0 <= ev.score <= 100.0
    assert "sentiment_index" in ev.metrics


def test_global_factor_evaluation(db_session: Session):
    """Verify GlobalFactorEvaluator maps global cue response."""
    ev = GlobalFactorEvaluator.evaluate(db_session)
    assert ev.is_available is True
    assert -100.0 <= ev.score <= 100.0
    assert "risk_environment" in ev.metrics


def test_flows_factor_evaluation(db_session: Session):
    """Verify FlowsFactorEvaluator maps institutional 5d flows and absorption."""
    ev = FlowsFactorEvaluator.evaluate(db_session)
    assert ev.is_available is True
    assert -100.0 <= ev.score <= 100.0
    assert "cum_5d_fii_net" in ev.metrics


# ==============================================================================
# 2. SCORING FRAMEWORK & RENORMALIZATION TESTS
# ==============================================================================

def test_weight_renormalization_all_available():
    """Verify that when all 7 factors are active, weights sum to 1.0 and coverage is 100%."""
    evals = {
        name: FactorEvaluation(
            factor_name=name,
            display_name=name.title(),
            score=50.0,
            confidence=0.8,
            is_available=True,
        )
        for name in DEFAULT_WEIGHTS.keys()
    }

    score, classification, conviction, coverage, results, breakdown = ScoringFramework.renormalize_and_combine(evals)

    assert coverage == 100.0
    assert score == 50.0
    assert classification == "STRONG_BULLISH"
    assert conviction >= 0.70

    norm_sum = sum(r.normalized_weight for r in results)
    assert abs(norm_sum - 1.0) < 1e-4


def test_weight_renormalization_missing_factors():
    """Verify dynamic renormalization excludes missing factors from the denominator."""
    evals = {
        name: FactorEvaluation(
            factor_name=name,
            display_name=name.title(),
            score=40.0,
            confidence=0.8,
            is_available=True,
        )
        for name in DEFAULT_WEIGHTS.keys()
    }

    # Simulate Technical (20%) and Global Cues (10%) being missing
    evals["technical"].is_available = False
    evals["technical"].freshness = "MISSING"
    evals["technical"].missing_reason = "Feed offline"

    evals["global_cues"].is_available = False
    evals["global_cues"].freshness = "MISSING"
    evals["global_cues"].missing_reason = "Feed timeout"

    score, classification, conviction, coverage, results, breakdown = ScoringFramework.renormalize_and_combine(evals)

    # 100% - 20% - 10% = 70% coverage
    assert abs(coverage - 70.0) < 0.1
    assert abs(score - 40.0) < 0.05  # Since all active factors are 40.0, normalized score should remain 40.0
    assert classification == "BULLISH"

    # Normalized weights of active factors must sum to 1.0
    active_norm_sum = sum(r.normalized_weight for r in results if r.is_available)
    assert abs(active_norm_sum - 1.0) < 1e-4

    # Missing factors must have 0.0 normalized weight
    tech_res = next(r for r in results if r.factor_name == "technical")
    assert tech_res.normalized_weight == 0.0
    assert tech_res.weighted_contribution == 0.0
    assert tech_res.is_available is False


def test_insufficient_data_rejection():
    """Verify that if coverage drops below 50.0%, classification is INSUFFICIENT_DATA."""
    evals = {
        name: FactorEvaluation(
            factor_name=name,
            display_name=name.title(),
            score=60.0,
            confidence=0.8,
            is_available=False,
            freshness="MISSING",
        )
        for name in DEFAULT_WEIGHTS.keys()
    }

    # Only 1 factor available (10% coverage)
    evals["news"].is_available = True
    evals["news"].freshness = "FRESH"

    score, classification, conviction, coverage, results, breakdown = ScoringFramework.renormalize_and_combine(evals)

    assert coverage == 10.0
    assert classification == "INSUFFICIENT_DATA"
    assert conviction == 0.0


def test_conflicting_signals_neutral_classification():
    """Verify that strong conflicting signals produce a balanced/neutral classification."""
    evals = {
        name: FactorEvaluation(
            factor_name=name,
            display_name=name.title(),
            score=0.0,
            confidence=0.8,
            is_available=True,
        )
        for name in DEFAULT_WEIGHTS.keys()
    }

    # Bullish factors (+60)
    evals["technical"].score = 60.0
    evals["market_structure"].score = 60.0

    # Bearish factors (-60)
    evals["options"].score = -60.0
    evals["flows"].score = -60.0

    score, classification, conviction, coverage, results, breakdown = ScoringFramework.renormalize_and_combine(evals)

    # Technical (20%) * 60 + Structure (20%) * 60 - Options (15%) * 60 - Flows (15%) * 60 = +6.0
    assert abs(score - 6.0) < 1.0
    assert classification == "NEUTRAL"


# ==============================================================================
# 3. MULTI-TIMEFRAME & SCENARIOS TESTS
# ==============================================================================

def test_multi_timeframe_synthesis():
    """Verify multi-timeframe engine evaluates 5m, 15m, 30m, 1h, and 1d timeframes."""
    tf_candles = {
        tf: _generate_test_candles(30, trend="BULLISH") for tf in ["5m", "15m", "30m", "1h", "1d"]
    }
    mtf_results, alignment, exhaustion = MarketBiasEngine._evaluate_multi_timeframe(tf_candles)

    assert len(mtf_results) == 5
    assert {m.timeframe for m in mtf_results} == {"5m", "15m", "30m", "1h", "1d"}
    assert alignment in ["FULL_BULLISH", "FULL_BEARISH", "HTF_BULLISH_LTF_PULLBACK", "HTF_BEARISH_LTF_BOUNCE", "MIXED_CONFLICT"]


def test_conditional_scenarios_generation():
    """Verify Bullish, Bearish, and Neutral scenarios are generated with valid levels."""
    evals = {
        "market_structure": FactorEvaluation("market_structure", "Structure", 30.0, 0.8, metrics={"pdh": 24900.0, "pdl": 24650.0}),
        "options": FactorEvaluation("options", "Options", 20.0, 0.8, metrics={"call_wall": 25000.0, "put_wall": 24600.0}),
    }
    scenarios = MarketBiasEngine._generate_scenarios(
        ref_price=24800.0,
        evaluations=evals,
        combined_score=25.0,
    )

    assert "BULLISH" in scenarios
    assert "BEARISH" in scenarios
    assert "NEUTRAL" in scenarios

    bull = scenarios["BULLISH"]
    assert bull.breakout_level is not None
    assert len(bull.trigger_conditions) > 0
    assert len(bull.confirmation_requirements) > 0
    assert len(bull.invalidating_conditions) > 0

    bear = scenarios["BEARISH"]
    assert bear.breakdown_level is not None


# ==============================================================================
# 4. REST API ENDPOINTS INTEGRATION TESTS
# ==============================================================================

def test_api_bias_status_endpoint(client: TestClient):
    """Verify GET /api/v1/bias/status returns Module 12 operational state."""
    res = client.get("/api/v1/bias/status")
    assert res.status_code == 200
    data = res.json()
    assert data["module_12_status"] == "operational"
    assert "NIFTY 50" in data["supported_instruments"]
    assert data["total_evaluations"] >= 1


def test_api_bias_latest_endpoint(client: TestClient):
    """Verify GET /api/v1/bias/latest returns complete multi-factor evaluation."""
    res = client.get("/api/v1/bias/latest?symbol=NIFTY%2050")
    assert res.status_code == 200
    data = res.json()
    assert "combined_score" in data
    assert -100.0 <= data["combined_score"] <= 100.0
    assert data["bias_classification"] in [
        "STRONG_BULLISH", "BULLISH", "NEUTRAL", "BEARISH", "STRONG_BEARISH", "INSUFFICIENT_DATA"
    ]
    assert 0.0 <= data["heuristic_conviction"] <= 1.0
    assert len(data["factors"]) == 7
    assert len(data["multi_timeframe_analysis"]) == 5
    assert "BULLISH" in data["scenarios"]
    assert "BEARISH" in data["scenarios"]
    assert "NEUTRAL" in data["scenarios"]


def test_api_bias_instrument_endpoint(client: TestClient):
    """Verify GET /api/v1/bias/instrument/{symbol} for BANK NIFTY."""
    res = client.get("/api/v1/bias/instrument/BANK%20NIFTY")
    assert res.status_code == 200
    data = res.json()
    assert data["symbol"] == "BANK NIFTY"
    assert data["reference_price"] > 40000.0


def test_api_bias_timeframes_endpoint(client: TestClient):
    """Verify GET /api/v1/bias/timeframes/{symbol}."""
    res = client.get("/api/v1/bias/timeframes/NIFTY%2050")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) == 5
    for item in data:
        assert "timeframe" in item
        assert "score" in item
        assert "bias" in item


def test_api_bias_scenarios_endpoint(client: TestClient):
    """Verify GET /api/v1/bias/scenarios/{symbol}."""
    res = client.get("/api/v1/bias/scenarios/NIFTY%2050")
    assert res.status_code == 200
    data = res.json()
    assert "BULLISH" in data
    assert "BEARISH" in data
    assert "NEUTRAL" in data


def test_api_bias_factors_endpoint(client: TestClient):
    """Verify GET /api/v1/bias/factors/{symbol}."""
    res = client.get("/api/v1/bias/factors/NIFTY%2050")
    assert res.status_code == 200
    data = res.json()
    assert isinstance(data, list)
    assert len(data) == 7
    factor_names = {f["factor_name"] for f in data}
    assert factor_names == {
        "technical", "market_structure", "options", "regime", "news", "global_cues", "flows"
    }


def test_api_bias_history_endpoint(client: TestClient):
    """Verify GET /api/v1/bias/history."""
    res = client.get("/api/v1/bias/history?page=1&page_size=10")
    assert res.status_code == 200
    data = res.json()
    assert data["total_records"] >= 1
    assert len(data["snapshots"]) >= 1


def test_api_bias_evaluate_endpoint(client: TestClient):
    """Verify POST /api/v1/bias/evaluate on-demand."""
    payload = {"symbol": "FINNIFTY", "timeframe": "COMPOSITE", "force_refresh": True}
    res = client.post("/api/v1/bias/evaluate", json=payload)
    assert res.status_code == 200
    data = res.json()
    assert data["symbol"] == "FINNIFTY"
    assert "combined_score" in data


def test_api_bias_config_endpoint(client: TestClient):
    """Verify GET /api/v1/bias/config returns active profile."""
    res = client.get("/api/v1/bias/config")
    assert res.status_code == 200
    data = res.json()
    assert "weights" in data
    assert "thresholds" in data
    assert abs(sum(data["weights"].values()) - 1.0) < 1e-4


# ==============================================================================
# 5. PHASE 7.1 AUDIT & RELIABILITY TESTS
# ==============================================================================

def test_provenance_real_only_inputs():
    """Verify that when ALL input factors are verified REAL, aggregate provenance is REAL and is_simulated is False."""
    evals = [
        FactorEvaluation(factor_name="technical", display_name="Technical", score=30.0, confidence=0.8, is_available=True, is_simulated=False, provenance="REAL"),
        FactorEvaluation(factor_name="market_structure", display_name="Structure", score=25.0, confidence=0.8, is_available=True, is_simulated=False, provenance="REAL"),
        FactorEvaluation(factor_name="options", display_name="Options", score=20.0, confidence=0.7, is_available=True, is_simulated=False, provenance="REAL"),
        FactorEvaluation(factor_name="flows", display_name="Flows", score=40.0, confidence=0.8, is_available=True, is_simulated=False, provenance="REAL"),
    ]
    prov, is_sim = ScoringFramework.determine_aggregate_provenance(evals)
    assert prov == "REAL"
    assert is_sim is False


def test_provenance_simulated_only_inputs():
    """Verify that when all factors are SIMULATED, aggregate is SIMULATED and is_simulated is True."""
    evals = [
        FactorEvaluation(factor_name="technical", display_name="Technical", score=30.0, confidence=0.8, is_available=True, is_simulated=True, provenance="SIMULATED"),
        FactorEvaluation(factor_name="market_structure", display_name="Structure", score=25.0, confidence=0.8, is_available=True, is_simulated=True, provenance="SIMULATED"),
        FactorEvaluation(factor_name="options", display_name="Options", score=20.0, confidence=0.7, is_available=True, is_simulated=True, provenance="SIMULATED"),
        FactorEvaluation(factor_name="flows", display_name="Flows", score=40.0, confidence=0.8, is_available=True, is_simulated=True, provenance="SIMULATED"),
    ]
    prov, is_sim = ScoringFramework.determine_aggregate_provenance(evals)
    assert prov == "SIMULATED"
    assert is_sim is True


def test_provenance_mixed_inputs():
    """Verify that when inputs are mixed (some REAL, some SIMULATED), aggregate is MIXED and is_simulated is True."""
    evals = [
        FactorEvaluation(factor_name="technical", display_name="Technical", score=30.0, confidence=0.8, is_available=True, is_simulated=False, provenance="REAL"),
        FactorEvaluation(factor_name="market_structure", display_name="Structure", score=25.0, confidence=0.8, is_available=True, is_simulated=False, provenance="REAL"),
        FactorEvaluation(factor_name="options", display_name="Options", score=20.0, confidence=0.7, is_available=True, is_simulated=True, provenance="SIMULATED"),
        FactorEvaluation(factor_name="flows", display_name="Flows", score=40.0, confidence=0.8, is_available=True, is_simulated=True, provenance="SIMULATED"),
    ]
    prov, is_sim = ScoringFramework.determine_aggregate_provenance(evals)
    assert prov == "MIXED"
    assert is_sim is True


def test_provenance_unknown_missing():
    """Verify that if any factor provenance is UNKNOWN, aggregate is UNKNOWN and is_simulated is True."""
    evals = [
        FactorEvaluation(factor_name="technical", display_name="Technical", score=30.0, confidence=0.8, is_available=True, is_simulated=False, provenance="REAL"),
        FactorEvaluation(factor_name="market_structure", display_name="Structure", score=25.0, confidence=0.8, is_available=True, is_simulated=False, provenance="REAL"),
        FactorEvaluation(factor_name="options", display_name="Options", score=20.0, confidence=0.7, is_available=True, is_simulated=True, provenance="UNKNOWN"),
        FactorEvaluation(factor_name="flows", display_name="Flows", score=40.0, confidence=0.8, is_available=True, is_simulated=False, provenance="REAL"),
    ]
    prov, is_sim = ScoringFramework.determine_aggregate_provenance(evals)
    assert prov == "UNKNOWN"
    assert is_sim is True


def test_enforce_min_required_factor_count_even_if_coverage_ok():
    """Verify that if available factor count < min_required_factors, engine returns INSUFFICIENT_DATA even if coverage >= 50%."""
    # Suppose we have only 2 factors that sum to 55% weight (e.g. customized weights: tech 35%, structure 20%)
    custom_weights = {"technical": 0.35, "market_structure": 0.20, "options": 0.15, "regime": 0.10, "news": 0.10, "flows": 0.10}
    evals = {
        "technical": FactorEvaluation(factor_name="technical", display_name="Tech", score=50.0, confidence=0.8, is_available=True),
        "market_structure": FactorEvaluation(factor_name="market_structure", display_name="Struct", score=40.0, confidence=0.8, is_available=True),
        "options": FactorEvaluation(factor_name="options", display_name="Opt", score=0.0, confidence=0.0, is_available=False, freshness="MISSING"),
        "regime": FactorEvaluation(factor_name="regime", display_name="Regime", score=0.0, confidence=0.0, is_available=False, freshness="MISSING"),
        "news": FactorEvaluation(factor_name="news", display_name="News", score=0.0, confidence=0.0, is_available=False, freshness="MISSING"),
        "flows": FactorEvaluation(factor_name="flows", display_name="Flows", score=0.0, confidence=0.0, is_available=False, freshness="MISSING"),
    }
    # Coverage is 55.0% (>= 50%), but factor count is 2 (< min_factors=4)
    comb_score, classification, conviction, coverage_pct, factors, breakdown = ScoringFramework.renormalize_and_combine(
        evaluations=evals,
        configured_weights=custom_weights,
        min_coverage=50.0,
        min_factors=4,
    )
    assert coverage_pct == 55.0
    assert classification == "INSUFFICIENT_DATA"
    assert comb_score == 0.0
    assert conviction == 0.0


def test_score_symmetry_positive_and_negative():
    """Verify that exactly inverting factor scores produces inverted combined score with identical conviction."""
    evals_pos = {
        "technical": FactorEvaluation(factor_name="technical", display_name="Tech", score=40.0, confidence=0.8, is_available=True),
        "market_structure": FactorEvaluation(factor_name="market_structure", display_name="Struct", score=30.0, confidence=0.8, is_available=True),
        "options": FactorEvaluation(factor_name="options", display_name="Opt", score=20.0, confidence=0.7, is_available=True),
        "flows": FactorEvaluation(factor_name="flows", display_name="Flows", score=50.0, confidence=0.85, is_available=True),
    }
    evals_neg = {
        "technical": FactorEvaluation(factor_name="technical", display_name="Tech", score=-40.0, confidence=0.8, is_available=True),
        "market_structure": FactorEvaluation(factor_name="market_structure", display_name="Struct", score=-30.0, confidence=0.8, is_available=True),
        "options": FactorEvaluation(factor_name="options", display_name="Opt", score=-20.0, confidence=0.7, is_available=True),
        "flows": FactorEvaluation(factor_name="flows", display_name="Flows", score=-50.0, confidence=0.85, is_available=True),
    }

    score_pos, class_pos, conv_pos, cov_pos, _, _ = ScoringFramework.renormalize_and_combine(evaluations=evals_pos, min_factors=3)
    score_neg, class_neg, conv_neg, cov_neg, _, _ = ScoringFramework.renormalize_and_combine(evaluations=evals_neg, min_factors=3)

    assert score_pos == pytest.approx(-score_neg, abs=1e-2)
    assert conv_pos == pytest.approx(conv_neg, abs=1e-2)
    assert class_pos in ["BULLISH", "STRONG_BULLISH"]
    assert class_neg in ["BEARISH", "STRONG_BEARISH"]


def test_scoring_reproducibility():
    """Verify that evaluating the exact same FactorEvaluation bundle twice produces identical outputs."""
    evals = {
        "technical": FactorEvaluation(factor_name="technical", display_name="Tech", score=25.5, confidence=0.75, is_available=True),
        "market_structure": FactorEvaluation(factor_name="market_structure", display_name="Struct", score=18.0, confidence=0.70, is_available=True),
        "options": FactorEvaluation(factor_name="options", display_name="Opt", score=-10.0, confidence=0.65, is_available=True),
        "flows": FactorEvaluation(factor_name="flows", display_name="Flows", score=35.0, confidence=0.80, is_available=True),
    }
    run1 = ScoringFramework.renormalize_and_combine(evaluations=evals, min_factors=3)
    run2 = ScoringFramework.renormalize_and_combine(evaluations=evals, min_factors=3)

    assert run1[0] == run2[0]  # combined_score
    assert run1[1] == run2[1]  # classification
    assert run1[2] == run2[2]  # conviction
    assert run1[3] == run2[3]  # coverage_pct
    assert run1[5] == run2[5]  # factor_breakdown


def test_factor_correlation_clusters_and_summary():
    """Verify factor clusters are categorized and correlation summary explains double-counting mitigations."""
    evals = {
        "technical": FactorEvaluation(factor_name="technical", display_name="Technical Analysis", score=30.0, confidence=0.8, is_available=True, correlation_cluster="PRICE_ACTION", overlap_notes="OHLCV momentum"),
        "market_structure": FactorEvaluation(factor_name="market_structure", display_name="Market Structure", score=25.0, confidence=0.8, is_available=True, correlation_cluster="PRICE_ACTION", overlap_notes="OHLCV levels"),
        "options": FactorEvaluation(factor_name="options", display_name="Options Analytics", score=20.0, confidence=0.7, is_available=True, correlation_cluster="DERIVATIVES_POSITIONING", overlap_notes="PCR/Walls"),
        "flows": FactorEvaluation(factor_name="flows", display_name="FII/DII Flows", score=40.0, confidence=0.8, is_available=True, correlation_cluster="MACRO_FLOWS", overlap_notes="FII flows"),
    }
    _, _, _, _, factor_results, _ = ScoringFramework.renormalize_and_combine(evaluations=evals, min_factors=3)
    assert len(factor_results) == 4
    for f in factor_results:
        assert f.correlation_cluster in ["PRICE_ACTION", "DERIVATIVES_POSITIONING", "MACRO_FLOWS"]
        assert f.overlap_notes is not None

    summary = ScoringFramework.generate_correlation_summary(factor_results)
    assert "PRICE_ACTION" in summary
    assert "DERIVATIVES_POSITIONING" in summary
    assert "MACRO_FLOWS" in summary


def test_historical_snapshot_immutability(db_session: Session):
    """Verify that updating configuration weights does not mutate previously persisted snapshot scores."""
    # Persist a baseline evaluation
    resp = MarketBiasEngine.evaluate_instrument(db=db_session, symbol="NIFTY 50", persist=True)
    orig_snap = db_session.query(MarketBiasSnapshot).filter(MarketBiasSnapshot.id == resp.id).first()
    assert orig_snap is not None
    orig_score = orig_snap.combined_score
    orig_weights_json = orig_snap.factor_weights_json
    orig_cfg = orig_snap.config_version

    # Modify configuration weights in DB
    cfg = db_session.query(BiasEngineConfig).filter(BiasEngineConfig.is_active == True).first()
    if cfg:
        cfg.weight_technical = 0.50
        cfg.weight_flows = 0.05
        db_session.commit()

    # Query the existing historical snapshot again
    refetched_snap = db_session.query(MarketBiasSnapshot).filter(MarketBiasSnapshot.id == resp.id).first()
    assert refetched_snap.combined_score == orig_score
    assert refetched_snap.factor_weights_json == orig_weights_json
    assert refetched_snap.config_version == orig_cfg


def test_snapshot_deduplication(db_session: Session):
    """Verify that calling evaluate_instrument twice in rapid succession reuses snapshot ID rather than creating duplicates."""
    resp1 = MarketBiasEngine.evaluate_instrument(db=db_session, symbol="BANK NIFTY", persist=True)
    count_after_first = db_session.query(MarketBiasSnapshot).filter(MarketBiasSnapshot.symbol == "BANK NIFTY").count()

    resp2 = MarketBiasEngine.evaluate_instrument(db=db_session, symbol="BANK NIFTY", persist=True)
    count_after_second = db_session.query(MarketBiasSnapshot).filter(MarketBiasSnapshot.symbol == "BANK NIFTY").count()

    # Second call within seconds with identical ref_price and score should deduplicate
    assert resp1.id == resp2.id
    assert count_after_second == count_after_first
