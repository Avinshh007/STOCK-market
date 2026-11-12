"""
Upstox Authentication Service.
Handles OAuth2 authorization dialog URL generation, code-for-token exchange,
secure at-rest token encryption, expiration monitoring, and session management.
"""

from typing import Optional
from datetime import datetime, timezone, timedelta
import urllib.parse
import httpx
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import app_logger
from backend.app.core.security import encrypt_token, decrypt_token, mask_token
from backend.app.core.exceptions import UpstoxAuthError
from backend.app.models.upstox import UpstoxToken
from backend.app.models.system import ModuleStatus, SystemAuditLog
from backend.app.schemas.upstox import (
    UpstoxAuthUrlResponse,
    UpstoxAuthStatusResponse,
    UpstoxAuthCallbackResponse,
    UpstoxLogoutResponse,
)

UPSTOX_AUTH_DIALOG_URL = "https://api.upstox.com/v2/login/authorization/dialog"
UPSTOX_TOKEN_URL = "https://api.upstox.com/v2/login/authorization/token"


class UpstoxAuthService:
    """Encapsulates official Upstox OAuth2 authentication workflows."""

    @staticmethod
    def get_authorization_url(state: Optional[str] = "market_analyzer_auth") -> UpstoxAuthUrlResponse:
        """
        Generates the official Upstox OAuth2 authorization URL.
        """
        api_key = settings.UPSTOX_API_KEY
        redirect_uri = settings.UPSTOX_REDIRECT_URI

        if not api_key:
            app_logger.warning("Upstox API Key (UPSTOX_API_KEY) is not configured in environment.")

        params = {
            "response_type": "code",
            "client_id": api_key or "YOUR_UPSTOX_API_KEY",
            "redirect_uri": redirect_uri,
        }
        if state:
            params["state"] = state

        query_string = urllib.parse.urlencode(params)
        auth_url = f"{UPSTOX_AUTH_DIALOG_URL}?{query_string}"

        return UpstoxAuthUrlResponse(
            auth_url=auth_url,
            client_id_configured=bool(api_key),
            redirect_uri=redirect_uri,
        )

    @classmethod
    def exchange_code_for_token(cls, db: Session, code: str) -> UpstoxAuthCallbackResponse:
        """
        Exchanges the authorization code received from callback for an access token.
        Stores token encrypted at rest and updates Module 1 status.
        """
        if not code or not code.strip():
            raise UpstoxAuthError("Authorization code is required.")

        api_key = settings.UPSTOX_API_KEY
        api_secret = settings.UPSTOX_API_SECRET
        redirect_uri = settings.UPSTOX_REDIRECT_URI

        if not api_key or not api_secret:
            raise UpstoxAuthError(
                "Upstox credentials missing. Please set UPSTOX_API_KEY and UPSTOX_API_SECRET in .env."
            )

        payload = {
            "code": code.strip(),
            "client_id": api_key,
            "client_secret": api_secret,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        }
        headers = {
            "accept": "application/json",
            "Api-Version": "2.0",
            "Content-Type": "application/x-www-form-urlencoded",
        }

        app_logger.info("Initiating Upstox token exchange for redirect_uri={}", redirect_uri)

        try:
            with httpx.Client(timeout=15.0) as client:
                response = client.post(UPSTOX_TOKEN_URL, data=payload, headers=headers)
        except Exception as exc:
            app_logger.error("Network error during Upstox token exchange: {}", exc)
            raise UpstoxAuthError(f"Network error during Upstox token exchange: {str(exc)}")

        if response.status_code != 200:
            err_data = response.text
            app_logger.error(
                "Upstox token exchange failed | Status: {} | Details: {}",
                response.status_code,
                err_data,
            )
            raise UpstoxAuthError(
                f"Upstox token exchange failed with status {response.status_code}",
                details={"status_code": response.status_code, "response": err_data},
            )

        data = response.json()
        access_token = data.get("access_token")
        if not access_token:
            raise UpstoxAuthError("Token exchange response did not contain access_token.")

        user_id = data.get("user_id", "UNKNOWN")
        user_name = data.get("user_name", "")
        email = data.get("email", "")
        broker = data.get("broker", "UPSTOX")
        extended_token = data.get("extended_token")
        products = ",".join(data.get("products", [])) if isinstance(data.get("products"), list) else str(data.get("products", ""))

        # Upstox tokens expire daily (end of day / 3:30 AM IST). Calculate expiration as 24 hours from now.
        issued_at = datetime.now(timezone.utc)
        expires_at = issued_at + timedelta(hours=24)

        # Deactivate existing active tokens for this user or broker
        db.query(UpstoxToken).filter(UpstoxToken.is_active == True).update({"is_active": False})

        # Encrypt and persist
        token_record = UpstoxToken(
            user_id=user_id,
            user_name=user_name,
            email=email,
            broker=broker,
            access_token_encrypted=encrypt_token(access_token),
            extended_token_encrypted=encrypt_token(extended_token) if extended_token else None,
            is_active=True,
            issued_at=issued_at,
            expires_at=expires_at,
            products=products,
        )
        db.add(token_record)

        # Update Module 1 status to operational
        mod1 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 1).first()
        if mod1:
            mod1.status = "operational"
            mod1.last_heartbeat = datetime.now(timezone.utc)
            mod1.details = f"Active session for user {user_id}"

        # Audit log
        audit = SystemAuditLog(
            event_type="UPSTOX_AUTH_SUCCESS",
            source="backend.app.services.upstox_service",
            message=f"Upstox authenticated successfully for user_id={user_id}. Token masked: {mask_token(access_token)}",
            level="INFO",
        )
        db.add(audit)
        db.commit()

        app_logger.info(
            "Upstox authentication successful | User ID: {} | Token: {}",
            user_id,
            mask_token(access_token),
        )

        return UpstoxAuthCallbackResponse(
            success=True,
            message="Upstox authentication successful and token stored securely.",
            user_id=user_id,
            user_name=user_name,
            expires_at=expires_at,
        )

    @staticmethod
    def get_auth_status(db: Session) -> UpstoxAuthStatusResponse:
        """
        Retrieves current authentication state, expiration, and safely masked token info.
        """
        token_record = (
            db.query(UpstoxToken)
            .filter(UpstoxToken.is_active == True)
            .order_by(UpstoxToken.id.desc())
            .first()
        )

        if not token_record:
            return UpstoxAuthStatusResponse(
                is_authenticated=False,
                is_expired=True,
                message="No active Upstox session. Please connect your Upstox account.",
            )

        now = datetime.now(timezone.utc)
        # Handle timezone offset if naive
        expires_at = token_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        is_expired = now >= expires_at
        seconds_remaining = max(0, int((expires_at - now).total_seconds())) if not is_expired else 0

        # Safely decrypt and mask token
        try:
            plain_token = decrypt_token(token_record.access_token_encrypted)
            masked = mask_token(plain_token)
        except Exception as exc:
            app_logger.error("Failed to decrypt stored Upstox token: {}", exc)
            masked = "ERROR_DECRYPTING"

        status_msg = (
            "Session expired. Please re-authenticate."
            if is_expired
            else "Authenticated and token valid."
        )

        return UpstoxAuthStatusResponse(
            is_authenticated=not is_expired,
            is_expired=is_expired,
            user_id=token_record.user_id,
            user_name=token_record.user_name,
            email=token_record.email,
            broker=token_record.broker,
            issued_at=token_record.issued_at,
            expires_at=token_record.expires_at,
            seconds_remaining=seconds_remaining,
            token_masked=masked,
            message=status_msg,
        )

    @staticmethod
    def logout(db: Session) -> UpstoxLogoutResponse:
        """
        Terminates the active Upstox session by deactivating tokens.
        """
        db.query(UpstoxToken).filter(UpstoxToken.is_active == True).update({"is_active": False})

        # Update Module 1 status back to ready
        mod1 = db.query(ModuleStatus).filter(ModuleStatus.module_number == 1).first()
        if mod1:
            mod1.status = "ready"
            mod1.last_heartbeat = datetime.now(timezone.utc)
            mod1.details = "Logged out"

        audit = SystemAuditLog(
            event_type="UPSTOX_LOGOUT",
            source="backend.app.services.upstox_service",
            message="Upstox user session terminated.",
            level="INFO",
        )
        db.add(audit)
        db.commit()

        app_logger.info("Upstox session terminated successfully.")
        return UpstoxLogoutResponse(
            success=True,
            message="Upstox session terminated successfully.",
        )

    @staticmethod
    def get_decrypted_access_token(db: Session) -> Optional[str]:
        """
        Internal authorized getter for active access token.
        Raises UpstoxAuthError if no active or valid token is found.
        """
        token_record = (
            db.query(UpstoxToken)
            .filter(UpstoxToken.is_active == True)
            .order_by(UpstoxToken.id.desc())
            .first()
        )
        if not token_record:
            raise UpstoxAuthError("No active Upstox session found. Please authenticate first.")

        now = datetime.now(timezone.utc)
        expires_at = token_record.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if now >= expires_at:
            raise UpstoxAuthError("Upstox access token has expired. Please re-authenticate.")

        return decrypt_token(token_record.access_token_encrypted)
