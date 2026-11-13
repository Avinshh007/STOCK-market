"""
Application configuration management using Pydantic Settings.
Loads configuration from environment variables and .env file.
"""

from pathlib import Path
import json
from typing import List, Union, Optional
from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Project Root Directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent


class Settings(BaseSettings):
    """Market Analyzer Master Settings."""

    # Application Metadata & Environment
    PROJECT_NAME: str = "Market Analyzer"
    PROJECT_ROOT: Path = PROJECT_ROOT
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"  # development | testing | production
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = "dev-secret-key-market-analyzer-2026-replace-in-prod"

    # Server Configuration & Network Independence (Local & Private Network Office Setup)
    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = 8000
    FRONTEND_PORT: int = 8501
    FRONTEND_API_BASE_URL: str = "http://127.0.0.1:8000"
    FRONTEND_WS_BASE_URL: str = "ws://127.0.0.1:8000/api/v1/market/ws"
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8501",
        "http://127.0.0.1:8501",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    # Permits localhost, 127.0.0.1, and private RFC-1918 networks (192.168.x.x, 10.x.x.x, 172.16-31.x.x)
    ALLOWED_ORIGINS_REGEX: Optional[str] = (
        r"^https?:\/\/(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[0-1])\.\d+\.\d+)(:\d+)?$"
    )

    # Database Configuration (SQLite WAL mode by default, PostgreSQL ready)
    DATABASE_URL: str = f"sqlite:///{PROJECT_ROOT}/data/market_analyzer.db"
    SQLITE_BUSY_TIMEOUT_MS: int = 5000
    SQLITE_WAL_MODE: bool = True
    SQLITE_SYNCHRONOUS: str = "NORMAL"

    # Database Backup & Retention
    BACKUP_DIR: Path = PROJECT_ROOT / "backups"
    BACKUP_RETENTION_DAYS: int = 30
    BACKUP_MAX_COUNT: int = 50
    BACKUP_SCHEDULE_CRON: str = "0 17 * * 1-5"  # 17:00 IST on trading days

    # Redis Cache & Live State
    REDIS_URL: str = "redis://localhost:6379/0"

    # Operator Authentication & Security (Module 16 & Admin Control)
    OPERATOR_ADMIN_USERNAME: str = "admin"
    OPERATOR_ADMIN_PASSWORD: str = "MarketAnalyzerAdmin2026!"
    OPERATOR_SESSION_HOURS: int = 12
    RATE_LIMIT_LOGIN_MAX_ATTEMPTS: int = 5
    RATE_LIMIT_LOGIN_WINDOW_SECONDS: int = 300  # 5 minutes lockout

    # Upstox API Integration Credentials (Module 1)
    UPSTOX_API_KEY: str = ""
    UPSTOX_API_SECRET: str = ""
    UPSTOX_REDIRECT_URI: str = "http://127.0.0.1:8000/api/v1/auth/upstox/callback"
    UPSTOX_ACCESS_TOKEN: str = ""

    # Claude AI Integration (Module 9 News Intelligence)
    ANTHROPIC_API_KEY: str = ""
    CLAUDE_MODEL: str = "claude-3-5-sonnet-20241022"

    # Logging Configuration
    LOG_LEVEL: str = "INFO"
    LOG_DIR: str = str(PROJECT_ROOT / "logs")
    LOG_ROTATION: str = "10 MB"
    LOG_RETENTION: str = "14 days"

    # Data Storage Directories
    DATA_DIR: Path = PROJECT_ROOT / "data"

    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @field_validator("ALLOWED_ORIGINS", mode="before")
    @classmethod
    def assemble_cors_origins(cls, v: Union[str, List[str]]) -> List[str]:
        if isinstance(v, str):
            v_str = v.strip()
            if v_str.startswith("[") and v_str.endswith("]"):
                try:
                    parsed = json.loads(v_str)
                    if isinstance(parsed, list):
                        return [str(i).strip() for i in parsed if str(i).strip()]
                except Exception:
                    pass
            return [i.strip() for i in v_str.split(",") if i.strip()]
        elif isinstance(v, list):
            return [str(i).strip() for i in v if str(i).strip()]
        return [
            "http://localhost:8501",
            "http://127.0.0.1:8501",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ]

    @model_validator(mode="after")
    def validate_production_hardening(self) -> "Settings":
        """
        Enforces strict production guardrails:
        1. Disallows default or trivial SECRET_KEY.
        2. Disallows default operator admin password.
        3. Requires DEBUG to be False.
        4. Rejects wildcard CORS in production.
        """
        if self.ENVIRONMENT.lower() == "production":
            # 1. SECRET_KEY checks
            if len(self.SECRET_KEY) < 32:
                raise ValueError("Production mode requires SECRET_KEY to be at least 32 characters long.")
            if "replace-in-prod" in self.SECRET_KEY or "dev-secret-key" in self.SECRET_KEY:
                raise ValueError("Production mode cannot use the default or sample development SECRET_KEY.")

            # 2. Operator password checks
            insecure_passwords = {"MarketAnalyzerAdmin2026!", "admin", "password", "12345678", "secret"}
            if self.OPERATOR_ADMIN_PASSWORD in insecure_passwords:
                raise ValueError(
                    "Production mode requires a strong, non-default OPERATOR_ADMIN_PASSWORD. "
                    "Default password is not permitted in production."
                )

            # 3. DEBUG check
            if self.DEBUG:
                raise ValueError("Production mode requires DEBUG=False.")

            # 4. CORS check
            if "*" in self.ALLOWED_ORIGINS:
                raise ValueError("Wildcard '*' in ALLOWED_ORIGINS is prohibited in production mode.")

        return self


# Singleton instance
settings = Settings()
