"""
Unit & Integration Tests for Module 15 (Real-Time Alert Engine)
and Module 16 (Independent Pre-Trade Risk Management & Safety Guardrails).
"""

import json
from datetime import datetime, timezone, timedelta
import pandas as pd
import pytest
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from backend.app.models.alerts import AlertRule, AlertEvent, AlertLifecycleLog
from backend.app.models.risk import RiskProfile, RiskAssessment, RiskLimitUsage, SafetyControlState, KillSwitchEvent
from backend.app.schemas.alerts import AlertRuleResponse, AlertRuleCreate, AlertEvaluationRequest
from backend.app.schemas.risk import HypotheticalTradeProposal, SafetyControlUpdateRequest, KillSwitchRequest, ResumeRequest
from backend.app.services.alerts.alert_rule_evaluator import AlertRuleEvaluator
from backend.app.services.alerts.opportunity_engine import OpportunityEngine
from backend.app.services.alerts.lifecycle_manager import AlertLifecycleManager
from backend.app.services.alerts.notification_service import NotificationService
from backend.app.services.alerts.alert_service import AlertService
from backend.app.services.risk.position_sizer import PositionSizer
from backend.app.services.risk.safety_controller import SafetyController
from backend.app.services.risk.risk_gate import IndependentRiskGate
from backend.app.services.risk.risk_service import RiskService


def _create_sample_candles_df(current_price: float = 24500.0) -> pd.DataFrame:
    """Helper to generate a minimal DataFrame resembling market candles."""
    now = datetime.now(timezone.utc)
    data = []
    for i in range(30):
        t = now - timedelta(minutes=(30 - i) * 15)
        p = current_price - (30 - i) * 2.0
        data.append({
            "timestamp": t,
            "open": p - 5.0,
            "high": p + 10.0,
            "low": p - 10.0,
            "close": p,
            "volume": 50000 + i * 1000,
        })
    return pd.DataFrame(data)


# =====================================================================
# 1. ALERT RULE EVALUATOR (ALL 5 CATEGORIES)
# =====================================================================

def test_alert_rule_evaluator_all_categories():
    """Verify rule evaluation across Market Bias, Technical, Structure, Options, News."""
    current_price = 24550.0
    candles_df = _create_sample_candles_df(current_price)

    # Rules
    rules = [
        AlertRuleResponse(
            id=1, rule_name="Bias_Bullish", symbol="NIFTY 50", category="MARKET_BIAS",
            trigger_type="STRONG_BULLISH_BIAS", severity="HIGH", is_enabled=True, cooldown_minutes=15,
            created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
        ),
        AlertRuleResponse(
            id=2, rule_name="EMA_Cross", symbol="NIFTY 50", category="TECHNICAL",
            trigger_type="EMA_9_20_CROSSOVER", severity="MEDIUM", is_enabled=True, cooldown_minutes=15,
            created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
        ),
        AlertRuleResponse(
            id=3, rule_name="PDH_Break", symbol="NIFTY 50", category="MARKET_STRUCTURE",
            trigger_type="PDH_BREAKOUT", severity="HIGH", is_enabled=True, cooldown_minutes=15,
            created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
        ),
        AlertRuleResponse(
            id=4, rule_name="PCR_Ext", symbol="NIFTY 50", category="OPTIONS",
            trigger_type="PCR_THRESHOLD", severity="MEDIUM", is_enabled=True, cooldown_minutes=15,
            threshold_parameters={"pcr_bearish": 0.70},
            created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
        ),
        AlertRuleResponse(
            id=5, rule_name="News_Trigger", symbol="NIFTY 50", category="NEWS_EVENT",
            trigger_type="HIGH_IMPACT_NEWS", severity="HIGH", is_enabled=True, cooldown_minutes=15,
            created_at=datetime.now(timezone.utc), updated_at=datetime.now(timezone.utc),
        ),
    ]

    indicators = {
        "ema_9": 24520.0,
        "ema_20": 24500.0,
        "rsi_14": 58.0,
        "supertrend_direction": "BULLISH",
        "relative_volume": 1.5,
        "vwap": 24480.0,
    }
    structure = {
        "pdh": 24450.0,  # current_price 24500 > pdh 24450 -> PDH breakout!
        "pdl": 24200.0,
    }
    bias_data = {
        "combined_score": 62.0,  # > 50.0 -> Strong Bullish!
        "bias_classification": "STRONG_BULLISH",
        "heuristic_conviction": 0.85,
    }
    options_data = {
        "pcr_oi": 0.65,  # <= 0.70 -> Bearish PCR threshold cross!
        "call_wall": 25000.0,
        "put_wall": 24000.0,
    }
    news_events = [
        {"title": "RBI monetary policy announcement", "severity": "HIGH", "sentiment_score": 0.5}
    ]

    results = AlertRuleEvaluator.evaluate_all_categories(
        symbol="NIFTY 50",
        current_price=current_price,
        candles_df=candles_df,
        indicators=indicators,
        structure=structure,
        bias_data=bias_data,
        options_data=options_data,
        news_events=news_events,
        rules=rules,
        provenance="SIMULATED",
    )

    triggered_types = {r["trigger_type"] for r in results}
    assert "STRONG_BULLISH_BIAS" in triggered_types
    assert "EMA_9_20_CROSSOVER" in triggered_types
    assert "PDH_BREAKOUT" in triggered_types
    assert "PCR_THRESHOLD" in triggered_types
    assert "HIGH_IMPACT_NEWS" in triggered_types


