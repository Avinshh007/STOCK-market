"""
Application configuration management using Pydantic Settings.
Loads configuration from environment variables and .env file.
"""

from pathlib import Path
import json
from typing import List, Union, Optional
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# Project Root Directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent


class Settings(BaseSettings):
    """Market Analyzer Master Settings."""

    # Application Metadata
    PROJECT_NAME: str = "Market Analyzer"
    VERSION: str = "0.1.0"
    ENVIRONMENT: str = "development"
    DEBUG: bool = True
    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = "dev-secret-key-market-analyzer-2026-replace-in-prod"

    # Server Configuration
    BACKEND_HOST: str = "127.0.0.1"
    BACKEND_PORT: int = 8000
    FRONTEND_PORT: int = 8501
    ALLOWED_ORIGINS: List[str] = [
        "http://localhost:8501",
        "http://127.0.0.1:8501",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    ALLOWED_ORIGINS_REGEX: Optional[str] = r"^https?:\/\/(localhost|127\.0\.0\.1)(:\d+)?$"

    # Database Configuration (SQLite initially, PostgreSQL ready)
    DATABASE_URL: str = f"sqlite:///{PROJECT_ROOT}/data/market_analyzer.db"

    # Redis Cache & Live State
    REDIS_URL: str = "redis://localhost:6379/0"

    # Operator Authentication & Security (Module 16 & Admin Control)
    OPERATOR_ADMIN_USERNAME: str = "admin"
    OPERATOR_ADMIN_PASSWORD: str = "MarketAnalyzerAdmin2026!"
    OPERATOR_SESSION_HOURS: int = 12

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


# Singleton instance
settings = Settings()
