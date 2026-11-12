"""
Master Base import module for SQLAlchemy and Alembic migrations.
Imports all models so metadata discovers them for table creation.
"""

from backend.app.core.database import Base
from backend.app.models.system import SystemAuditLog, ModuleStatus
from backend.app.models.intelligence import IntelligenceSource

__all__ = ["Base", "SystemAuditLog", "ModuleStatus", "IntelligenceSource"]