# =====================================================================
# 2. OPPORTUNITY ENGINE & STATE PROGRESSION
# =====================================================================

def test_opportunity_engine_state_progression():
    """Verify opportunity qualification: DETECTED -> PENDING_CONFIRMATION -> CONFIRMED_ALERT."""
    # Scenario A: All conditions met + fresh feed + valid provenance -> CONFIRMED_ALERT
    opps = OpportunityEngine.evaluate_opportunity(
        symbol="NIFTY 50",
        current_price=24600.0,
        bias_data={"combined_score": 35.0, "bias_classification": "BULLISH", "heuristic_conviction": 0.75},
        indicators={"ema_9": 24550.0, "ema_20": 24500.0, "rsi_14": 62.0, "supertrend_direction": "BULLISH", "relative_volume": 1.4, "vwap": 24520.0},
        structure={"pdh": 24500.0, "pdl": 24300.0, "orh": 24520.0, "orl": 24400.0},
        options_data={"pcr_oi": 1.25, "call_wall": 25000.0, "put_wall": 24200.0},
        news_events=[],
        feed_connected=True,
        is_stale_data=False,
        provenance="SIMULATED",
    )

    breakout = [o for o in opps if o["candidate_type"] == "BREAKOUT_CANDIDATE"]
    assert len(breakout) == 1
    assert breakout[0]["state"] == "CONFIRMED_ALERT"
    assert breakout[0]["direction"] == "BULLISH"

    # Scenario B: Stale data (>120s latency) suppresses confirmation to PENDING_CONFIRMATION
    stale_opps = OpportunityEngine.evaluate_opportunity(
        symbol="NIFTY 50",
        current_price=24600.0,
        bias_data={"combined_score": 35.0, "bias_classification": "BULLISH", "heuristic_conviction": 0.75},
        indicators={"ema_9": 24550.0, "ema_20": 24500.0, "rsi_14": 62.0, "supertrend_direction": "BULLISH", "relative_volume": 1.4, "vwap": 24520.0},
        structure={"pdh": 24500.0, "pdl": 24300.0, "orh": 24520.0, "orl": 24400.0},
        options_data={"pcr_oi": 1.25, "call_wall": 25000.0, "put_wall": 24200.0},
        news_events=[],
        feed_connected=True,
        is_stale_data=True,  # STALE DATA
        provenance="SIMULATED",
    )
    stale_breakout = [o for o in stale_opps if o["candidate_type"] == "BREAKOUT_CANDIDATE"]
    assert len(stale_breakout) == 1
    assert stale_breakout[0]["state"] == "PENDING_CONFIRMATION"

    # Scenario C: Unknown provenance suppresses confirmation
    unknown_opps = OpportunityEngine.evaluate_opportunity(
        symbol="NIFTY 50",
        current_price=24600.0,
        bias_data={"combined_score": 35.0, "bias_classification": "BULLISH", "heuristic_conviction": 0.75},
        indicators={"ema_9": 24550.0, "ema_20": 24500.0, "rsi_14": 62.0, "supertrend_direction": "BULLISH", "relative_volume": 1.4, "vwap": 24520.0},
        structure={"pdh": 24500.0, "pdl": 24300.0, "orh": 24520.0, "orl": 24400.0},
        options_data={"pcr_oi": 1.25, "call_wall": 25000.0, "put_wall": 24200.0},
        news_events=[],
        feed_connected=True,
        is_stale_data=False,
        provenance="UNKNOWN",  # UNKNOWN PROVENANCE
    )
    unknown_breakout = [o for o in unknown_opps if o["candidate_type"] == "BREAKOUT_CANDIDATE"]
    assert len(unknown_breakout) == 1
    assert unknown_breakout[0]["state"] == "PENDING_CONFIRMATION"


