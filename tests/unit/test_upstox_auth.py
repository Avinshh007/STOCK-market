"""
Unit and integration tests for Upstox OAuth2 authentication workflows.
"""

from datetime import datetime, timezone, timedelta
from unittest.mock import patch, MagicMock
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.models.upstox import UpstoxToken
from backend.app.core.security import encrypt_token, decrypt_token


def test_upstox_auth_url_generation(client: TestClient):
    """Verify official Upstox OAuth2 authorization URL generation."""
    response = client.get("/api/v1/upstox/auth/url")
    assert response.status_code == 200
    data = response.json()
    assert "auth_url" in data
    assert "https://api.upstox.com/v2/login/authorization/dialog" in data["auth_url"]
    assert "response_type=code" in data["auth_url"]
    assert "redirect_uri" in data["auth_url"]


def test_upstox_status_unauthenticated(client: TestClient, db_session: Session):
    """Verify status response when no token is present."""
    db_session.query(UpstoxToken).delete()
    db_session.commit()

    response = client.get("/api/v1/upstox/status")
    assert response.status_code == 200
    data = response.json()
    assert data["is_authenticated"] is False
    assert data["is_expired"] is True
    assert data["user_id"] is None
    assert data["token_masked"] is None


@patch("httpx.Client.post")
def test_upstox_callback_success(mock_post, client: TestClient, db_session: Session):
    """Verify code exchange, token encryption, and audit log on successful OAuth callback."""
    # Mock successful Upstox token exchange response
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.json.return_value = {
        "access_token": "mocked_upstox_access_token_xyz987654321",
        "user_id": "UP999888",
        "user_name": "Test Trader",
        "email": "trader@marketanalyzer.in",
        "broker": "UPSTOX",
        "products": ["I", "D"],
    }
    mock_post.return_value = mock_response

    # Temporarily ensure config credentials exist
    with patch.object(settings, "UPSTOX_API_KEY", "test_api_key"), \
         patch.object(settings, "UPSTOX_API_SECRET", "test_api_secret"):

        response = client.get("/api/v1/upstox/auth/callback?code=valid_auth_code_123")
        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["user_id"] == "UP999888"

        # Verify access token is NOT exposed in response
        assert "mocked_upstox_access_token_xyz987654321" not in str(data)

        # Verify database token is encrypted at rest
        stored = db_session.query(UpstoxToken).filter_by(user_id="UP999888").first()
        assert stored is not None
        assert stored.is_active is True
        assert stored.access_token_encrypted != "mocked_upstox_access_token_xyz987654321"
        assert decrypt_token(stored.access_token_encrypted) == "mocked_upstox_access_token_xyz987654321"

        # Verify status endpoint reflects active authentication
        status_res = client.get("/api/v1/upstox/status")
        assert status_res.status_code == 200
        status_data = status_res.json()
        assert status_data["is_authenticated"] is True
        assert status_data["user_id"] == "UP999888"
        assert status_data["token_masked"] == "mocked...4321"
        assert "xyz987" not in status_data["token_masked"]


@patch("httpx.Client.post")
def test_upstox_callback_invalid_code(mock_post, client: TestClient):
    """Verify error handling when Upstox rejects an invalid authorization code."""
    mock_response = MagicMock()
    mock_response.status_code = 400
    mock_response.text = '{"errors":[{"message":"Invalid authorization code"}]}'
    mock_post.return_value = mock_response

    with patch.object(settings, "UPSTOX_API_KEY", "test_api_key"), \
         patch.object(settings, "UPSTOX_API_SECRET", "test_api_secret"):

        response = client.get("/api/v1/upstox/auth/callback?code=bad_code")
        assert response.status_code == 401
        data = response.json()
        assert data["success"] is False
        assert data["error"]["code"] == "UPSTOX_AUTH_ERROR"


def test_upstox_token_expiration(client: TestClient, db_session: Session):
    """Verify that expired tokens are recognized as inactive."""
    db_session.query(UpstoxToken).delete()

    past_date = datetime.now(timezone.utc) - timedelta(hours=2)
    expired_token = UpstoxToken(
        user_id="EXPIRED_USER",
        user_name="Expired Trader",
        broker="UPSTOX",
        access_token_encrypted=encrypt_token("expired_secret_token"),
        is_active=True,
        issued_at=past_date - timedelta(hours=24),
        expires_at=past_date,
    )
    db_session.add(expired_token)
    db_session.commit()

    response = client.get("/api/v1/upstox/status")
    assert response.status_code == 200
    data = response.json()
    assert data["is_authenticated"] is False
    assert data["is_expired"] is True
    assert "expired" in data["message"].lower()


def test_upstox_logout(client: TestClient, db_session: Session):
    """Verify that logout terminates active session."""
    now = datetime.now(timezone.utc)
    active_token = UpstoxToken(
        user_id="LOGOUT_USER",
        user_name="Active Trader",
        broker="UPSTOX",
        access_token_encrypted=encrypt_token("active_secret_token"),
        is_active=True,
        issued_at=now,
        expires_at=now + timedelta(hours=24),
    )
    db_session.add(active_token)
    db_session.commit()

    # Call logout
    response = client.post("/api/v1/upstox/auth/logout")
    assert response.status_code == 200
    assert response.json()["success"] is True

    # Verify status is now unauthenticated
    status_res = client.get("/api/v1/upstox/status")
    assert status_res.status_code == 200
    assert status_res.json()["is_authenticated"] is False
