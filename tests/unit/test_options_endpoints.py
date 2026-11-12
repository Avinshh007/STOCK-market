"""
Unit and integration tests for Options Analytics REST endpoints.
"""

from fastapi.testclient import TestClient


def test_get_option_chain_endpoint(client: TestClient):
    """Verify GET /api/v1/options/chain."""
    response = client.get("/api/v1/options/chain?underlying_key=NSE_INDEX|Nifty+50")
    assert response.status_code == 200
    data = response.json()
    assert data["underlying_key"] == "NSE_INDEX|Nifty 50"
    assert data["underlying_symbol"] == "NIFTY"
    assert data["is_simulated"] is True
    assert "SIMULATED" in data["label"]
    assert data["atm_strike"] > 0
    assert data["max_pain"] > 0
    assert data["pcr_oi"] > 0
    assert len(data["chain"]) > 0

    row0 = data["chain"][0]
    assert "strike" in row0
    assert "call" in row0
    assert "put" in row0
    assert row0["call"]["ltp"] > 0
    assert row0["put"]["ltp"] > 0


def test_get_option_chain_invalid_underlying(client: TestClient):
    """Verify 404 on unsupported underlying."""
    response = client.get("/api/v1/options/chain?underlying_key=INVALID_KEY")
    assert response.status_code == 404


def test_get_option_chain_invalid_expiry_format(client: TestClient):
    """Verify 400 on invalid expiry date format."""
    response = client.get("/api/v1/options/chain?underlying_key=NSE_INDEX|Nifty+50&expiry=NOT_A_DATE")
    assert response.status_code == 400


def test_get_option_greeks_endpoint(client: TestClient):
    """Verify GET /api/v1/options/greeks."""
    response = client.get("/api/v1/options/greeks?underlying_key=NSE_INDEX|Nifty+50")
    assert response.status_code == 200
    data = response.json()
    assert data["underlying_key"] == "NSE_INDEX|Nifty 50"
    assert data["is_simulated"] is True
    assert len(data["greeks"]) > 0

    first_greek = data["greeks"][0]
    assert "call_delta" in first_greek
    assert "call_gamma" in first_greek
    assert "call_theta" in first_greek
    assert "call_vega" in first_greek
    assert "call_rho" in first_greek


def test_get_pcr_endpoint(client: TestClient):
    """Verify GET /api/v1/options/pcr."""
    response = client.get("/api/v1/options/pcr?underlying_key=NSE_INDEX|Nifty+50")
    assert response.status_code == 200
    data = response.json()
    assert data["underlying_key"] == "NSE_INDEX|Nifty 50"
    assert data["is_simulated"] is True
    assert data["pcr_oi"] > 0
    assert data["pcr_volume"] > 0
    assert "interpretation" in data


def test_get_max_pain_endpoint(client: TestClient):
    """Verify GET /api/v1/options/max-pain."""
    response = client.get("/api/v1/options/max-pain?underlying_key=NSE_INDEX|Nifty+50")
    assert response.status_code == 200
    data = response.json()
    assert data["underlying_key"] == "NSE_INDEX|Nifty 50"
    assert data["is_simulated"] is True
    assert data["max_pain_strike"] > 0
    assert len(data["payout_table"]) > 0
    assert "methodology" in data


def test_get_oi_analysis_endpoint(client: TestClient):
    """Verify GET /api/v1/options/oi-analysis."""
    response = client.get("/api/v1/options/oi-analysis?underlying_key=NSE_INDEX|Nifty+50")
    assert response.status_code == 200
    data = response.json()
    assert data["underlying_key"] == "NSE_INDEX|Nifty 50"
    assert data["is_simulated"] is True
    assert data["call_wall_strike"] > 0
    assert data["put_wall_strike"] > 0
    assert data["oi_concentration_top3_pct"] > 0
    assert len(data["strikes_oi"]) > 0
    assert "buildup_summary" in data


def test_get_iv_analysis_endpoint(client: TestClient):
    """Verify GET /api/v1/options/iv-analysis."""
    response = client.get("/api/v1/options/iv-analysis?underlying_key=NSE_INDEX|Nifty+50")
    assert response.status_code == 200
    data = response.json()
    assert data["underlying_key"] == "NSE_INDEX|Nifty 50"
    assert data["is_simulated"] is True
    assert data["atm_iv"] > 0
    assert len(data["skew_curve"]) > 0


def test_get_expiry_analysis_endpoint(client: TestClient):
    """Verify GET /api/v1/options/expiry-analysis."""
    response = client.get("/api/v1/options/expiry-analysis?underlying_key=NSE_INDEX|Nifty+50")
    assert response.status_code == 200
    data = response.json()
    assert data["underlying_key"] == "NSE_INDEX|Nifty 50"
    assert data["is_simulated"] is True
    assert len(data["expiries"]) >= 3


def test_options_simulation_lifecycle(client: TestClient):
    """Verify POST /api/v1/options/simulation/start and /stop."""
    # Start
    start_res = client.post("/api/v1/options/simulation/start")
    assert start_res.status_code == 200
    assert start_res.json()["is_simulating"] is True

    # Stop
    stop_res = client.post("/api/v1/options/simulation/stop")
    assert stop_res.status_code == 200
    assert stop_res.json()["is_simulating"] is False


def test_options_greeks_exercise_style_and_settlement(client: TestClient):
    """Verify European exercise style and settlement type in Greeks endpoint."""
    res_nifty = client.get("/api/v1/options/greeks?underlying_key=NSE_INDEX|Nifty+50")
    assert res_nifty.status_code == 200
    data_nifty = res_nifty.json()
    assert data_nifty["exercise_style"] == "European (CE/PE)"
    assert data_nifty["settlement_type"] == "CASH_SETTLED"

    res_rel = client.get("/api/v1/options/greeks?underlying_key=NSE_EQ|INE002A01018")
    assert res_rel.status_code == 200
    data_rel = res_rel.json()
    assert data_rel["exercise_style"] == "European (CE/PE)"
    assert data_rel["settlement_type"] == "PHYSICAL_DELIVERY"


def test_pcr_configurable_thresholds_endpoint(client: TestClient):
    """Verify configurable PCR thresholds and heuristic labels."""
    res = client.get("/api/v1/options/pcr?underlying_key=NSE_INDEX|Nifty+50&oversold_threshold=1.25&overbought_threshold=0.75")
    assert res.status_code == 200
    data = res.json()
    assert data["oversold_threshold"] == 1.25
    assert data["overbought_threshold"] == 0.75
    assert "HEURISTIC" in data["nature_of_signal"]


def test_expiry_analysis_tuesday_convention(client: TestClient):
    """Verify NSE Tuesday calendar convention in expiry analysis."""
    res = client.get("/api/v1/options/expiry-analysis?underlying_key=NSE_INDEX|Nifty+50")
    assert res.status_code == 200
    data = res.json()
    assert data["calendar_convention"] == "NSE_TUESDAY_EXPIRY_WITH_HOLIDAY_ADJUSTMENT"
    assert len(data["expiries"]) >= 3


def test_options_updates_module_status(client: TestClient):
    """Verify options queries set Module 6 status to operational."""
    client.get("/api/v1/options/chain?underlying_key=NSE_INDEX|Nifty+50")

    res = client.get("/api/v1/system/overview")
    assert res.status_code == 200
    data = res.json()
    modules = {m["module_number"]: m for m in data["modules"]}
    assert modules[6]["status"] == "operational"  # Options analytics
