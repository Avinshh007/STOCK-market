"""
Unit tests for database session and models.
"""

from sqlalchemy.orm import Session
from sqlalchemy import text
from backend.app.models.system import ModuleStatus, SystemAuditLog
from backend.app.models.intelligence import IntelligenceSource


def test_database_connection(db_session: Session):
    """Verify that the test session can execute a simple query."""
    result = db_session.execute(text("SELECT 1")).scalar()
    assert result == 1


def test_modules_table_seeded(db_session: Session):
    """Verify that all 22 system modules are present in the database."""
    count = db_session.query(ModuleStatus).count()
    assert count == 22

    # Check key modules
    upstox_mod = db_session.query(ModuleStatus).filter_by(module_number=1).first()
    assert upstox_mod is not None
    assert upstox_mod.module_name == "Upstox authentication"

    alert_mod = db_session.query(ModuleStatus).filter_by(module_number=15).first()
    assert alert_mod is not None
    assert alert_mod.module_name == "Real-Time Alert Engine"
    assert alert_mod.category == "Alerts"

    risk_mod = db_session.query(ModuleStatus).filter_by(module_number=16).first()
    assert risk_mod is not None
    assert risk_mod.module_name == "Risk Management & Safety Guardrails"
    assert risk_mod.category == "Risk Gate"


def test_intelligence_sources_table_seeded(db_session: Session):
    """Verify that intelligence sources are registered in the database."""
    count = db_session.query(IntelligenceSource).count()
    assert count > 0

    mc = db_session.query(IntelligenceSource).filter_by(source_name="Moneycontrol").first()
    assert mc is not None
    assert mc.category in ("Indian news", "Indian financial news")
    assert mc.is_enabled is True