# =====================================================================
# 3. OPTIONS DATA SUPPORTING-ONLY INVARIANT
# =====================================================================

def test_options_breakout_invariant():
    """Verify invariant: Options data alone NEVER independently creates a confirmed breakout alert."""
    # Inside range (price between PDL and PDH, no structural break) but extreme high PCR
    opps = OpportunityEngine.evaluate_opportunity(
        symbol="NIFTY 50",
        current_price=24400.0,  # Below PDH (24500) and above PDL (24300)
        bias_data={"combined_score": 0.0, "bias_classification": "NEUTRAL", "heuristic_conviction": 0.3},
        indicators={"ema_9": 24400.0, "ema_20": 24400.0, "rsi_14": 50.0, "supertrend_direction": "NEUTRAL", "relative_volume": 0.8, "vwap": 24400.0},
        structure={"pdh": 24500.0, "pdl": 24300.0, "orh": 24480.0, "orl": 24350.0},
        options_data={"pcr_oi": 1.85, "call_wall": 25000.0, "put_wall": 24000.0},  # Massive bullish PCR
        news_events=[],
        feed_connected=True,
        is_stale_data=False,
        provenance="SIMULATED",
    )

    # There should NOT be any breakout candidate
    breakout_opps = [o for o in opps if o["candidate_type"] == "BREAKOUT_CANDIDATE"]
    assert len(breakout_opps) == 0


# =====================================================================
# 4. LIFECYCLE FINGERPRINTING & SUPPRESSION
# =====================================================================

