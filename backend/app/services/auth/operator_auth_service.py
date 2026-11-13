"""
Operator Authentication & Session Management Service (Module 16 & System Security).
Provides salted PBKDF2-HMAC-SHA256 password hashing, secure session token generation,
and immutable operator audit verification.
"""

import hashlib
import hmac
import secrets
import threading
import time
from datetime import datetime, timezone, timedelta
from typing import Optional, Tuple, Dict, List
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import app_logger
from backend.app.models.operator import OperatorUser, OperatorSession
from backend.app.models.system import SystemAuditLog


class OperatorAuthService:
    """Manages local operator accounts, authentication, and session lifecycles."""

    PBKDF2_ITERATIONS = 100_000
    _failed_attempts: Dict[str, List[float]] = {}
    _rate_limit_lock = threading.Lock()

    @classmethod
    def check_rate_limit(cls, identifier: str) -> Tuple[bool, int]:
        """
        Checks whether identifier (username or client IP) has exceeded login rate limits.
        Returns (is_allowed, retry_after_seconds).
        """
        window = settings.RATE_LIMIT_LOGIN_WINDOW_SECONDS
        max_attempts = settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS
        now = time.time()
        cutoff = now - window

        with cls._rate_limit_lock:
            attempts = [t for t in cls._failed_attempts.get(identifier, []) if t > cutoff]
            cls._failed_attempts[identifier] = attempts

            if len(attempts) >= max_attempts:
                oldest_in_window = min(attempts)
                retry_after = max(1, int(oldest_in_window + window - now))
                return False, retry_after

            return True, 0

    @classmethod
    def record_failed_attempt(cls, identifier: str) -> None:
        """Records a failed login attempt for the given identifier."""
        now = time.time()
        window = settings.RATE_LIMIT_LOGIN_WINDOW_SECONDS
        cutoff = now - window

        with cls._rate_limit_lock:
            attempts = [t for t in cls._failed_attempts.get(identifier, []) if t > cutoff]
            attempts.append(now)
            cls._failed_attempts[identifier] = attempts

    @classmethod
    def reset_failed_attempts(cls, identifier: str) -> None:
        """Resets failed login attempts upon successful authentication."""
        with cls._rate_limit_lock:
            if identifier in cls._failed_attempts:
                del cls._failed_attempts[identifier]

    @classmethod
    def clear_all_rate_limits(cls) -> None:
        """Utility for test suites to reset rate limit state."""
        with cls._rate_limit_lock:
            cls._failed_attempts.clear()

    @classmethod
    def hash_password(cls, password: str, salt: Optional[str] = None) -> Tuple[str, str]:
        """
        Hashes password using PBKDF2-HMAC-SHA256 with 100,000 iterations.
        Returns (password_hash_hex, salt_hex).
        """
        if not salt:
            salt = secrets.token_hex(16)
        pwd_hash = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            salt.encode("utf-8"),
            cls.PBKDF2_ITERATIONS,
        ).hex()
        return pwd_hash, salt

    @classmethod
    def verify_password(cls, password: str, salt: str, expected_hash: str) -> bool:
        """Verifies password using constant-time string comparison."""
        calc_hash, _ = cls.hash_password(password, salt)
        return hmac.compare_digest(calc_hash, expected_hash)

    @classmethod
    def seed_default_operator(cls, db: Session) -> Optional[OperatorUser]:
        """
        Seeds default admin operator account if no operators exist in the database.
        Credentials come from settings (OPERATOR_ADMIN_USERNAME, OPERATOR_ADMIN_PASSWORD).
        Ensures administrator has role ADMIN and is active.
        """
        existing = db.query(OperatorUser).filter(OperatorUser.username == settings.OPERATOR_ADMIN_USERNAME).first()
        if existing:
            updated = False
            if existing.role != "ADMIN":
                existing.role = "ADMIN"
                updated = True
            if not existing.is_active:
                existing.is_active = True
                updated = True
            if updated:
                db.commit()
                db.refresh(existing)
            return existing

        username = settings.OPERATOR_ADMIN_USERNAME
        password = settings.OPERATOR_ADMIN_PASSWORD
        pwd_hash, salt = cls.hash_password(password)

        admin = OperatorUser(
            username=username,
            password_hash=pwd_hash,
            salt=salt,
            role="ADMIN",
            is_active=True,
            created_at=datetime.now(timezone.utc),
            updated_at=datetime.now(timezone.utc),
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)

        audit = SystemAuditLog(
            event_type="OPERATOR_SEEDED",
            source="backend.app.services.auth.operator_auth_service",
            message=f"Default admin operator '{username}' created successfully.",
            level="INFO",
            created_at=datetime.now(timezone.utc),
        )
        db.add(audit)
        db.commit()

        app_logger.info("Default admin operator account '{}' seeded successfully.", username)
        return admin

    @classmethod
    def authenticate(cls, db: Session, username: str, password: str) -> Optional[OperatorUser]:
        """
        Authenticates administrator credentials.
        Returns OperatorUser if valid and role is ADMIN, None if invalid.
        """
        op = db.query(OperatorUser).filter(
            OperatorUser.username == username.strip(),
            OperatorUser.is_active == True,
            OperatorUser.role == "ADMIN",
        ).first()

        if not op:
            app_logger.warning("Administrator authentication failed: User '{}' not found, inactive, or not ADMIN.", username.strip())
            return None

        if not cls.verify_password(password, op.salt, op.password_hash):
            app_logger.warning("Administrator authentication failed: Invalid password for user '{}'.", username.strip())
            return None

        app_logger.info("Administrator '{}' authenticated successfully.", op.username)
        return op

    @classmethod
    def create_session(
        cls,
        db: Session,
        operator: OperatorUser,
        hours: Optional[int] = None,
    ) -> OperatorSession:
        """Generates a secure 64-char hex session token for authenticated operator."""
        duration = hours or settings.OPERATOR_SESSION_HOURS
        token = secrets.token_hex(32)
        expires_at = datetime.now(timezone.utc) + timedelta(hours=duration)

        session = OperatorSession(
            token=token,
            operator_id=operator.id,
            username=operator.username,
            role=operator.role,
            expires_at=expires_at,
            is_revoked=False,
            created_at=datetime.now(timezone.utc),
        )
        db.add(session)
        db.commit()
        db.refresh(session)

        # Audit login (never log raw tokens or passwords)
        audit = SystemAuditLog(
            event_type="OPERATOR_LOGIN",
            source=f"OPERATOR:{operator.username}",
            message=f"Operator '{operator.username}' logged in (role: {operator.role}, session_hours: {duration}).",
            level="INFO",
            created_at=datetime.now(timezone.utc),
        )
        db.add(audit)
        db.commit()

        return session

    @classmethod
    def verify_session_token(cls, db: Session, token: str) -> Optional[OperatorUser]:
        """
        Validates token existence, expiration, and revocation status.
        Returns associated OperatorUser if valid, None otherwise.
        """
        if not token or len(token) < 32:
            return None

        now_utc = datetime.now(timezone.utc)
        sess = db.query(OperatorSession).filter(
            OperatorSession.token == token.strip(),
            OperatorSession.is_revoked == False,
        ).first()

        if not sess:
            return None

        exp_dt = sess.expires_at if sess.expires_at.tzinfo else sess.expires_at.replace(tzinfo=timezone.utc)
        if exp_dt <= now_utc:
            return None

        op = db.query(OperatorUser).filter(
            OperatorUser.id == sess.operator_id,
            OperatorUser.is_active == True,
            OperatorUser.role == "ADMIN",
        ).first()

        return op

    @classmethod
    def revoke_session(cls, db: Session, token: str) -> bool:
        """Revokes an active session token upon logout."""
        sess = db.query(OperatorSession).filter(OperatorSession.token == token.strip()).first()
        if not sess or sess.is_revoked:
            return False

        sess.is_revoked = True
        db.commit()

        audit = SystemAuditLog(
            event_type="OPERATOR_LOGOUT",
            source=f"OPERATOR:{sess.username}",
            message=f"Operator '{sess.username}' logged out (session revoked).",
            level="INFO",
            created_at=datetime.now(timezone.utc),
        )
        db.add(audit)
        db.commit()
        return True
