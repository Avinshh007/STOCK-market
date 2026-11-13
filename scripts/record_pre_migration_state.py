"""
R1 Milestone: Pre-Migration State Recorder & Atomic Backup Creator.
Records the exact database schema, tables, record counts, and PRAGMA settings,
and creates an immutable online atomic backup prior to frontend migration.
"""

import sys
import sqlite3
import json
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from backend.app.core.config import settings
from backend.app.services.backup_service import DatabaseBackupService

PROJECT_ROOT = Path(__file__).resolve().parent.parent
db_path = PROJECT_ROOT / "data" / "market_analyzer.db"

conn = sqlite3.connect(str(db_path))
cursor = conn.cursor()

# PRAGMA checks
cursor.execute("PRAGMA integrity_check;")
integrity = cursor.fetchone()[0]

cursor.execute("PRAGMA journal_mode;")
journal_mode = cursor.fetchone()[0]

cursor.execute("PRAGMA foreign_keys;")
fk = cursor.fetchone()[0]

cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name;")
tables = [r[0] for r in cursor.fetchall()]

table_counts = {}
for t in tables:
    cursor.execute(f'SELECT count(*) FROM "{t}";')
    table_counts[t] = cursor.fetchone()[0]

conn.close()

# Create atomic online backup
backup = DatabaseBackupService.create_backup(label="pre_react_migration", operator_username="ADMIN")

db_snapshot = {
    "database_path": str(db_path),
    "integrity": integrity,
    "journal_mode": journal_mode,
    "foreign_keys_enabled": bool(fk),
    "table_count": len(tables),
    "tables_and_counts": table_counts,
    "backup_created": backup,
}

output_path = PROJECT_ROOT / "data" / "pre_migration_db_state.json"
with open(output_path, "w", encoding="utf-8") as f:
    json.dump(db_snapshot, f, indent=2)

print("Database state recorded successfully:")
print(f"  Tables: {len(tables)}")
print(f"  Integrity: {integrity}")
print(f"  Journal Mode: {journal_mode}")
print(f"  Foreign Keys: {bool(fk)}")
print(f"  Backup File: {backup['backup_filename']} ({backup['size_bytes']} bytes, SHA-256: {backup['sha256'][:16]}...)")
print(f"  State Snapshot: {output_path}")
