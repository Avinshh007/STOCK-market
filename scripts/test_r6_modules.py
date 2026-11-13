"""
Automated Verification Suite for Milestone R6:
- Global Market Cues & Directional Synthesis
- Institutional Flows (FII/DII Cash & Derivatives)
- News Intelligence, Financial Sentiment & Events
- Multi-Factor Market Bias Engine & Multi-Timeframe Scenarios
"""

import sys
from pathlib import Path

# Add project root to path
ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

import json
import urllib.request
import urllib.parse
from datetime import datetime

BASE_URL = "http://127.0.0.1:8000/api/v1"


def api_get(path: str, params: dict = None) -> dict:
    url = f"{BASE_URL}{path}"
    if params:
        url += f"?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={"Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        assert resp.status == 200, f"Expected 200 from {url}, got {resp.status}"
        return json.loads(resp.read().decode())


def api_post(path: str, payload: dict = None) -> dict:
    url = f"{BASE_URL}{path}"
    data = json.dumps(payload or {}).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={"Content-Type": "application/json", "Accept": "application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=10) as resp:
        assert resp.status == 200, f"Expected 200 from {url}, got {resp.status}"
        return json.loads(resp.read().decode())


def test_global_cues():
    print("=== TEST 1: Global Market Cues & International Groups ===")
    
    # 1. Global Summary
    summary = api_get("/global/summary")
    print(f"  [✓] /global/summary: US Indices={len(summary.get('us_indices', []))}, Commodities={len(summary.get('commodities', []))}, Currencies={len(summary.get('currencies', []))}, Volatility={len(summary.get('volatility', []))}")
    assert len(summary.get("us_indices", [])) >= 3, "Expected at least 3 US indices"
    assert len(summary.get("commodities", [])) >= 3, "Expected at least 3 commodities"
    assert len(summary.get("currencies", [])) >= 1, "Expected at least 1 currency pair"
    assert len(summary.get("volatility", [])) >= 1, "Expected at least 1 volatility index"
    
    # GIFT Nifty licensing disclaimer check
    gift = summary.get("gift_nifty")
    if gift:
        print(f"      GIFT Nifty status: {gift.get('status_label')}, price: {gift.get('price')}")
        assert "LICENSE" in gift.get("status_label", "") or gift.get("price") is not None
    
    # 2. Global Directional Synthesis
    cues = api_get("/global/cues")
    print(f"  [✓] /global/cues: Risk Environment={cues.get('risk_environment')}, External Bias={cues.get('external_bias')}, Confidence={cues.get('confidence_score')}")
    assert cues.get("external_bias") in ["POSITIVE", "NEGATIVE", "MIXED", "INSUFFICIENT_DATA", "BULLISH", "BEARISH", "NEUTRAL"], "External bias must be valid classification"
    assert len(cues.get("supporting_observations", [])) > 0 or len(cues.get("conflicting_observations", [])) > 0
    
    # 3. Global System Status
    status_resp = api_get("/global/status")
    print(f"  [✓] /global/status: Module 10 Status={status_resp.get('module_10_status')}, Last Refresh={status_resp.get('last_sync_timestamp')}")
    assert status_resp.get("module_10_status") == "operational"


def test_institutional_flows():
    print("=== TEST 2: FII / DII Institutional Flows ===")
    
    # 1. Latest Flows
    latest = api_get("/flows/latest")
    print(f"  [✓] /flows/latest: Trading Date={latest.get('trading_date')}, FII Net=₹{latest.get('fii_net_value')} Cr, DII Net=₹{latest.get('dii_net_value')} Cr, Combined=₹{latest.get('combined_net_value')} Cr")
    assert latest.get("trading_date") is not None
    assert "fii_net_value" in latest and "dii_net_value" in latest and "combined_net_value" in latest
    
    # 2. Flows Summary & Cumulative Totals
    flow_sum = api_get("/flows/summary")
    print(f"  [✓] /flows/summary: 5D Net=₹{flow_sum.get('cum_5d_combined_net')} Cr, 10D Net=₹{flow_sum.get('cum_10d_combined_net')} Cr, 20D Net=₹{flow_sum.get('cum_20d_combined_net')} Cr")
    assert "cum_5d_combined_net" in flow_sum
    assert "cum_20d_combined_net" in flow_sum
    
    # 3. Flow History Paginated
    history = api_get("/flows/history", {"page": 1, "page_size": 10})
    items = history.get("flows", [])
    total = history.get("total_records", 0)
    print(f"  [✓] /flows/history: Total Records={total}, Page={history.get('page')}, Retrieved Items={len(items)}")
    assert total >= 10, "Expected at least 10 historical flow records"
    assert len(items) == 10
    
    # Check schema of first item
    first_item = items[0]
    assert "fii_buy_value" in first_item and "fii_sell_value" in first_item
    assert "dii_buy_value" in first_item and "dii_sell_value" in first_item


def test_news_intelligence():
    print("=== TEST 3: News Intelligence, Financial Sentiment & Events ===")
    
    # 1. News System Status & Source Registry
    news_status = api_get("/news/status")
    sources = news_status.get("sources", [])
    print(f"  [✓] /news/status: Total Sources={len(sources)}, Status={news_status.get('system_status')}")
    assert len(sources) >= 15, "Expected at least 15 registered news publishers"
    assert news_status.get("system_status") == "operational"
    
    # 2. Market Sentiment Summary
    sentiment = api_get("/news/sentiment/summary", {"time_window_hours": 24})
    print(f"  [✓] /news/sentiment/summary: Sentiment Index={sentiment.get('market_sentiment_index')}, Verdict={sentiment.get('sentiment_verdict')}, Bullish={sentiment.get('bullish_pct')}%, Bearish={sentiment.get('bearish_pct')}%")
    assert -100 <= sentiment.get("market_sentiment_index") <= 100
    assert sentiment.get("sentiment_verdict") in ["BULLISH", "BEARISH", "NEUTRAL"]
    
    # 3. News Articles List
    articles = api_get("/news/articles", {"page": 1, "page_size": 15})
    items = articles.get("articles", [])
    total_art = articles.get("total_articles", 0)
    print(f"  [✓] /news/articles: Total Articles={total_art}, Page={articles.get('page')}, Retrieved={len(items)}")
    assert len(items) > 0, "Expected non-empty news feed"
    
    first_article = items[0]
    print(f"      Sample Headline: \"{first_article.get('title')[:60]}...\" (Sentiment: {first_article.get('sentiment_label')}, Impact: {first_article.get('impact_rating')})")
    assert first_article.get("sentiment_label") in ["BULLISH", "BEARISH", "NEUTRAL"]
    assert first_article.get("impact_rating") in ["HIGH", "MEDIUM", "LOW"]
    
    # 4. High-Conviction Events
    events = api_get("/news/events", {"page": 1, "page_size": 10})
    event_items = events.get("events", [])
    total_ev = events.get("total_events", 0)
    print(f"  [✓] /news/events: Total Macro/Corporate Events={total_ev}, Retrieved={len(event_items)}")
    assert len(event_items) > 0, "Expected high-conviction events"


def test_market_bias_engine():
    print("=== TEST 4: Multi-Factor Market Bias Engine & Scenarios ===")
    
    # 1. Bias System Status
    bias_status = api_get("/bias/status")
    print(f"  [✓] /bias/status: Status={bias_status.get('module_12_status')}, Version={bias_status.get('active_config_version')}, Supported={bias_status.get('supported_instruments')}")
    assert bias_status.get("module_12_status") == "operational"
    assert "NIFTY 50" in bias_status.get("supported_instruments")
    
    # 2. Latest Bias for NIFTY 50
    bias = api_get("/bias/latest", {"symbol": "NIFTY 50"})
    print(f"  [✓] /bias/latest (NIFTY 50): Score={bias.get('combined_score')}, Classification={bias.get('bias_classification')}, Conviction={bias.get('heuristic_conviction')}, HTF/LTF={bias.get('htf_ltf_alignment')}")
    assert -100 <= bias.get("combined_score") <= 100
    assert bias.get("bias_classification") in ["BULLISH", "BEARISH", "NEUTRAL"]
    assert 0.0 <= bias.get("heuristic_conviction") <= 1.0
    assert bias.get("is_simulated") is True
    
    # Verify 7 Factors
    factors = bias.get("factors", [])
    print(f"      Factors evaluated: {len(factors)} / 7 factors")
    assert len(factors) == 7, "Expected exactly 7 intelligence factors"
    factor_names = [f.get("factor_name") for f in factors]
    for expected in ["technical", "market_structure", "options", "regime", "news", "global_cues", "flows"]:
        assert expected in factor_names, f"Factor {expected} must be evaluated"
    
    # Verify 5 Timeframes
    timeframes = bias.get("multi_timeframe_analysis", [])
    print(f"      Timeframes synthesized: {[tf.get('timeframe') for tf in timeframes]}")
    assert len(timeframes) == 5, "Expected 5 timeframes: 5m, 15m, 30m, 1h, 1d"
    
    # Verify 3 Scenarios
    scenarios = bias.get("scenarios", {})
    print(f"      Scenarios generated: {list(scenarios.keys())}")
    assert "BULLISH" in scenarios and "BEARISH" in scenarios and "NEUTRAL" in scenarios
    bull_scen = scenarios["BULLISH"]
    assert len(bull_scen.get("trigger_conditions", [])) > 0
    assert len(bull_scen.get("confirmation_requirements", [])) > 0
    assert len(bull_scen.get("invalidating_conditions", [])) > 0
    
    # 3. Factor Breakdown Endpoint
    symbol_encoded = urllib.parse.quote("NIFTY 50")
    factors_direct = api_get(f"/bias/factors/{symbol_encoded}")
    print(f"  [✓] /bias/factors/NIFTY 50: {len(factors_direct)} factors retrieved directly")
    assert len(factors_direct) == 7
    
    # 4. Multi-Timeframe Endpoint
    timeframes_direct = api_get(f"/bias/timeframes/{symbol_encoded}")
    print(f"  [✓] /bias/timeframes/NIFTY 50: {len(timeframes_direct)} timeframes retrieved directly")
    assert len(timeframes_direct) == 5
    
    # 5. Conditional Scenarios Endpoint
    scenarios_direct = api_get(f"/bias/scenarios/{symbol_encoded}")
    print(f"  [✓] /bias/scenarios/NIFTY 50: {list(scenarios_direct.keys())} scenarios retrieved directly")
    assert len(scenarios_direct) == 3
    
    # 6. Trigger On-Demand Evaluation
    eval_resp = api_post("/bias/evaluate", {"symbol": "BANK NIFTY", "timeframe": "15m"})
    print(f"  [✓] POST /bias/evaluate (BANK NIFTY): Fresh Score={eval_resp.get('combined_score')}, Classification={eval_resp.get('bias_classification')}, Reference Price=₹{eval_resp.get('reference_price')}")
    assert eval_resp.get("symbol") == "BANK NIFTY"


def test_regression_prior_modules():
    print("=== TEST 5: Regression Verification (R1 - R5) ===")
    
    # R1/R2 Health & Auth
    health = api_get("/health")
    assert health.get("status") in ["healthy", "ok"], "Backend health check failed"
    print("  [✓] System Health: OK")
    
    # R3 Dashboard
    dash_market = api_get("/market/latest")
    assert isinstance(dash_market, (list, dict))
    print("  [✓] Master Dashboard Quotes (/market/latest): OK")
    
    # R4 Technicals & Instruments
    instruments = api_get("/instruments/search", {"q": "NIFTY", "limit": 5})
    assert len(instruments.get("instruments", [])) > 0
    print("  [✓] Instrument Master: OK")
    
    # R5 Options Chain
    chain = api_get("/options/chain", {"underlying_key": "NSE_INDEX|Nifty 50"})
    assert len(chain.get("chain", [])) >= 20
    print("  [✓] Options Chain Matrix: OK")


if __name__ == "__main__":
    print(f"Starting Milestone R6 Test Suite at {datetime.now().isoformat()}...")
    try:
        test_global_cues()
        test_institutional_flows()
        test_news_intelligence()
        test_market_bias_engine()
        test_regression_prior_modules()
        print("\n=======================================================")
        print("ALL MILESTONE R6 VERIFICATION TESTS PASSED SUCCESSFULLY!")
        print("=======================================================")
    except Exception as e:
        print(f"\n[!] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
