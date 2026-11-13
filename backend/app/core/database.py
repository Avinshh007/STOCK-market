"""
Database engine, session management, and Base declarative model.
Configured initially for SQLite with seamless upgrade path to PostgreSQL.
"""

from pathlib import Path
from typing import Generator, Dict, Any, Optional
import os
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import declarative_base, sessionmaker, Session
from backend.app.core.config import settings
from backend.app.core.logging import app_logger

# Ensure database directory exists if SQLite
if settings.DATABASE_URL.startswith("sqlite"):
    db_path = settings.DATABASE_URL.replace("sqlite:///", "")
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connect_args = {"check_same_thread": False}
else:
    connect_args = {}

# Create SQLAlchemy engine
engine = create_engine(
    settings.DATABASE_URL,
    connect_args=connect_args,
    pool_pre_ping=True,
    echo=False,
)


@event.listens_for(engine, "connect")
def set_sqlite_pragmas(dbapi_connection, connection_record):
    """
    Configures SQLite engine for production reliability and concurrency:
    - WAL Mode (Write-Ahead Logging) allows concurrent readers and writers.
    - busy_timeout prevents 'database is locked' errors under concurrent load.
    - synchronous=NORMAL provides durability with minimal disk write overhead.
    - foreign_keys=ON enforces relational integrity constraints.
    """
    if settings.DATABASE_URL.startswith("sqlite"):
        cursor = dbapi_connection.cursor()
        try:
            if settings.SQLITE_WAL_MODE:
                cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute(f"PRAGMA busy_timeout={settings.SQLITE_BUSY_TIMEOUT_MS};")
            cursor.execute(f"PRAGMA synchronous={settings.SQLITE_SYNCHRONOUS};")
            cursor.execute("PRAGMA foreign_keys=ON;")
        except Exception as exc:
            app_logger.warning("Failed to configure SQLite PRAGMAs on connection: {}", exc)
        finally:
            cursor.close()


# Session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

# Declarative Base for ORM models
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    """
    FastAPI dependency that yields a database session and ensures
    clean rollback and closure on completion or exception.
    """
    db = SessionLocal()
    try:
        yield db
    except Exception as exc:
        app_logger.error("Database session transaction rolled back due to error: {}", exc)
        db.rollback()
        raise
    finally:
        db.close()


def get_database_telemetry(db: Optional[Session] = None) -> Dict[str, Any]:
    """
    Returns telemetry metrics about the database connection,
    storage engine, file size, journal mode, and pragmas.
    """
    telemetry: Dict[str, Any] = {
        "engine": engine.dialect.name,
        "database_url_masked": settings.DATABASE_URL.split("?")[0],
        "is_sqlite": settings.DATABASE_URL.startswith("sqlite"),
        "status": "healthy",
    }

    if telemetry["is_sqlite"]:
        file_path_str = settings.DATABASE_URL.replace("sqlite:///", "")
        p = Path(file_path_str)
        telemetry["file_path"] = str(p)
        telemetry["exists"] = p.exists()
        telemetry["size_bytes"] = p.stat().st_size if p.exists() else 0
        telemetry["size_mb"] = round(telemetry["size_bytes"] / (1024 * 1024), 2)

        # Check WAL file if exists
        wal_p = Path(str(file_path_str) + "-wal")
        telemetry["wal_exists"] = wal_p.exists()
        telemetry["wal_size_bytes"] = wal_p.stat().st_size if wal_p.exists() else 0

        # Query PRAGMA settings using a session
        close_session = False
        if db is None:
            db = SessionLocal()
            close_session = True

        try:
            journal_mode = db.execute(text("PRAGMA journal_mode;")).scalar()
            synchronous = db.execute(text("PRAGMA synchronous;")).scalar()
            busy_timeout = db.execute(text("PRAGMA busy_timeout;")).scalar()
            foreign_keys = db.execute(text("PRAGMA foreign_keys;")).scalar()

            telemetry["journal_mode"] = str(journal_mode).upper()
            telemetry["synchronous"] = synchronous
            telemetry["busy_timeout_ms"] = busy_timeout
            telemetry["foreign_keys"] = bool(foreign_keys)
        except Exception as exc:
            telemetry["pragma_query_error"] = str(exc)
        finally:
            if close_session:
                db.close()

    return telemetry
