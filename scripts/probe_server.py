"""
Live diagnostic verification script.
Starts FastAPI backend in a background process, queries all Phase 0-4 endpoints,
verifies technical indicators, market structure, options chain, Greeks, and Max Pain calculations,
and cleanly shuts down.
"""

import os
import sys
import time
import subprocess
from pathlib import Path
import requests

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

def probe():
    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT)

    # Clean previous diagnostic test artifacts in database before probe run
    try:
        from backend.app.core.database import SessionLocal
        from backend.app.models.risk import RiskLimitUsage
        from backend.app.models.paper_trading import SimulatedPosition
        db = SessionLocal()
        for u in db.query(RiskLimitUsage).all():
            u.current_total_exposure = 0.0
            u.current_open_positions_count = 0
            u.simulated_realized_pnl = 0.0
            u.simulated_unrealized_pnl = 0.0
        for p in db.query(SimulatedPosition).filter(SimulatedPosition.status == "OPEN").all():
            p.status = "CLOSED"
        db.commit()
        db.close()
    except Exception:
        pass

    print("[1/29] Starting FastAPI backend on http://127.0.0.1:8000...")
    proc = subprocess.Popen([sys.executable, "scripts/run_backend.py"], env=env)
    
    try:
        # Wait for server to become responsive
        max_wait = 15
        start_wait = time.time()
        server_ready = False
        while time.time() - start_wait < max_wait:
            try:
                res = requests.get("http://127.0.0.1:8000/api/v1/health", timeout=1)
                if res.status_code == 200:
                    server_ready = True
                    break
            except Exception:
                time.sleep(0.5)

        if not server_ready:
            raise RuntimeError("Backend server failed to start within timeout.")
        
        # 1. Health
        print("[2/23] Testing GET /api/v1/health...")
        res = requests.get("http://127.0.0.1:8000/api/v1/health", timeout=5)
        assert res.status_code == 200
        print("  -> Health OK:", res.json()["status"])
        
        # 2. Upstox
        print("[3/23] Testing GET /api/v1/upstox/status...")
        res_auth = requests.get("http://127.0.0.1:8000/api/v1/upstox/status", timeout=5)
        assert res_auth.status_code == 200
        print("  -> Upstox status OK (is_authenticated:", res_auth.json()["is_authenticated"], ")")
        
        # 3. Instruments
        print("[4/23] Testing GET /api/v1/instruments/status...")
        res_inst = requests.get("http://127.0.0.1:8000/api/v1/instruments/status", timeout=5)
        assert res_inst.status_code == 200
        print("  -> Total instruments:", res_inst.json().get("total_instruments"))

        # 4. Market Feed Status
        print("[5/23] Testing GET /api/v1/market/status...")
        res_mkt = requests.get("http://127.0.0.1:8000/api/v1/market/status", timeout=5)
        assert res_mkt.status_code == 200
        mkt_status = res_mkt.json()
        print(f"  -> Feed provider: {mkt_status.get('feed_provider')}, is_simulated: {mkt_status.get('is_simulated')}")

        # 5. Market Candles
        print("[6/23] Testing GET /api/v1/market/candles?instrument_key=NSE_INDEX|Nifty+50&timeframe=1m...")
        res_candles = requests.get("http://127.0.0.1:8000/api/v1/market/candles?instrument_key=NSE_INDEX|Nifty+50&timeframe=1m&page_size=5", timeout=5)
        assert res_candles.status_code == 200
        c_data = res_candles.json()
        print(f"  -> Total candles: {c_data.get('total_candles')}, Label: '{c_data.get('label')}'")

        # 6. Latest Quote
        print("[7/23] Testing GET /api/v1/market/latest...")
        res_latest = requests.get("http://127.0.0.1:8000/api/v1/market/latest", timeout=5)
        assert res_latest.status_code == 200
        print(f"  -> Received {len(res_latest.json())} active quote snapshots")

        # 7. Data Quality
        print("[8/23] Testing GET /api/v1/market/data-quality...")
        res_dq = requests.get("http://127.0.0.1:8000/api/v1/market/data-quality", timeout=5)
        assert res_dq.status_code == 200
        print(f"  -> Freshness status: {res_dq.json().get('freshness_status')}")

        # 8. Technical Indicators
        print("[9/23] Testing GET /api/v1/analytics/indicators...")
        res_ind = requests.get("http://127.0.0.1:8000/api/v1/analytics/indicators?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m&limit=50", timeout=5)
        assert res_ind.status_code == 200
        ind_data = res_ind.json()
        print(f"  -> Indicators calculated on {ind_data.get('candles_count')} candles. Latest EMA9: {ind_data['latest_indicators'].get('ema_9')}, RSI14: {ind_data['latest_indicators'].get('rsi_14')}")

        # 9. Daily Pivots
        print("[10/23] Testing GET /api/v1/analytics/pivots...")
        res_piv = requests.get("http://127.0.0.1:8000/api/v1/analytics/pivots?instrument_key=NSE_INDEX|Nifty+50", timeout=5)
        assert res_piv.status_code == 200
        piv_data = res_piv.json()
        print(f"  -> Classic Pivot P: {piv_data.get('pivot')}, R1: {piv_data.get('r1')}, S1: {piv_data.get('s1')}")

        # 10. Support & Resistance Zones
        print("[11/23] Testing GET /api/v1/analytics/support-resistance...")
        res_sr = requests.get("http://127.0.0.1:8000/api/v1/analytics/support-resistance?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m", timeout=5)
        assert res_sr.status_code == 200
        sr_data = res_sr.json()
        print(f"  -> Detected {len(sr_data.get('supports', []))} support zones and {len(sr_data.get('resistances', []))} resistance zones")

        # 11. Candlestick Patterns
        print("[12/23] Testing GET /api/v1/analytics/candle-patterns...")
        res_pat = requests.get("http://127.0.0.1:8000/api/v1/analytics/candle-patterns?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m", timeout=5)
        assert res_pat.status_code == 200
        pat_data = res_pat.json()
        print(f"  -> Identified {pat_data.get('total_patterns')} candlestick patterns")

        # 12. Trend Classification
        print("[13/23] Testing GET /api/v1/analytics/trend...")
        res_trd = requests.get("http://127.0.0.1:8000/api/v1/analytics/trend?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m", timeout=5)
        assert res_trd.status_code == 200
        trd_data = res_trd.json()
        print(f"  -> Trend Verdict: {trd_data.get('trend')} (Conviction: {trd_data.get('conviction')})")

        # 13. Market Structure Overview
        print("[14/23] Testing GET /api/v1/analytics/market-structure...")
        res_ms = requests.get("http://127.0.0.1:8000/api/v1/analytics/market-structure?instrument_key=NSE_INDEX|Nifty+50&timeframe=5m", timeout=5)
        assert res_ms.status_code == 200
        ms_data = res_ms.json()
        print(f"  -> Structure Overview OK: Gap: {ms_data.get('gap', {}).get('gap_type')}, OR: {ms_data.get('opening_range')}")

        # 14. Option Chain
        print("[15/23] Testing GET /api/v1/options/chain...")
        res_chain = requests.get("http://127.0.0.1:8000/api/v1/options/chain?underlying_key=NSE_INDEX|Nifty+50", timeout=5)
        assert res_chain.status_code == 200
        ch_data = res_chain.json()
        print(f"  -> Option Chain OK: {len(ch_data['chain'])} strikes. ATM: Rs.{ch_data['atm_strike']}, Max Pain: Rs.{ch_data['max_pain']}, PCR(OI): {ch_data['pcr_oi']}")

        # 15. Option Greeks
        print("[16/23] Testing GET /api/v1/options/greeks...")
        res_greeks = requests.get("http://127.0.0.1:8000/api/v1/options/greeks?underlying_key=NSE_INDEX|Nifty+50", timeout=5)
        assert res_greeks.status_code == 200
        gk_data = res_greeks.json()
        assert gk_data["exercise_style"] == "European (CE/PE)"
        print(f"  -> Greeks computed across {len(gk_data['greeks'])} strikes. Style: {gk_data['exercise_style']}, Settlement: {gk_data['settlement_type']}")

        # 16. Put-Call Ratio
        print("[17/23] Testing GET /api/v1/options/pcr...")
        res_pcr = requests.get("http://127.0.0.1:8000/api/v1/options/pcr?underlying_key=NSE_INDEX|Nifty+50&oversold_threshold=1.25&overbought_threshold=0.75", timeout=5)
        assert res_pcr.status_code == 200
        pcr_data = res_pcr.json()
        assert "HEURISTIC" in pcr_data["nature_of_signal"]
        print(f"  -> PCR(OI): {pcr_data['pcr_oi']}, PCR(Vol): {pcr_data['pcr_volume']}, Interpretation: '{pcr_data['interpretation']}'")

        # 17. Max Pain
        print("[18/23] Testing GET /api/v1/options/max-pain...")
        res_pain = requests.get("http://127.0.0.1:8000/api/v1/options/max-pain?underlying_key=NSE_INDEX|Nifty+50", timeout=5)
        assert res_pain.status_code == 200
        pain_data = res_pain.json()
        assert pain_data["calculation_type"] == "THEORETICAL_INTRINSIC_PAYOUT_MODEL"
        assert "call_quantity_itm" in pain_data["payout_table"][0]
        print(f"  -> Max Pain Strike: Rs.{pain_data['max_pain_strike']}, Model: {pain_data['calculation_type']}, Min Payout: Rs.{pain_data['min_total_payout']:,.0f}")

        # 18. Open Interest Analytics
        print("[19/23] Testing GET /api/v1/options/oi-analysis...")
        res_oi = requests.get("http://127.0.0.1:8000/api/v1/options/oi-analysis?underlying_key=NSE_INDEX|Nifty+50", timeout=5)
        assert res_oi.status_code == 200
        oi_data = res_oi.json()
        print(f"  -> Call Wall: Rs.{oi_data['call_wall_strike']} ({oi_data['call_wall_oi']:,} OI), Put Wall: Rs.{oi_data['put_wall_strike']} ({oi_data['put_wall_oi']:,} OI)")

        # 19. IV Skew & Smile
        print("[20/23] Testing GET /api/v1/options/iv-analysis...")
        res_iv = requests.get("http://127.0.0.1:8000/api/v1/options/iv-analysis?underlying_key=NSE_INDEX|Nifty+50", timeout=5)
        assert res_iv.status_code == 200
        iv_data = res_iv.json()
        print(f"  -> ATM IV: {iv_data['atm_iv']}%, 25-Delta Skew: {iv_data['iv_skew']:+}%")

        # 20. Multi-Expiry Analysis
        print("[21/23] Testing GET /api/v1/options/expiry-analysis...")
        res_exp = requests.get("http://127.0.0.1:8000/api/v1/options/expiry-analysis?underlying_key=NSE_INDEX|Nifty+50", timeout=5)
        assert res_exp.status_code == 200
        exp_data = res_exp.json()
        print(f"  -> Compared {len(exp_data['expiries'])} upcoming derivative expiries")

        # 21. Options Simulation Start & Stop
        print("[22/29] Testing Options Simulation Start & Stop...")
        opt_start = requests.post("http://127.0.0.1:8000/api/v1/options/simulation/start", timeout=5)
        assert opt_start.status_code == 200
        opt_stop = requests.post("http://127.0.0.1:8000/api/v1/options/simulation/stop", timeout=5)
        assert opt_stop.status_code == 200
        print("  -> Options simulation lifecycle start/stop confirmed OK")

        # 22. Module 6 Verification
        print("[23/29] Verifying Module 6 (Options analytics) status...")
        sys_res = requests.get("http://127.0.0.1:8000/api/v1/system/overview", timeout=5)
        assert sys_res.status_code == 200
        modules = {m["module_number"]: m for m in sys_res.json()["modules"]}
        assert modules[6]["status"] == "operational"
        print(f"  -> Module 6 is OPERATIONAL: '{modules[6]['status']}' ({modules[6]['module_name']})")

        # 23. News Sources Registry (Phase 5)
        print("[24/29] Testing GET /api/v1/news/sources...")
        res_sources = requests.get("http://127.0.0.1:8000/api/v1/news/sources", timeout=5)
        assert res_sources.status_code == 200
        src_data = res_sources.json()
        assert src_data["total_sources"] == 20
        print(f"  -> Total Sources: {src_data['total_sources']}, Operational: {src_data['operational_sources']}, Categories: {len(src_data['categories'])}")

        # 24. News Articles Stream (Phase 5)
        print("[25/29] Testing GET /api/v1/news/articles...")
        res_arts = requests.get("http://127.0.0.1:8000/api/v1/news/articles?page=1&page_size=5", timeout=5)
        assert res_arts.status_code == 200
        art_data = res_arts.json()
        assert art_data["total_articles"] > 0
        first_art = art_data["articles"][0]
        print(f"  -> Total Articles in DB: {art_data['total_articles']}, First Article: '{first_art['title'][:40]}...' ({first_art['sentiment_label']})")

        # 25. Market Sentiment Summary & Index (Phase 5)
        print("[26/29] Testing GET /api/v1/news/sentiment/summary...")
        res_sent = requests.get("http://127.0.0.1:8000/api/v1/news/sentiment/summary?time_window_hours=24", timeout=5)
        assert res_sent.status_code == 200
        sent_data = res_sent.json()
        print(f"  -> Sentiment Index: {sent_data['market_sentiment_index']:+.1f} ({sent_data['sentiment_verdict']}), Bullish: {sent_data['bullish_pct']}%, Bearish: {sent_data['bearish_pct']}%")

        # 26. Market Event Radar (Phase 5)
        print("[27/29] Testing GET /api/v1/news/events...")
        res_evts = requests.get("http://127.0.0.1:8000/api/v1/news/events?limit=5", timeout=5)
        assert res_evts.status_code == 200
        evt_data = res_evts.json()
        print(f"  -> Detected {evt_data['total_events']} high-conviction market events. Latest: '{evt_data['events'][0]['headline'][:40]}...'")

        # 27. News Feed Ingestion Sync (Phase 5)
        print("[28/34] Testing POST /api/v1/news/sync...")
        res_sync = requests.post("http://127.0.0.1:8000/api/v1/news/sync", timeout=45)
        assert res_sync.status_code == 200
        sync_data = res_sync.json()
        print(f"  -> News Sync OK: status='{sync_data['status']}', total articles in DB={sync_data['total_articles_in_db']}")

        # 28. Phase 5.1 System Status & Source Verification Audit
        print("[29/34] Testing GET /api/v1/news/status...")
        res_nstatus = requests.get("http://127.0.0.1:8000/api/v1/news/status", timeout=5)
        assert res_nstatus.status_code == 200
        nstatus_data = res_nstatus.json()
        assert nstatus_data["total_sources"] == 20
        print(f"  -> News Status: {nstatus_data['system_status']} | Operational: {nstatus_data['operational_sources_count']}, Pending License: {nstatus_data['pending_license_count']}, Auth Required: {nstatus_data['auth_required_count']}")

        # 29. Phase 5.1 Entity Intelligence Aggregation
        print("[30/34] Testing GET /api/v1/news/entities...")
        res_entities = requests.get("http://127.0.0.1:8000/api/v1/news/entities", timeout=5)
        assert res_entities.status_code == 200
        ent_data = res_entities.json()
        print(f"  -> Tracked Entities: {ent_data['total_entities_tracked']}")

        # 30. Phase 5.1 Impact Horizon Analysis
        print("[31/34] Testing GET /api/v1/news/impact...")
        res_impact = requests.get("http://127.0.0.1:8000/api/v1/news/impact", timeout=5)
        assert res_impact.status_code == 200
        imp_data = res_impact.json()
        print(f"  -> Impact Horizons: Intraday={len(imp_data['immediate_intraday'])}, Short-term={len(imp_data['short_term_days'])}, Structural={len(imp_data['structural_weeks'])}")

        # 31. Phase 5.1 Executive News Digest
        print("[32/34] Testing GET /api/v1/news/digest...")
        res_digest = requests.get("http://127.0.0.1:8000/api/v1/news/digest", timeout=5)
        assert res_digest.status_code == 200
        dig_data = res_digest.json()
        print(f"  -> News Digest: Sentiment Index={dig_data['market_sentiment_index']:+.1f}, Breaking Stories={len(dig_data['breaking_top_stories'])}, Clusters={len(dig_data['cross_publisher_event_groups'])}")

        # 32. Phase 5.1 Sync Audit Logs
        print("[33/34] Testing GET /api/v1/news/sync-logs...")
        res_synclogs = requests.get("http://127.0.0.1:8000/api/v1/news/sync-logs?page=1&page_size=5", timeout=5)
        assert res_synclogs.status_code == 200
        log_data = res_synclogs.json()
        print(f"  -> Sync Audit Logs: Total Logs={log_data['total_logs']}")

        # 33. Module 9 Verification (Phase 5 & 5.1)
        print("[34/46] Verifying Module 9 (News intelligence) status...")
        sys_res2 = requests.get("http://127.0.0.1:8000/api/v1/system/overview", timeout=5)
        assert sys_res2.status_code == 200
        modules2 = {m["module_number"]: m for m in sys_res2.json()["modules"]}
        assert modules2[9]["status"] == "operational"
        print(f"  -> Module 9 is OPERATIONAL: '{modules2[9]['status']}' ({modules2[9]['module_name']})")

        # 34. Phase 6 Global Status & Licensing
        print("[35/46] Testing GET /api/v1/global/status...")
        res_gstatus = requests.get("http://127.0.0.1:8000/api/v1/global/status", timeout=5)
        assert res_gstatus.status_code == 200
        gstatus_data = res_gstatus.json()
        assert gstatus_data["module_10_status"] == "operational"
        assert gstatus_data["module_11_status"] == "operational"
        assert gstatus_data["gift_nifty_status"] == "LICENSE_REQUIRED"
        print(f"  -> Global Status: Module 10={gstatus_data['module_10_status']}, Module 11={gstatus_data['module_11_status']}, GIFT Nifty={gstatus_data['gift_nifty_status']}")

        # 35. Phase 6 Global Instruments Registry
        print("[36/46] Testing GET /api/v1/global/instruments...")
        res_ginstruments = requests.get("http://127.0.0.1:8000/api/v1/global/instruments", timeout=5)
        assert res_ginstruments.status_code == 200
        ginst_data = res_ginstruments.json()
        assert ginst_data["total_instruments"] == 9
        print(f"  -> Global Instruments: {ginst_data['total_instruments']} registered across 5 asset classes")

        # 36. Phase 6 Global Market Summary
        print("[37/46] Testing GET /api/v1/global/summary...")
        res_gsummary = requests.get("http://127.0.0.1:8000/api/v1/global/summary", timeout=5)
        assert res_gsummary.status_code == 200
        gsum_data = res_gsummary.json()
        assert len(gsum_data["us_indices"]) == 3
        assert len(gsum_data["commodities"]) == 3
        assert len(gsum_data["currencies"]) == 1
        assert len(gsum_data["volatility"]) == 1
        assert gsum_data["gift_nifty"]["status_label"] == "LICENSE_REQUIRED"
        print(f"  -> Market Summary: US Indices={len(gsum_data['us_indices'])}, Commodities={len(gsum_data['commodities'])}, GIFT Nifty status={gsum_data['gift_nifty']['status_label']}")

        # 37. Phase 6 Global Cue Engine Synthesis
        print("[38/46] Testing GET /api/v1/global/cues...")
        res_gcues = requests.get("http://127.0.0.1:8000/api/v1/global/cues", timeout=5)
        assert res_gcues.status_code == 200
        gcues_data = res_gcues.json()
        assert gcues_data["risk_environment"] in ["RISK_ON", "RISK_OFF", "MIXED"]
        assert gcues_data["external_bias"] in ["POSITIVE", "NEGATIVE", "MIXED", "INSUFFICIENT_DATA"]
        assert 0.0 <= gcues_data["confidence_score"] <= 1.0
        print(f"  -> Global Cues: Environment={gcues_data['risk_environment']}, External Bias={gcues_data['external_bias']}, Conviction={gcues_data['confidence_score']*100:.0f}%")

        # 38. Phase 6 Institutional Flow Analysis (FII/DII)
        print("[39/46] Testing GET /api/v1/flows/status & /api/v1/flows/summary...")
        res_fstatus = requests.get("http://127.0.0.1:8000/api/v1/flows/status", timeout=5)
        assert res_fstatus.status_code == 200
        fstatus_data = res_fstatus.json()
        assert fstatus_data["market_segment"] == "CASH"
        assert "cum_5d_fii_net" in fstatus_data
        print(f"  -> Institutional Flows: FII Trend={fstatus_data['fii_trend']}, DII Trend={fstatus_data['dii_trend']}, 5d FII Net=₹{fstatus_data['cum_5d_fii_net']:+,.0f} Cr")

        # 39. Phase 6 Global Provider Synchronization
        print("[40/46] Testing POST /api/v1/global/sync...")
        res_gsync = requests.post("http://127.0.0.1:8000/api/v1/global/sync", timeout=45)
        assert res_gsync.status_code == 200
        gsync_data = res_gsync.json()
        assert gsync_data["status"] in ["SUCCESS", "PARTIAL"]
        print(f"  -> Sync Telemetry: Status={gsync_data['status']}, Providers Synced={gsync_data['providers_synced']}, Quotes Updated={gsync_data['instruments_updated']}")

        # 40. Phase 6 Module 10 and 11 Operational Verification
        print("[41/46] Verifying Module 10 (Global cues) & Module 11 (FII/DII) in System Overview...")
        sys_res3 = requests.get("http://127.0.0.1:8000/api/v1/system/overview", timeout=5)
        assert sys_res3.status_code == 200
        modules3 = {m["module_number"]: m for m in sys_res3.json()["modules"]}
        assert modules3[10]["status"] == "operational"
        assert modules3[11]["status"] == "operational"
        print(f"  -> Module 10 is OPERATIONAL: '{modules3[10]['status']}' ({modules3[10]['module_name']})")
        print(f"  -> Module 11 is OPERATIONAL: '{modules3[11]['status']}' ({modules3[11]['module_name']})")

        # 41. Phase 7 Module 12 Bias Engine Status
        print("[42/46] Testing GET /api/v1/bias/status...")
        res_bstatus = requests.get("http://127.0.0.1:8000/api/v1/bias/status", timeout=5)
        assert res_bstatus.status_code == 200
        bstatus_data = res_bstatus.json()
        assert bstatus_data["module_12_status"] == "operational"
        assert bstatus_data["active_config_version"] is not None
        assert "NIFTY 50" in bstatus_data["supported_instruments"]
        print(f"  -> Bias Engine Status: {bstatus_data['module_12_status']}, Active Profile: {bstatus_data['active_config_version']}, Freshness: {bstatus_data['freshness_verdict']}")

        # 42. Phase 7 Latest Bias Evaluation & Factor Breakdown
        print("[43/46] Testing GET /api/v1/bias/latest & /api/v1/bias/factors...")
        res_blatest = requests.get("http://127.0.0.1:8000/api/v1/bias/latest?symbol=NIFTY%2050", timeout=5)
        assert res_blatest.status_code == 200
        blatest_data = res_blatest.json()
        assert -100.0 <= blatest_data["combined_score"] <= 100.0
        assert blatest_data["bias_classification"] in ["STRONG_BULLISH", "BULLISH", "NEUTRAL", "BEARISH", "STRONG_BEARISH", "INSUFFICIENT_DATA"]
        assert blatest_data["coverage_pct"] >= 50.0
        print(f"  -> Latest Bias: {blatest_data['symbol']} = {blatest_data['combined_score']:+.1f} ({blatest_data['bias_classification']}), Conviction={blatest_data['heuristic_conviction']*100:.0f}%, Coverage={blatest_data['coverage_pct']:.0f}%")

        # 43. Phase 7 Multi-Timeframe Bias Breakdown
        print("[44/46] Testing GET /api/v1/bias/timeframes/NIFTY%2050...")
        res_btf = requests.get("http://127.0.0.1:8000/api/v1/bias/timeframes/NIFTY%2050", timeout=5)
        assert res_btf.status_code == 200
        btf_list = res_btf.json()
        assert isinstance(btf_list, list) and len(btf_list) >= 4
        tf_names = [t["timeframe"] for t in btf_list]
        assert "15m" in tf_names and "1d" in tf_names
        print(f"  -> Multi-Timeframe Alignment: Timeframes evaluated={tf_names}")

        # 44. Phase 7 Conditional Scenarios (Bullish, Bearish, Neutral)
        print("[45/46] Testing GET /api/v1/bias/scenarios/NIFTY%2050...")
        res_bscen = requests.get("http://127.0.0.1:8000/api/v1/bias/scenarios/NIFTY%2050", timeout=5)
        assert res_bscen.status_code == 200
        bscen_dict = res_bscen.json()
        assert "BULLISH" in bscen_dict and "BEARISH" in bscen_dict and "NEUTRAL" in bscen_dict
        print(f"  -> Scenarios: Generated {len(bscen_dict)} conditional paths (BULLISH, BEARISH, NEUTRAL)")

        # 45. Phase 7 Dynamic Evaluation & Module 12 Verification in System Overview
        print("[46/51] Testing POST /api/v1/bias/evaluate & verifying Module 12 in System Overview...")
        res_beval = requests.post("http://127.0.0.1:8000/api/v1/bias/evaluate", json={"symbol": "NIFTY 50"}, timeout=15)
        assert res_beval.status_code == 200
        beval_data = res_beval.json()
        assert -100.0 <= beval_data["combined_score"] <= 100.0

        sys_res4 = requests.get("http://127.0.0.1:8000/api/v1/system/overview", timeout=5)
        assert sys_res4.status_code == 200
        modules4 = {m["module_number"]: m for m in sys_res4.json()["modules"]}
        assert modules4[12]["status"] == "operational"
        print(f"  -> Dynamic Evaluation: score={beval_data['combined_score']:+.1f}, verdict={beval_data['bias_classification']}")
        print(f"  -> Module 12 is OPERATIONAL: '{modules4[12]['status']}' ({modules4[12]['module_name']})")

        # 46. Phase 8 Module 13 & 14 Status Telemetry
        print("[47/51] Testing GET /api/v1/backtest/status...")
        res_bk_status = requests.get("http://127.0.0.1:8000/api/v1/backtest/status", timeout=5)
        assert res_bk_status.status_code == 200
        bk_status_data = res_bk_status.json()
        assert bk_status_data["module_13_status"] == "operational"
        assert bk_status_data["module_14_status"] == "operational"
        assert bk_status_data["active_cost_model"] == "ESTIMATED_NSE_v2"
        print(f"  -> Module 13 Status: {bk_status_data['module_13_status']}, Module 14 Status: {bk_status_data['module_14_status']}, Cost Model: {bk_status_data['active_cost_model']}")

        # 47. Phase 8 Datasets & Strategies Catalog
        print("[48/51] Testing GET /api/v1/backtest/datasets & /api/v1/backtest/strategies...")
        res_datasets = requests.get("http://127.0.0.1:8000/api/v1/backtest/datasets", timeout=5)
        assert res_datasets.status_code == 200
        ds_list = res_datasets.json()
        assert len(ds_list) >= 1
        res_strats = requests.get("http://127.0.0.1:8000/api/v1/backtest/strategies", timeout=5)
        assert res_strats.status_code == 200
        strat_list = res_strats.json()
        assert len(strat_list) >= 1
        print(f"  -> Catalog: {len(ds_list)} validated datasets, {len(strat_list)} strategy templates")

        # 48. Phase 8 Event-Driven Backtest Run & Indian Cost Model
        print("[49/51] Testing POST /api/v1/backtest/run (Event-Driven Simulation)...")
        bk_payload = {
            "symbol": "NIFTY 50",
            "timeframe": "15m",
            "initial_capital": 100000.0,
            "position_size_pct": 0.95,
            "strategy_config": {
                "strategy_name": "MultiFactor_Bias_Continuation",
                "strategy_type": "BIAS_THRESHOLD",
                "bias_entry_threshold": 25.0,
                "bias_short_threshold": -25.0,
                "require_mtf_confirmation": False,
                "stop_loss_pct": 0.008,
                "take_profit_pct": 0.016,
            },
            "cost_config": {
                "market_segment": "NSE_EQUITY_INTRADAY",
                "cost_model_label": "ESTIMATED_NSE_v2",
                "lot_size": 50,
            },
        }
        res_run = requests.post("http://127.0.0.1:8000/api/v1/backtest/run?persist=true", json=bk_payload, timeout=15)
        assert res_run.status_code == 200
        run_data = res_run.json()
        assert run_data["status"] == "COMPLETED"
        assert run_data["data_provenance"] in ["SIMULATED", "REAL"]
        assert run_data["market_segment"] == "NSE_EQUITY_INTRADAY"
        run_id = run_data["run_id"]
        metrics = run_data["metrics"]
        print(f"  -> Backtest Run: {run_id} | Segment={run_data['market_segment']} | Net PnL=₹{run_data['net_profit']:+,.2f} ({run_data['return_pct']:+.2f}%) | Trades={metrics['total_trades']}, WinRate={metrics['win_rate_pct']:.1f}%, ProfitFactor={metrics['profit_factor']:.2f}, Sharpe={metrics['sharpe_ratio']:.2f}")

        # 49. Phase 8 Historical Prediction Evaluation Audit
        print("[50/51] Testing POST /api/v1/backtest/evaluate-predictions (Multi-Horizon Audit)...")
        res_eval = requests.post("http://127.0.0.1:8000/api/v1/backtest/evaluate-predictions?symbol=NIFTY%2050", timeout=15)
        assert res_eval.status_code == 200
        eval_data = res_eval.json()
        assert len(eval_data["accuracy_by_horizon"]) >= 1
        assert "unique_snapshots_evaluated" in eval_data
        assert "sample_verdict" in eval_data
        print(f"  -> Prediction Evaluation: Snapshots={eval_data['unique_snapshots_evaluated']}, Total Obs={eval_data['total_evaluated']}, Evaluable={eval_data['evaluable_observations_count']}, InsufficientData={eval_data['insufficient_data_count']}, DirectionalAcc={eval_data['overall_directional_accuracy_pct']:.1f}%, Verdict={eval_data['sample_verdict']}")

        # 50. Phase 8 Walk-Forward Validation & Module 13/14 Verification in Overview
        print("[51/51] Testing POST /api/v1/backtest/walk-forward & verifying Modules 13 & 14 in System Overview...")
        res_wf = requests.post("http://127.0.0.1:8000/api/v1/backtest/walk-forward?num_windows=3", json=bk_payload, timeout=15)
        assert res_wf.status_code == 200
        wf_data = res_wf.json()
        assert wf_data["total_windows"] == 3
        valid_verdicts = [
            "ROBUST", "MODERATELY_DEGRADED", "SEVERELY_OVERFITTED",
            "NO_TRADES", "NEGATIVE_IN_SAMPLE", "INSUFFICIENT_DATA"
        ]
        assert wf_data["overfitting_verdict"] in valid_verdicts

        sys_res5 = requests.get("http://127.0.0.1:8000/api/v1/system/overview", timeout=5)
        assert sys_res5.status_code == 200
        modules5 = {m["module_number"]: m for m in sys_res5.json()["modules"]}
        assert modules5[13]["status"] == "operational"
        assert modules5[14]["status"] == "operational"
        wfe_str = f"{wf_data['walk_forward_efficiency_ratio']:.2f}" if wf_data['walk_forward_efficiency_ratio'] is not None else "N/A"
        print(f"  -> Walk-Forward Validation: WFE={wfe_str}, Verdict={wf_data['overfitting_verdict']} | Reason: {wf_data.get('verdict_explanation')}")
        print(f"  -> Module 13 is OPERATIONAL: '{modules5[13]['status']}' ({modules5[13]['module_name']})")
        print(f"  -> Module 14 is OPERATIONAL: '{modules5[14]['status']}' ({modules5[14]['module_name']})")

        # 51. Phase 9 Module 15 Alerts Engine Status & Rules
        print("[52/57] Testing GET /api/v1/alerts/status & GET /api/v1/alerts/rules...")
        res_alt_stat = requests.get("http://127.0.0.1:8000/api/v1/alerts/status", timeout=5)
        assert res_alt_stat.status_code == 200
        alt_stat = res_alt_stat.json()
        assert alt_stat["module_15_status"] == "operational"

        res_alt_rules = requests.get("http://127.0.0.1:8000/api/v1/alerts/rules", timeout=5)
        assert res_alt_rules.status_code == 200
        rules_list = res_alt_rules.json()
        assert len(rules_list) >= 10
        print(f"  -> Alerts Status: {alt_stat['module_15_status']} | Active Rules={len(rules_list)} | Rules Registered={alt_stat['total_rules_registered']}")

        # 52. Phase 9 Condition Scan & Multi-Factor Opportunity Dispatch
        print("[53/61] Testing POST /api/v1/alerts/evaluate (Simulated Multi-Factor Scan)...")
        res_scan = requests.post("http://127.0.0.1:8000/api/v1/alerts/evaluate", json={"symbol": "NIFTY 50", "timeframe": "15m"}, timeout=10)
        assert res_scan.status_code == 200
        scan_data = res_scan.json()
        assert "alerts" in scan_data
        assert "data_provenance" in scan_data
        print(f"  -> Alert Scan: Evaluated {scan_data['total_rules_evaluated']} rules | Dispatched={scan_data['new_alerts_count']} | Suppressed={scan_data['suppressed_cooldown_count']} | Feed={scan_data['feed_status']}")

        # Phase 9.1.1 Operator Security Authentication
        print("[54/65] Testing Operator Authentication & Token Issuance (POST /auth/operator/login & GET /me)...")
        # 54a. Verify unauthenticated administrative call is rejected with 401
        res_unauth = requests.post("http://127.0.0.1:8000/api/v1/safety/kill-switch", json={"reason": "Unauth Test"}, timeout=5)
        assert res_unauth.status_code == 401
        print("  -> Security Guardrail OK: Unauthenticated administrative request rejected (HTTP 401)")

        # 54b. Authenticate operator
        res_login = requests.post(
            "http://127.0.0.1:8000/api/v1/auth/operator/login",
            json={"username": "admin", "password": "MarketAnalyzerAdmin2026!"},
            timeout=5,
        )
        assert res_login.status_code == 200
        auth_data = res_login.json()
        op_token = auth_data["token"]
        auth_headers = {"Authorization": f"Bearer {op_token}"}
        print(f"  -> Operator authenticated: User='{auth_data['operator']['username']}', Role='{auth_data['operator']['role']}', Token={op_token[:8]}...{op_token[-4:]}")

        # 54c. Verify GET /me
        res_me = requests.get("http://127.0.0.1:8000/api/v1/auth/operator/me", headers=auth_headers, timeout=5)
        assert res_me.status_code == 200
        assert res_me.json()["username"] == "admin"

        # Phase 9.1 Background Alert Scheduler & Operator Security Controls
        print("[55/65] Testing Background Scheduler Telemetry & Controls (GET/POST /alerts/scheduler/*)...")
        res_sched_stat = requests.get("http://127.0.0.1:8000/api/v1/alerts/scheduler/status", timeout=5)
        assert res_sched_stat.status_code == 200
        sched_data = res_sched_stat.json()
        assert "is_running" in sched_data
        assert "market_session_open" in sched_data

        res_sched_pause = requests.post("http://127.0.0.1:8000/api/v1/alerts/scheduler/pause", json={"operator": "admin", "reason": "Diagnostic Pause"}, headers=auth_headers, timeout=5)
        assert res_sched_pause.status_code == 200
        assert res_sched_pause.json()["is_paused"] is True

        res_sched_resume = requests.post("http://127.0.0.1:8000/api/v1/alerts/scheduler/resume", json={"operator": "admin", "reason": "Diagnostic Resume"}, headers=auth_headers, timeout=5)
        assert res_sched_resume.status_code == 200
        assert res_sched_resume.json()["is_paused"] is False

        res_sched_trig = requests.post("http://127.0.0.1:8000/api/v1/alerts/scheduler/trigger", json={"force": True, "operator": "admin"}, headers=auth_headers, timeout=15)
        assert res_sched_trig.status_code == 200
        trig_data = res_sched_trig.json()
        assert trig_data["status"] in ["COMPLETED", "SKIPPED_OVERLAPPING", "SKIPPED_MULTI_PROCESS_LOCK"]
        print(f"  -> Scheduler Telemetry: Running={sched_data['is_running']}, Session='{sched_data['market_session_message']}', Trigger Result='{trig_data['status']}'")

        # 53. Phase 9 Module 16 Risk Profile, Limits & Exposure
        print("[58/65] Testing GET /api/v1/risk/status, GET /api/v1/risk/profile & GET /api/v1/risk/limits...")
        res_rsk_stat = requests.get("http://127.0.0.1:8000/api/v1/risk/status", timeout=5)
        assert res_rsk_stat.status_code == 200
        assert res_rsk_stat.json()["module_16_status"] == "operational"

        res_rsk_prof = requests.get("http://127.0.0.1:8000/api/v1/risk/profile", timeout=5)
        assert res_rsk_prof.status_code == 200
        prof_data = res_rsk_prof.json()
        assert prof_data["profile_name"] == "DEFAULT_CONSERVATIVE"

        # Update risk profile with operator authorization
        res_rsk_upd = requests.put("http://127.0.0.1:8000/api/v1/risk/profile", json={"max_daily_loss_pct": 2.0}, headers=auth_headers, timeout=5)
        assert res_rsk_upd.status_code == 200

        res_rsk_lim = requests.get("http://127.0.0.1:8000/api/v1/risk/limits", timeout=5)
        assert res_rsk_lim.status_code == 200
        lim_data = res_rsk_lim.json()
        print(f"  -> Risk Status: {res_rsk_stat.json()['module_16_status']} | Profile={prof_data['profile_name']} (Cap=₹{prof_data['simulated_capital']:,.0f}) | Rem. Loss Allowance=₹{lim_data['remaining_daily_loss_allowance']:,.2f}")

        # 54. Phase 9 Independent Pre-Trade Risk Evaluation (12 Gates + Lot Sizing from Instrument Master)
        print("[59/65] Testing POST /api/v1/risk/assess (12-Gate Independent Pre-Trade Evaluation)...")
        prop_payload = {
            "symbol": "NIFTY 50",
            "direction": "BUY",
            "proposed_entry_price": 24500.0,
            "stop_loss_price": 24450.0,
            "target_price": 24650.0,
            "capital_override": 5000000.0,
            "context_notes": "Live Probe Test Confluence",
        }
        res_assess = requests.post("http://127.0.0.1:8000/api/v1/risk/assess", json=prop_payload, timeout=5)
        assert res_assess.status_code == 200
        assess_data = res_assess.json()
        assert "gate_decision" in assess_data
        assert assess_data["lot_size"] in (25, 50)
        assert assess_data["calculated_quantity"] % assess_data["lot_size"] == 0
        print(f"  -> Risk Gate Outcome: {assess_data['gate_decision']} | Lot Size={assess_data['lot_size']} | Sized Qty={assess_data['calculated_quantity']} | R:R={assess_data['reward_to_risk_ratio']:.2f} | Costs=₹{assess_data['estimated_costs']:.2f}")

        # 55. Phase 9 Emergency Kill Switch Trip & Manual Resumption
        print("[60/65] Testing Emergency Kill Switch Trip, Proposal Blockage, and Manual Resumption...")
        res_trip = requests.post("http://127.0.0.1:8000/api/v1/safety/kill-switch", json={"reason": "Diagnostic Kill-Switch Test"}, headers=auth_headers, timeout=5)
        assert res_trip.status_code == 200
        assert res_trip.json()["is_kill_switch_active"] is True

        # Verify proposal blockage under kill switch
        res_blocked = requests.post("http://127.0.0.1:8000/api/v1/risk/assess", json=prop_payload, timeout=5)
        assert res_blocked.status_code == 200
        assert res_blocked.json()["gate_decision"] == "BLOCKED_KILL_SWITCH"

        # Manual resume with safety verification statement
        res_resume = requests.post(
            "http://127.0.0.1:8000/api/v1/safety/resume",
            json={
                "reason": "Diagnostic Completed Nominally",
                "acknowledgement": "Verified all test conditions nominal and authorized resumption.",
            },
            headers=auth_headers,
            timeout=5,
        )
        assert res_resume.status_code == 200
        assert res_resume.json()["is_kill_switch_active"] is False
        print("  -> Kill Switch Lifecycle: Activated -> Blocked Proposal -> Manually Resumed with Audit Trail OK")

        # 56. Verify Modules 15 & 16 in System Overview
        print("[61/68] Verifying Modules 15 & 16 in System Overview...")
        sys_res6 = requests.get("http://127.0.0.1:8000/api/v1/system/overview", timeout=5)
        assert sys_res6.status_code == 200
        modules6 = {m["module_number"]: m for m in sys_res6.json()["modules"]}
        assert modules6[15]["status"] == "operational"
        assert modules6[16]["status"] == "operational"
        print(f"  -> Module 15 is OPERATIONAL: '{modules6[15]['status']}' ({modules6[15]['module_name']})")
        print(f"  -> Module 16 is OPERATIONAL: '{modules6[16]['status']}' ({modules6[16]['module_name']})")

        # ---------------------------------------------------------------------
        # PHASE 10: Market Monitoring, Daily Automation & Intelligence Operations
        # ---------------------------------------------------------------------

        # 57. Morning Market Brief Generation & Latest Retrieval
        print("[62/68] Testing Morning Market Brief (POST /operations/morning-brief/generate & GET /latest)...")
        res_mb_gen = requests.post(
            "http://127.0.0.1:8000/api/v1/operations/morning-brief/generate",
            json={"force_refresh": True, "symbols": ["NIFTY 50", "BANK NIFTY"]},
            headers=auth_headers,
            timeout=10,
        )
        assert res_mb_gen.status_code == 200
        mb_data = res_mb_gen.json()
        assert mb_data["report_type"] == "MORNING_BRIEF"
        assert "Morning Brief" in mb_data["headline"]

        res_mb_latest = requests.get("http://127.0.0.1:8000/api/v1/operations/morning-brief/latest", timeout=5)
        assert res_mb_latest.status_code == 200
        print(f"  -> Morning Brief OK: ID={mb_data['report_id']}, Headline='{mb_data['headline'][:60]}...', Prov={mb_data['provenance']}")

        # 58. Intraday Market Monitoring Cycle
        print("[63/68] Testing Intraday Monitoring Cycle (POST /operations/intraday-monitor/cycle)...")
        res_mon = requests.post("http://127.0.0.1:8000/api/v1/operations/intraday-monitor/cycle", headers=auth_headers, timeout=10)
        assert res_mon.status_code == 200
        mon_data = res_mon.json()
        assert "symbols_monitored" in mon_data
        print(f"  -> Intraday Monitor OK: Symbols={mon_data['symbols_monitored']}, Duration={mon_data['last_cycle_duration_ms']:.1f}ms, Freshness={mon_data['data_freshness_status']}")

        # 59. Operational Background Scheduler Jobs Inventory & Trigger
        print("[64/78] Testing Operational Background Scheduler (GET /operations/jobs & POST /trigger)...")
        res_jobs = requests.get("http://127.0.0.1:8000/api/v1/operations/jobs", timeout=5)
        assert res_jobs.status_code == 200
        jobs_list = res_jobs.json()
        assert len(jobs_list) >= 7
        job_ids = [j["job_id"] for j in jobs_list]
        assert "morning_prep_job" in job_ids
        assert "nse_market_alert_scan" in job_ids
        assert "eod_summary_job" in job_ids

        # Trigger on-demand job with operator token
        res_job_trig = requests.post("http://127.0.0.1:8000/api/v1/operations/jobs/morning_prep_job/trigger?force=true", headers=auth_headers, timeout=10)
        assert res_job_trig.status_code == 200
        assert res_job_trig.json()["status"] == "SUCCESS"
        print(f"  -> Operational Jobs OK: Registered={len(jobs_list)} jobs, Trigger morning_prep_job='{res_job_trig.json()['status']}'")

        # 60. Evening EOD Market Summary
        print("[65/68] Testing Evening Market Summary (POST /operations/eod-summary/generate & GET /latest)...")
        res_eod_gen = requests.post(
            "http://127.0.0.1:8000/api/v1/operations/eod-summary/generate",
            json={"force_refresh": True, "symbols": ["NIFTY 50", "BANK NIFTY"]},
            headers=auth_headers,
            timeout=10,
        )
        assert res_eod_gen.status_code == 200
        eod_data = res_eod_gen.json()
        assert eod_data["report_type"] == "EOD_SUMMARY"
        assert "EOD Summary" in eod_data["headline"]
        print(f"  -> EOD Summary OK: ID={eod_data['report_id']}, Headline='{eod_data['headline'][:60]}...', Prov={eod_data['provenance']}")

        # 61. Multi-Horizon Prediction Evaluation
        print("[66/68] Testing Multi-Horizon Prediction Evaluation (POST /operations/prediction-eval/run)...")
        res_pred = requests.post(
            "http://127.0.0.1:8000/api/v1/operations/prediction-eval/run?symbols=NIFTY+50",
            headers=auth_headers,
            timeout=10,
        )
        assert res_pred.status_code == 200
        pred_data = res_pred.json()
        assert "per_symbol_results" in pred_data
        assert pred_data["guardrail_verification"]["insufficient_data_classified_as_incorrect"] is False
        print(f"  -> Prediction Evaluation OK: Evaluated={pred_data['evaluable_observations']}, Insufficient Data={pred_data['insufficient_data_observations']} (Excluded from denominator)")

        # 62. Daily Trading Journal CRUD & Performance Summary
        print("[67/68] Testing Daily Trading Journal (POST /operations/journal, PUT, GET /summary)...")
        journal_payload = {
            "symbol": "NIFTY 50",
            "direction": "LONG",
            "proposed_entry_price": 24500.0,
            "executed_entry_price": 24500.0,
            "stop_loss_price": 24400.0,
            "target_price": 24700.0,
            "quantity": 25,
            "technical_setup_notes": "Live probe diagnostic paper entry",
        }
        res_jrn_create = requests.post("http://127.0.0.1:8000/api/v1/operations/journal", json=journal_payload, headers=auth_headers, timeout=5)
        assert res_jrn_create.status_code == 201
        j_data = res_jrn_create.json()
        assert j_data["is_hypothetical"] is True
        assert j_data["provenance"] == "SIMULATED"
        entry_uid = j_data["entry_id"]

        # Close entry at target
        res_jrn_update = requests.put(
            f"http://127.0.0.1:8000/api/v1/operations/journal/{entry_uid}",
            json={"status": "CLOSED_PAPER", "exit_price": 24700.0, "exit_reason": "TARGET", "lessons_learned": "Target reached nominally"},
            headers=auth_headers,
            timeout=5,
        )
        assert res_jrn_update.status_code == 200
        assert res_jrn_update.json()["realized_pnl"] == 5000.0

        # Query summary
        res_jrn_sum = requests.get("http://127.0.0.1:8000/api/v1/operations/journal/summary", timeout=5)
        assert res_jrn_sum.status_code == 200
        j_sum = res_jrn_sum.json()
        assert j_sum["closed_trades"] >= 1
        assert "HYPOTHETICAL SIMULATED PAPER ASSESSMENTS" in j_sum["disclaimer"]
        print(f"  -> Trading Journal OK: Entry={entry_uid}, Realized PnL=₹{res_jrn_update.json()['realized_pnl']:+,.2f}, Total Closed={j_sum['closed_trades']}, WinRate={j_sum['win_rate_pct']:.1f}%")

        # 63. Operations System Health Audit
        print("[68/78] Testing System Operations Health Audit (GET /operations/system-health)...")
        res_op_health = requests.get("http://127.0.0.1:8000/api/v1/operations/system-health", timeout=5)
        assert res_op_health.status_code == 200
        op_h_data = res_op_health.json()
        assert op_h_data["status"] in ("HEALTHY", "DEGRADED", "CRITICAL")
        assert op_h_data["database"]["status"] == "HEALTHY"
        print(f"  -> Operations Health OK: Status={op_h_data['status']}, Database={op_h_data['database']['status']} ({op_h_data['database']['latency_ms']}ms), Scheduler={op_h_data['scheduler']['is_running']}")

        # =====================================================================
        # PHASE 11: STRATEGY MANAGEMENT, SIMULATED EXECUTION & PAPER TRADING
        # =====================================================================

        # 64. Baseline Strategies Query
        print("[69/78] Testing Paper Trading Baseline Strategies (GET /paper-trading/strategies)...")
        res_strats = requests.get("http://127.0.0.1:8000/api/v1/paper-trading/strategies", timeout=5)
        assert res_strats.status_code == 200
        strats_data = res_strats.json()
        assert len(strats_data) >= 3
        strat_ids = [s["strategy_id"] for s in strats_data]
        assert "MOMENTUM_CPR_BREAKOUT" in strat_ids
        assert "MEAN_REVERSION_WALL_FADE" in strat_ids
        assert "VWAP_TREND_PULLBACK" in strat_ids
        print(f"  -> Strategies OK: {len(strats_data)} strategies cataloged ({', '.join(strat_ids)})")

        # 65. Strategy Detail & Parameters
        print("[70/78] Testing Strategy Detail & Parameters (GET /paper-trading/strategies/MOMENTUM_CPR_BREAKOUT)...")
        res_strat_detail = requests.get("http://127.0.0.1:8000/api/v1/paper-trading/strategies/MOMENTUM_CPR_BREAKOUT", timeout=5)
        assert res_strat_detail.status_code == 200
        strat_cpr = res_strat_detail.json()
        assert strat_cpr["strategy_id"] == "MOMENTUM_CPR_BREAKOUT"
        assert strat_cpr["timeframe"] == "15m"
        assert strat_cpr["parameters"]["stop_loss_value"] == 30.0
        print(f"  -> Strategy Detail OK: Name='{strat_cpr['name']}', Timeframe={strat_cpr['timeframe']}, Bias Threshold={strat_cpr['parameters']['market_bias_threshold']}")

        # 66. Strategy Version Snapshots
        print("[71/78] Testing Strategy Versions Audit History (GET /paper-trading/strategies/MOMENTUM_CPR_BREAKOUT/versions)...")
        res_versions = requests.get("http://127.0.0.1:8000/api/v1/paper-trading/strategies/MOMENTUM_CPR_BREAKOUT/versions", timeout=5)
        assert res_versions.status_code == 200
        v_list = res_versions.json()
        assert len(v_list) >= 1
        assert v_list[0]["version_number"] >= 1
        print(f"  -> Strategy Versions OK: {len(v_list)} immutable versions logged, active_version={v_list[0]['version_number']}")

        # 67. Strategy Signal Engine
        print("[72/78] Testing Strategy Signal Engine (GET /paper-trading/signals)...")
        res_signals = requests.get("http://127.0.0.1:8000/api/v1/paper-trading/signals", timeout=5)
        assert res_signals.status_code == 200
        signals_data = res_signals.json()
        assert isinstance(signals_data, list)
        print(f"  -> Signal Engine OK: {len(signals_data)} persisted strategy signals retrieved")

        # 68. Simulated Order Lifecycle (LIMIT order submit, query, cancel)
        print("[73/78] Testing Simulated Order Lifecycle (POST /paper-trading/orders LIMIT & DELETE cancel)...")
        # Ensure clean state and off-market testing hours are permitted in risk profile
        res_prof_set = requests.put(
            "http://127.0.0.1:8000/api/v1/risk/profile",
            json={
                "permitted_hours_start_utc": "00:00",
                "permitted_hours_end_utc": "23:59",
                "simulated_capital": 50000000.0,
                "max_open_positions": 10,
            },
            headers=auth_headers,
            timeout=5,
        )
        assert res_prof_set.status_code == 200
        res_sq_clean = requests.post("http://127.0.0.1:8000/api/v1/paper-trading/positions/square-off", headers=auth_headers, timeout=5)
        assert res_sq_clean.status_code == 200
        limit_order_payload = {
            "strategy_id": "MOMENTUM_CPR_BREAKOUT",
            "symbol": "NIFTY 50",
            "market_segment": "NSE_EQUITY_INTRADAY",
            "order_type": "LIMIT",
            "direction": "BUY",
            "price": 10000.0,
            "quantity": 25,
        }
        res_limit_order = requests.post(
            "http://127.0.0.1:8000/api/v1/paper-trading/orders",
            json=limit_order_payload,
            headers=auth_headers,
            timeout=5,
        )
        assert res_limit_order.status_code == 201
        limit_ord = res_limit_order.json()
        assert limit_ord["status"] == "OPEN"
        assert limit_ord["is_simulated"] is True
        limit_id = limit_ord["order_id"]

        # Cancel LIMIT order
        res_cancel = requests.delete(
            f"http://127.0.0.1:8000/api/v1/paper-trading/orders/{limit_id}",
            headers=auth_headers,
            timeout=5,
        )
        assert res_cancel.status_code == 200
        cancelled_ord = res_cancel.json()
        assert cancelled_ord["status"] == "CANCELLED"
        print(f"  -> Simulated Order Lifecycle OK: Order={limit_id}, Created OPEN -> CANCELLED via API")

        # 69. Simulated Market Order & Open Position Tracking
        print("[74/81] Testing Market Order Execution & Position Tracking (POST /orders MARKET & GET /positions)...")
        mkt_order_payload = {
            "strategy_id": "MOMENTUM_CPR_BREAKOUT",
            "symbol": "NIFTY 50",
            "market_segment": "NSE_EQUITY_INTRADAY",
            "order_type": "MARKET",
            "direction": "BUY",
            "quantity": 50,
        }
        res_mkt_order = requests.post(
            "http://127.0.0.1:8000/api/v1/paper-trading/orders",
            json=mkt_order_payload,
            headers=auth_headers,
            timeout=5,
        )
        assert res_mkt_order.status_code == 201
        mkt_ord = res_mkt_order.json()
        assert mkt_ord["status"] == "FILLED"
        assert mkt_ord["is_simulated"] is True
        assert mkt_ord["filled_quantity"] == 50
        assert mkt_ord["average_fill_price"] > 0
        assert mkt_ord["costs_incurred"] > 0

        # Query open positions
        res_positions = requests.get("http://127.0.0.1:8000/api/v1/paper-trading/positions", timeout=5)
        assert res_positions.status_code == 200
        positions_list = res_positions.json()
        assert len(positions_list) >= 1
        active_pos = next((p for p in positions_list if p["symbol"] == "NIFTY 50" and p["status"] == "OPEN"), None)
        assert active_pos is not None
        assert active_pos["direction"] == "LONG"
        assert active_pos["quantity"] == 50
        pos_id = active_pos["position_id"]
        print(f"  -> Market Order & Position OK: Order={mkt_ord['order_id']}, Fill Price=₹{mkt_ord['average_fill_price']:.2f}, Costs=₹{mkt_ord['costs_incurred']:.2f}, Position={pos_id}")

        # 70. Partial Position Close (Phase 11.1 Audit)
        print("[75/81] Testing Partial Position Close & Remaining Exposure (POST /positions/{id}/close with exit_quantity)...")
        res_pos_partial = requests.post(
            f"http://127.0.0.1:8000/api/v1/paper-trading/positions/{pos_id}/close",
            json={"exit_reason": "PARTIAL_AUDIT", "exit_quantity": 25},
            headers=auth_headers,
            timeout=5,
        )
        assert res_pos_partial.status_code == 200
        partial_trade = res_pos_partial.json()
        assert partial_trade["quantity"] == 25
        assert partial_trade["exit_reason"] == "PARTIAL_PARTIAL_AUDIT"
        assert partial_trade["cost_model_version"] == "ESTIMATED_NSE_v2"

        # Verify position remains OPEN with remaining 25 units
        res_pos_after = requests.get("http://127.0.0.1:8000/api/v1/paper-trading/positions", timeout=5)
        assert res_pos_after.status_code == 200
        remaining_pos = next((p for p in res_pos_after.json() if p["position_id"] == pos_id), None)
        assert remaining_pos is not None
        assert remaining_pos["status"] == "OPEN"
        assert remaining_pos["quantity"] == 25
        print(f"  -> Partial Close OK: Exited 25 units, Net P&L=₹{partial_trade['net_pnl']:+,.2f}, Remaining Position Quantity={remaining_pos['quantity']}")

        # 71. Final Position Close & Trade History Journal
        print("[76/81] Testing Final Position Close & Trade History (POST /positions/{id}/close & GET /trades)...")
        res_pos_close = requests.post(
            f"http://127.0.0.1:8000/api/v1/paper-trading/positions/{pos_id}/close",
            json={"exit_reason": "MANUAL"},
            headers=auth_headers,
            timeout=5,
        )
        assert res_pos_close.status_code == 200
        closed_trade = res_pos_close.json()
        assert closed_trade["trade_id"].startswith("strd_")
        assert closed_trade["cost_model_version"] == "ESTIMATED_NSE_v2"
        assert closed_trade["is_simulated"] is True
        assert closed_trade["exit_reason"] == "MANUAL"

        # Query trade journal
        res_trades = requests.get("http://127.0.0.1:8000/api/v1/paper-trading/trades", timeout=5)
        assert res_trades.status_code == 200
        trades_list = res_trades.json()
        assert len(trades_list) >= 2
        assert any(t["trade_id"] == closed_trade["trade_id"] for t in trades_list)
        print(f"  -> Position Close & Trade Journal OK: Trade={closed_trade['trade_id']}, Net P&L=₹{closed_trade['net_pnl']:+,.2f}, Exit Reason={closed_trade['exit_reason']}")

        # 72. Freeze Quantity Splitting (Phase 11.1 Audit)
        print("[77/81] Testing Freeze Quantity Splitting (POST /orders with allow_freeze_split=True)...")
        res_freeze_ord = requests.post(
            "http://127.0.0.1:8000/api/v1/paper-trading/orders",
            json={
                "strategy_id": "MOMENTUM_CPR_BREAKOUT",
                "symbol": "NIFTY 50",
                "order_type": "MARKET",
                "direction": "BUY",
                "quantity": 3600,
                "allow_freeze_split": True,
            },
            headers=auth_headers,
            timeout=5,
        )
        assert res_freeze_ord.status_code == 201
        freeze_ord = res_freeze_ord.json()
        assert freeze_ord["status"] == "FILLED"
        assert freeze_ord["filled_quantity"] == 3600
        requests.post("http://127.0.0.1:8000/api/v1/paper-trading/positions/square-off", headers=auth_headers, timeout=5)
        print(f"  -> Freeze Splitting OK: Order={freeze_ord['order_id']}, Quantity={freeze_ord['filled_quantity']} split and filled")

        # 73. Order Expiry at Session Close (Phase 11.1 Audit)
        print("[78/81] Testing Order Expiry at Session Close (POST /orders/expire)...")
        res_exp_ord = requests.post(
            "http://127.0.0.1:8000/api/v1/paper-trading/orders",
            json={
                "symbol": "NIFTY 50",
                "order_type": "LIMIT",
                "direction": "BUY",
                "price": 10000.0,
                "quantity": 25,
            },
            headers=auth_headers,
            timeout=5,
        )
        assert res_exp_ord.status_code == 201
        unfilled_ord = res_exp_ord.json()
        assert unfilled_ord["status"] == "OPEN"

        res_expire = requests.post("http://127.0.0.1:8000/api/v1/paper-trading/orders/expire", headers=auth_headers, timeout=5)
        assert res_expire.status_code == 200
        exp_data = res_expire.json()
        assert exp_data["orders_expired"] >= 1

        res_check_ord = requests.get(f"http://127.0.0.1:8000/api/v1/paper-trading/orders/{unfilled_ord['order_id']}", timeout=5)
        assert res_check_ord.status_code == 200
        assert res_check_ord.json()["status"] == "EXPIRED"
        assert res_check_ord.json()["expired_at"] is not None
        print(f"  -> Order Expiry OK: {exp_data['orders_expired']} orders expired, Order={unfilled_ord['order_id']} Status=EXPIRED")

        # 74. Portfolio Snapshot & Margin Telemetry
        print("[79/81] Testing Portfolio Snapshot & Margin Telemetry (GET /paper-trading/portfolio)...")
        res_port = requests.get("http://127.0.0.1:8000/api/v1/paper-trading/portfolio", timeout=5)
        assert res_port.status_code == 200
        port_data = res_port.json()
        assert port_data["total_capital"] > 0
        assert port_data["available_margin"] >= 0
        assert port_data["is_simulated"] is True
        print(f"  -> Portfolio OK: Capital=₹{port_data['total_capital']:,.2f}, Available Margin=₹{port_data['available_margin']:,.2f}, Realized P&L=₹{port_data['realized_pnl']:+,.2f}")

        # 75. Strategy Performance Analytics & Statistical Sample Size Guardrail
        print("[80/81] Testing Performance Analytics & Sample Size Guardrail (GET /paper-trading/performance/MOMENTUM_CPR_BREAKOUT)...")
        res_perf = requests.get("http://127.0.0.1:8000/api/v1/paper-trading/performance/MOMENTUM_CPR_BREAKOUT", timeout=5)
        assert res_perf.status_code == 200
        perf_data = res_perf.json()
        assert perf_data["strategy_id"] == "MOMENTUM_CPR_BREAKOUT"
        assert isinstance(perf_data["is_sample_sufficient"], bool)
        if not perf_data["is_sample_sufficient"]:
            assert "INSUFFICIENT_SAMPLE" in (perf_data["sample_warning"] or "")
        else:
            assert perf_data["total_trades"] >= 15
        print(f"  -> Performance Analytics OK: Strategy={perf_data['strategy_id']}, Sufficient={perf_data['is_sample_sufficient']}, Sample Guardrail={perf_data['sample_warning']} (Trades={perf_data['total_trades']})")

        # 76. Multi-Strategy Comparison under ESTIMATED_NSE_v2
        print("[81/85] Testing Multi-Strategy Comparison (POST /paper-trading/compare)...")
        res_cmp = requests.post(
            "http://127.0.0.1:8000/api/v1/paper-trading/compare",
            json={"strategy_ids": ["MOMENTUM_CPR_BREAKOUT", "MEAN_REVERSION_WALL_FADE", "VWAP_TREND_PULLBACK"]},
            headers=auth_headers,
            timeout=5,
        )
        assert res_cmp.status_code == 200
        cmp_data = res_cmp.json()
        assert cmp_data["cost_model"] == "ESTIMATED_NSE_v2"
        assert len(cmp_data["strategies"]) == 3
        print(f"  -> Strategy Comparison OK: {len(cmp_data['strategies'])} strategies evaluated under {cmp_data['cost_model']}")

        # 77. Phase 12A Operational Monitoring & Observability Dashboard (14 Dimensions)
        print("[82/85] Testing 14-Dimension Monitoring Dashboard (GET /operations/monitoring-dashboard)...")
        res_dash = requests.get("http://127.0.0.1:8000/api/v1/operations/monitoring-dashboard", timeout=5)
        assert res_dash.status_code == 200
        dash_data = res_dash.json()
        assert dash_data["overall_status"] in ["OPERATIONAL", "DEGRADED", "CRITICAL"]
        assert dash_data["database"]["journal_mode"] == "WAL"
        assert dash_data["database"]["busy_timeout_ms"] == 5000
        assert dash_data["host_disk_usage"]["total_gb"] > 0
        assert dash_data["scheduler"]["registered_jobs_count"] >= 10
        print(f"  -> Monitoring Dashboard OK: Status={dash_data['overall_status']}, WAL Mode={dash_data['database']['journal_mode']}, Disk Free={dash_data['host_disk_usage']['free_gb']} GB, Jobs={dash_data['scheduler']['registered_jobs_count']}")

        # 78. Phase 12A Create Atomic Online Database Backup
        print("[83/85] Testing Atomic Online Database Backup Creation (POST /operations/backup/create)...")
        res_b_create = requests.post(
            "http://127.0.0.1:8000/api/v1/operations/backup/create",
            json={"label": "probe_test"},
            headers=auth_headers,
            timeout=10,
        )
        assert res_b_create.status_code == 200
        b_create_data = res_b_create.json()
        assert b_create_data["status"] == "success"
        assert b_create_data["integrity_check"] == "ok"
        assert len(b_create_data["sha256"]) == 64
        probe_backup_file = b_create_data["backup_filename"]
        print(f"  -> Database Backup OK: File={probe_backup_file}, Size={b_create_data['size_mb']} MB, SHA256={b_create_data['sha256'][:16]}..., Integrity={b_create_data['integrity_check']}")

        # 79. Phase 12A List Database Backups
        print("[84/85] Testing List Database Backups (GET /operations/backup/list)...")
        res_b_list = requests.get("http://127.0.0.1:8000/api/v1/operations/backup/list", timeout=5)
        assert res_b_list.status_code == 200
        backups_inventory = res_b_list.json()
        assert len(backups_inventory) >= 1
        assert any(b["filename"] == probe_backup_file for b in backups_inventory)
        print(f"  -> Backup Inventory OK: {len(backups_inventory)} backups indexed on disk")

        # 80. Phase 12A Verify Backup Integrity
        print("[85/85] Testing Verify Backup Integrity (POST /operations/backup/verify)...")
        res_b_verify = requests.post(
            "http://127.0.0.1:8000/api/v1/operations/backup/verify",
            json={"backup_filename": probe_backup_file},
            timeout=5,
        )
        assert res_b_verify.status_code == 200
        b_verify_data = res_b_verify.json()
        assert b_verify_data["status"] == "verified"
        assert b_verify_data["is_healthy"] is True
        assert b_verify_data["integrity_check"] == "ok"
        print(f"  -> Backup Verification OK: PRAGMA integrity_check={b_verify_data['integrity_check']}, SHA256 match confirmed")

        print("\nAll 85 live probe checkpoints succeeded with 100% pass rate!")
    finally:
        print("Shutting down probe server...")
        proc.terminate()
        proc.wait(timeout=5)
        print("Server shutdown complete.")

if __name__ == "__main__":
    probe()
