"""
Database initialization and seeding.
Ensures directories exist, creates database schema, and seeds base metadata.
"""

from pathlib import Path
from sqlalchemy.orm import Session
from backend.app.core.database import engine, SessionLocal
from backend.app.db.base import Base
from backend.app.core.config import settings
from backend.app.core.logging import app_logger
from backend.app.services.system_service import SystemService
from backend.app.services.intelligence_service import IntelligenceService
from backend.app.services.instrument_service import InstrumentService
from backend.app.services.historical_data_service import HistoricalDataService
from backend.app.models.system import SystemAuditLog


def init_database() -> None:
    """Initializes tables and seeds initial state."""
    app_logger.info("Initializing database at: {}", settings.DATABASE_URL)

    # Ensure data and logs directories exist
    settings.DATA_DIR.mkdir(parents=True, exist_ok=True)
    Path(settings.LOG_DIR).mkdir(parents=True, exist_ok=True)

    # Create all defined tables
    Base.metadata.create_all(bind=engine)
    app_logger.info("Database schema tables created successfully.")

    # Seed modules, source registry, baseline instruments, and historical sample candles
    db: Session = SessionLocal()
    try:
        SystemService.seed_modules_if_empty(db)
        IntelligenceService.seed_sources_if_empty(db)
        InstrumentService.seed_baseline_if_empty(db)
        HistoricalDataService.seed_sample_history_if_empty(db)

        # Log startup audit event
        audit = SystemAuditLog(
            event_type="SYSTEM_INITIALIZE",
            source="backend.app.db.init_db",
            message=f"Market Analyzer DB initialized in {settings.ENVIRONMENT} mode.",
            level="INFO",
        )
        db.add(audit)
        db.commit()
    except Exception as exc:
        app_logger.error("Error during database seeding: {}", exc)
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    init_database()