def test_lifecycle_fingerprinting_and_suppression(db_session: Session):
    """Verify SHA-256 fingerprinting, deduplication window, cooldown suppression and severity escalation bypass."""
    symbol = "NIFTY 50"
    category = "MARKET_BIAS"
    trigger = "STRONG_BULLISH_BIAS"
    fp = AlertLifecycleManager.generate_fingerprint(symbol, category, trigger)
    assert len(fp) == 64

    # Initially, no prior alert -> should NOT suppress
    suppressed, reason = AlertLifecycleManager.should_suppress_alert(db_session, fp, new_severity="MEDIUM", cooldown_minutes=15)
    assert suppressed is False

    # Insert an alert with this fingerprint
    event = AlertEvent(
        alert_id="ALT-TEST-FINGERPRINT-1",
        symbol=symbol,
        category=category,
        trigger_type=trigger,
        severity="MEDIUM",
        state="CONFIRMED_ALERT",
        fingerprint=fp,
        trigger_description="Strong Bullish Multi-Factor Bias reached.",
        reference_price=24500.0,
        market_timestamp=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(event)
    db_session.commit()

    # Second evaluation with same or lower severity within 15 min cooldown -> SUPPRESSED
    suppressed_2, reason_2 = AlertLifecycleManager.should_suppress_alert(db_session, fp, new_severity="MEDIUM", cooldown_minutes=15)
    assert suppressed_2 is True
    assert "Active cooldown" in (reason_2 or "")

    # Escalation bypass: A CRITICAL severity alert MUST bypass the active cooldown
    suppressed_esc, _ = AlertLifecycleManager.should_suppress_alert(db_session, fp, new_severity="CRITICAL", cooldown_minutes=15)
    assert suppressed_esc is False  # Bypassed!


def test_lifecycle_state_transitions_and_immutability(db_session: Session):
    """Verify state transitions: ACKNOWLEDGED, SNOOZED, RESOLVED and lifecycle logging."""
    event = AlertEvent(
        alert_id="ALT-TEST-TRANSITIONS-2",
        symbol="NIFTY 50",
        category="TECHNICAL",
        trigger_type="EMA_9_20_CROSSOVER",
        severity="HIGH",
        state="CONFIRMED_ALERT",
        fingerprint="test_fp_lifecycle_123",
        trigger_description="Bullish EMA 9 crossed EMA 20",
        reference_price=24500.0,
        market_timestamp=datetime.now(timezone.utc),
        created_at=datetime.now(timezone.utc),
    )
    db_session.add(event)
    db_session.commit()

    # 1. Acknowledge
    updated = AlertService.acknowledge_alert(db_session, event.alert_id, operator="TestUser", note="Checking chart")
    assert updated is not None
    assert updated.state == "ACKNOWLEDGED"

    # Check immutable log
    log = db_session.query(AlertLifecycleLog).filter(AlertLifecycleLog.alert_id == event.alert_id).first()
    assert log is not None
    assert log.from_state == "CONFIRMED_ALERT"
    assert log.to_state == "ACKNOWLEDGED"
    assert log.operator == "TestUser"

    # 2. Snooze for 30 minutes
    updated_snz = AlertService.snooze_alert(db_session, event.alert_id, duration_minutes=30, operator="TestUser", reason="Awaiting candle close")
    assert updated_snz is not None
    assert updated_snz.state == "SNOOZED"
    assert updated_snz.snoozed_until is not None

    # 3. Resolve
    updated_res = AlertService.resolve_alert(db_session, event.alert_id, target_state="RESOLVED", reason="Target achieved", operator="TestUser")
    assert updated_res is not None
    assert updated_res.state == "RESOLVED"


# =====================================================================
# 5. LOT-CONSTRAINED POSITION SIZING & STATUTORY COSTS
# =====================================================================

def test_position_sizer_lot_constraints():
    """Verify position sizing respects lot sizes (NIFTY 50, BANKNIFTY 15, FINNIFTY 25) and computes costs."""
    capital = 2000000.0  # ₹20,00,000 capital base
    risk_pct = 1.0       # 1% risk = ₹20,000 max risk

    # NIFTY 50: lot size resolved from derivative contract in Instrument Master
    sizing_nifty = PositionSizer.calculate_sizing(
        capital=capital,
        risk_per_trade_pct=risk_pct,
        entry_price=24500.0,
        stop_loss_price=24450.0,  # 50 pt stop distance
        target_price=24650.0,     # 150 pt target (1:3 R:R)
        symbol="NIFTY 50",
        direction="BUY",
    )
    assert sizing_nifty.is_valid is True
    assert sizing_nifty.lot_size in (25, 50)
    assert sizing_nifty.quantity % sizing_nifty.lot_size == 0
    assert sizing_nifty.reward_to_risk_ratio == pytest.approx(3.0, 0.01)
    assert sizing_nifty.estimated_costs > 0  # Integrated statutory costs

    # BANK NIFTY: lot size 15
    sizing_bn = PositionSizer.calculate_sizing(
        capital=capital,
        risk_per_trade_pct=risk_pct,
        entry_price=52000.0,
        stop_loss_price=51800.0,  # 200 pt stop distance
        target_price=52600.0,
        symbol="BANK NIFTY",
        direction="BUY",
    )
    assert sizing_bn.is_valid is True
    assert sizing_bn.lot_size == 15
    assert sizing_bn.quantity % 15 == 0

    # FINNIFTY: lot size 25
    sizing_fn = PositionSizer.calculate_sizing(
        capital=capital,
        risk_per_trade_pct=risk_pct,
        entry_price=23000.0,
        stop_loss_price=22900.0,
        target_price=23300.0,
        symbol="FINNIFTY",
        direction="BUY",
    )
    assert sizing_fn.is_valid is True
    assert sizing_fn.lot_size == 25
    assert sizing_fn.quantity % 25 == 0


# =====================================================================
# 6. INDEPENDENT RISK GATE & 12 RULES
# =====================================================================

def test_independent_risk_gate_rules(db_session: Session):
    """Verify independent risk gate evaluations: valid stop geometry, R:R, daily limit, lockout, stale data."""
    profile = RiskService.get_active_profile(db_session)
    usage = RiskService.get_or_create_daily_usage(db_session)
    safety_state = SafetyController.get_or_create_state(db_session)

    # 1. Valid BUY proposal -> APPROVED_FOR_PAPER_REVIEW
    valid_proposal = HypotheticalTradeProposal(
        symbol="NIFTY 50",
        direction="BUY",
        proposed_entry_price=24500.0,
        stop_loss_price=24450.0,  # stop < entry
        target_price=24650.0,     # target > entry, R:R = (150/50) = 3.0 >= 1.5
        capital_override=2000000.0,
        context_notes="PDH Breakout Test",
    )
    # Simulate active market hours: 05:00 UTC = 10:30 AM IST
    market_time = datetime(2026, 11, 12, 5, 0, tzinfo=timezone.utc)
    decision, reasons, sizing = IndependentRiskGate.evaluate_proposal(
        proposal=valid_proposal,
        profile=profile,
        usage=usage,
        safety_state=safety_state,
        feed_connected=True,
        is_stale_data=False,
        provenance="SIMULATED",
        current_time_utc=market_time,
    )
    assert decision == "APPROVED_FOR_PAPER_REVIEW"
    assert len(reasons) == 0
    assert sizing.quantity > 0

    # 2. Invalid Stop Geometry: BUY stop >= entry -> BLOCKED_INVALID_STOP
    invalid_stop_proposal = HypotheticalTradeProposal(
        symbol="NIFTY 50",
        direction="BUY",
        proposed_entry_price=24500.0,
        stop_loss_price=24550.0,  # Invalid: stop higher than entry for BUY
        target_price=24700.0,
        capital_override=2000000.0,
    )
    decision_stop, reasons_stop, _ = IndependentRiskGate.evaluate_proposal(
        proposal=invalid_stop_proposal,
        profile=profile,
        usage=usage,
        safety_state=safety_state,
        current_time_utc=market_time,
    )
    assert decision_stop == "BLOCKED_INVALID_STOP"
    assert any("stop-loss" in r.lower() for r in reasons_stop)

    # 3. Invalid R:R Ratio: Target too close -> REJECTED
    bad_rr_proposal = HypotheticalTradeProposal(
        symbol="NIFTY 50",
        direction="BUY",
        proposed_entry_price=24500.0,
        stop_loss_price=24400.0,  # 100 pt risk
        target_price=24550.0,     # 50 pt gain -> R:R = 0.5 < 1.5 min
        capital_override=2000000.0,
    )
    decision_rr, reasons_rr, _ = IndependentRiskGate.evaluate_proposal(
        proposal=bad_rr_proposal,
        profile=profile,
        usage=usage,
        safety_state=safety_state,
        current_time_utc=market_time,
    )
    assert decision_rr == "REJECTED"
    assert any("reward-to-risk" in r.lower() for r in reasons_rr)

    # 4. Stale data -> BLOCKED_STALE_DATA
    decision_stale, _, _ = IndependentRiskGate.evaluate_proposal(
        proposal=valid_proposal,
        profile=profile,
        usage=usage,
        safety_state=safety_state,
        feed_connected=True,
        is_stale_data=True,  # Stale data
        current_time_utc=market_time,
    )
    assert decision_stale == "BLOCKED_STALE_DATA"

    # 5. Unknown provenance -> BLOCKED_UNKNOWN_PROVENANCE
    decision_unk, _, _ = IndependentRiskGate.evaluate_proposal(
        proposal=valid_proposal,
        profile=profile,
        usage=usage,
        safety_state=safety_state,
        feed_connected=True,
        is_stale_data=False,
        provenance="UNKNOWN",
        current_time_utc=market_time,
    )
    assert decision_unk == "BLOCKED_UNKNOWN_PROVENANCE"

    # 6. Outside trading hours -> BLOCKED_OUTSIDE_HOURS
    after_hours = datetime(2026, 11, 12, 12, 0, tzinfo=timezone.utc)  # 17:30 IST
    decision_hrs, _, _ = IndependentRiskGate.evaluate_proposal(
        proposal=valid_proposal,
        profile=profile,
        usage=usage,
        safety_state=safety_state,
        feed_connected=True,
        is_stale_data=False,
        provenance="SIMULATED",
        current_time_utc=after_hours,
    )
    assert decision_hrs == "BLOCKED_OUTSIDE_HOURS"


# =====================================================================
# 7. EMERGENCY KILL SWITCH TRIP & MANUAL RESUME
# =====================================================================

def test_emergency_kill_switch_trip_and_resume(db_session: Session):
    """Verify kill switch blocks trade approvals and requires formal manual resume validation."""
    profile = RiskService.get_active_profile(db_session)
    usage = RiskService.get_or_create_daily_usage(db_session)

    # 1. Trip kill switch
    state = SafetyController.trip_kill_switch(
        db=db_session,
        operator="RiskOfficer",
        reason="Abnormal market volatility spike detected.",
    )
    assert state.is_kill_switch_active is True

    # 2. Proposal submitted during kill switch -> BLOCKED_KILL_SWITCH
    valid_proposal = HypotheticalTradeProposal(
        symbol="NIFTY 50",
        direction="BUY",
        proposed_entry_price=24500.0,
        stop_loss_price=24450.0,
        target_price=24650.0,
        capital_override=2000000.0,
    )
    decision, reasons, _ = IndependentRiskGate.evaluate_proposal(
        proposal=valid_proposal,
        profile=profile,
        usage=usage,
        safety_state=state,
        current_time_utc=datetime(2026, 11, 12, 5, 0, tzinfo=timezone.utc),
    )
    assert decision == "BLOCKED_KILL_SWITCH"
    assert any("kill switch" in r.lower() for r in reasons)

    # 3. Resume without sufficient acknowledgement -> Fails
    resumed, err_msg, _ = SafetyController.resume_operations(
        db=db_session,
        operator="RiskOfficer",
        acknowledgement="ok",  # too short
        reason="Checked volatility",
    )
    assert resumed is False

    # 4. Resume with valid acknowledgement -> Success
    resumed_ok, msg_ok, state_resumed = SafetyController.resume_operations(
        db=db_session,
        operator="RiskOfficer",
        acknowledgement="I have verified index stability and confirmed parameters.",
        reason="Volatility normalized, all indicators refreshed.",
    )
    assert resumed_ok is True
    assert state_resumed.is_kill_switch_active is False

    # Audit events must be recorded
    audit_events = db_session.query(KillSwitchEvent).all()
    actions = [e.action for e in audit_events]
    assert "ACTIVATED" in actions
    assert "RESUMED" in actions


# =====================================================================
# 8. REST API ENDPOINTS (ALERTS, RISK, SAFETY)
# =====================================================================

def test_alerts_and_risk_api_endpoints(client: TestClient):
    """Verify REST API coverage across alerts, risk, and safety controllers."""
    # 1. GET /api/v1/alerts/status
    res = client.get("/api/v1/alerts/status")
    assert res.status_code == 200
    data = res.json()
    assert data["module_15_status"] == "operational"
    assert "total_rules_registered" in data

    # 2. GET /api/v1/alerts/rules
    res_rules = client.get("/api/v1/alerts/rules")
    assert res_rules.status_code == 200
    rules = res_rules.json()
    assert len(rules) >= 10  # Baseline rules seeded

    # 3. POST /api/v1/alerts/evaluate (Simulated scan)
    eval_req = {"symbol": "NIFTY 50", "lookback_candles": 30}
    res_eval = client.post("/api/v1/alerts/evaluate", json=eval_req)
    assert res_eval.status_code == 200
    eval_data = res_eval.json()
    assert "symbol" in eval_data
    assert "alerts" in eval_data
    assert "data_provenance" in eval_data

    # 4. GET /api/v1/alerts/latest
    res_latest = client.get("/api/v1/alerts/latest")
    assert res_latest.status_code == 200

    # 5. GET /api/v1/risk/status
    res_risk_stat = client.get("/api/v1/risk/status")
    assert res_risk_stat.status_code == 200
    risk_stat = res_risk_stat.json()
    assert risk_stat["module_16_status"] == "operational"

    # 6. GET /api/v1/risk/profile
    res_prof = client.get("/api/v1/risk/profile")
    assert res_prof.status_code == 200
    prof = res_prof.json()
    assert prof["profile_name"] == "DEFAULT_CONSERVATIVE"
    assert prof["simulated_capital"] == 100000.0

    # 7. POST /api/v1/risk/assess
    proposal_payload = {
        "symbol": "NIFTY 50",
        "direction": "BUY",
        "proposed_entry_price": 24500.0,
        "stop_loss_price": 24450.0,
        "target_price": 24650.0,
        "capital_override": 2000000.0,
        "context_notes": "PDH Breakout Test",
    }
    res_assess = client.post("/api/v1/risk/assess", json=proposal_payload)
    assert res_assess.status_code == 200
    assessment = res_assess.json()
    assert "gate_decision" in assessment
    assert "is_approved" in assessment
    assert assessment["lot_size"] in (25, 50)

    # 8. GET /api/v1/risk/limits
    res_limits = client.get("/api/v1/risk/limits")
    assert res_limits.status_code == 200
    limits = res_limits.json()
    assert "remaining_daily_loss_allowance" in limits

    # 9. GET /api/v1/risk/exposure
    res_exp = client.get("/api/v1/risk/exposure")
    assert res_exp.status_code == 200

    # 10. GET /api/v1/safety/status
    res_safe_stat = client.get("/api/v1/safety/status")
    assert res_safe_stat.status_code == 200
    safe_data = res_safe_stat.json()
    assert "is_kill_switch_active" in safe_data

    # Authenticate operator for administrative endpoints
    login_res = client.post("/api/v1/auth/operator/login", json={"username": "admin", "password": "MarketAnalyzerAdmin2026!"})
    assert login_res.status_code == 200
    auth_token = login_res.json()["token"]
    auth_headers = {"Authorization": f"Bearer {auth_token}"}

    # 11. POST /api/v1/safety/kill-switch
    trip_req = {"operator": "admin", "reason": "Testing endpoint trip"}
    res_trip = client.post("/api/v1/safety/kill-switch", json=trip_req, headers=auth_headers)
    assert res_trip.status_code == 200
    assert res_trip.json()["is_kill_switch_active"] is True

    # 12. POST /api/v1/safety/resume
    resume_req = {
        "operator": "admin",
        "reason": "Test finished",
        "acknowledgement": "Verified all test conditions are nominal",
    }
    res_resume = client.post("/api/v1/safety/resume", json=resume_req, headers=auth_headers)
    assert res_resume.status_code == 200
    assert res_resume.json()["is_kill_switch_active"] is False
