"""
Database Backup & Disaster Recovery Service (Module 16 & Production Readiness).
Provides atomic online backups for SQLite using sqlite3.Connection.backup(),
cryptographic SHA-256 checksumming, PRAGMA integrity_check verification,
automated retention policy pruning, and safe restore workflows.
"""

import os
import shutil
import sqlite3
import hashlib
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.logging import app_logger
from backend.app.models.system import SystemAuditLog


class DatabaseBackupService:
    """Manages SQLite database backups, integrity verification, and recovery."""

    @classmethod
    def get_backup_dir(cls) -> Path:
        """Returns the configured backup directory, creating it if needed."""
        backup_dir = Path(settings.BACKUP_DIR)
        backup_dir.mkdir(parents=True, exist_ok=True)
        return backup_dir

    @classmethod
    def get_source_db_path(cls) -> Path:
        """Returns the active SQLite database path."""
        db_path_str = settings.DATABASE_URL.replace("sqlite:///", "")
        return Path(db_path_str).resolve()

    @classmethod
    def compute_sha256(cls, file_path: Path) -> str:
        """Computes SHA-256 checksum of a file in 64KB blocks."""
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            for block in iter(lambda: f.read(65536), b""):
                sha256.update(block)
        return sha256.hexdigest()

    @classmethod
    def check_sqlite_integrity(cls, db_file: Path) -> Tuple[bool, str]:
        """
        Executes PRAGMA integrity_check on the specified SQLite file.
        Returns (is_healthy, result_str).
        """
        try:
            conn = sqlite3.connect(str(db_file))
            cursor = conn.cursor()
            res = cursor.execute("PRAGMA integrity_check;").fetchall()
            conn.close()
            if len(res) == 1 and res[0][0] == "ok":
                return True, "ok"
            return False, "; ".join(str(r[0]) for r in res)
        except Exception as exc:
            return False, str(exc)

    @classmethod
    def create_backup(
        cls,
        db: Optional[Session] = None,
        label: Optional[str] = None,
        operator_username: str = "SYSTEM",
    ) -> Dict[str, Any]:
        """
        Creates an atomic online snapshot of the SQLite database.
        Validates integrity with PRAGMA integrity_check, computes SHA-256,
        and logs an immutable SystemAuditLog entry.
        """
        source_path = cls.get_source_db_path()
        if not source_path.exists():
            raise FileNotFoundError(f"Database source file not found at {source_path}")

        backup_dir = cls.get_backup_dir()
        now_utc = datetime.now(timezone.utc)
        timestamp_str = now_utc.strftime("%Y%m%d_%H%M%S")
        suffix = f"_{label.strip()}" if label and label.strip() else ""
        backup_filename = f"backup_market_analyzer_{timestamp_str}{suffix}.db"
        target_path = backup_dir / backup_filename

        app_logger.info("Starting atomic database backup to {}...", target_path)

        # Execute online backup using sqlite3.Connection.backup()
        src_conn = sqlite3.connect(str(source_path))
        dest_conn = sqlite3.connect(str(target_path))
        try:
            with dest_conn:
                src_conn.backup(dest_conn, pages=100)
        finally:
            dest_conn.close()
            src_conn.close()

        # Verify integrity of the newly created backup
        is_healthy, integrity_msg = cls.check_sqlite_integrity(target_path)
        if not is_healthy:
            if target_path.exists():
                target_path.unlink()
            err_msg = f"Backup integrity check failed: {integrity_msg}"
            app_logger.error(err_msg)
            raise RuntimeError(err_msg)

        file_size = target_path.stat().st_size
        sha256_hash = cls.compute_sha256(target_path)

        # Audit the backup creation
        if db is not None:
            try:
                audit = SystemAuditLog(
                    event_type="DATABASE_BACKUP_CREATED",
                    source=f"BACKUP_SERVICE:{operator_username}",
                    message=f"Backup '{backup_filename}' created ({file_size} bytes, sha256:{sha256_hash[:12]}...). Integrity: {integrity_msg}.",
                    level="INFO",
                    created_at=now_utc,
                )
                db.add(audit)
                db.commit()
            except Exception as exc:
                app_logger.warning("Failed to record backup audit entry: {}", exc)

        # Prune old backups according to retention policy
        pruned_count = cls.prune_old_backups()

        app_logger.info(
            "Database backup '{}' completed successfully (size: {} bytes, SHA-256: {}).",
            backup_filename,
            file_size,
            sha256_hash,
        )

        return {
            "status": "success",
            "backup_filename": backup_filename,
            "backup_path": str(target_path),
            "size_bytes": file_size,
            "size_mb": round(file_size / (1024 * 1024), 2),
            "sha256": sha256_hash,
            "integrity_check": integrity_msg,
            "created_at": now_utc.isoformat(),
            "pruned_backups_count": pruned_count,
        }

    @classmethod
    def list_backups(cls) -> List[Dict[str, Any]]:
        """Lists all existing backups with metadata and integrity status."""
        backup_dir = cls.get_backup_dir()
        files = sorted(
            [f for f in backup_dir.glob("backup_market_analyzer_*.db") if f.is_file()],
            key=lambda x: x.stat().st_mtime,
            reverse=True,
        )

        backups = []
        for f in files:
            stat = f.stat()
            backups.append({
                "filename": f.name,
                "file_path": str(f),
                "size_bytes": stat.st_size,
                "size_mb": round(stat.st_size / (1024 * 1024), 2),
                "created_at": datetime.fromtimestamp(stat.st_mtime, tz=timezone.utc).isoformat(),
            })
        return backups

    @classmethod
    def verify_backup_integrity(cls, backup_filename: str) -> Dict[str, Any]:
        """Runs PRAGMA integrity_check on an existing backup file."""
        backup_dir = cls.get_backup_dir()
        # Prevent directory traversal attacks
        safe_name = Path(backup_filename).name
        target_path = backup_dir / safe_name

        if not target_path.exists():
            return {
                "status": "not_found",
                "filename": safe_name,
                "is_healthy": False,
                "detail": f"Backup file {safe_name} not found.",
            }

        is_healthy, integrity_msg = cls.check_sqlite_integrity(target_path)
        sha256_hash = cls.compute_sha256(target_path)

        return {
            "status": "verified" if is_healthy else "corrupted",
            "filename": safe_name,
            "is_healthy": is_healthy,
            "size_bytes": target_path.stat().st_size,
            "sha256": sha256_hash,
            "integrity_check": integrity_msg,
        }

    @classmethod
    def restore_backup(
        cls,
        backup_filename: str,
        db: Optional[Session] = None,
        operator_username: str = "ADMIN",
    ) -> Dict[str, Any]:
        """
        Safely restores the database from an existing backup:
        1. Validates backup file existence and integrity.
        2. Creates an emergency pre-restore snapshot of the active database.
        3. Copies backup file over the active database file (and cleans up -wal and -shm).
        4. Validates restored database integrity.
        5. Logs an immutable audit entry.
        """
        backup_dir = cls.get_backup_dir()
        safe_name = Path(backup_filename).name
        backup_path = backup_dir / safe_name

        if not backup_path.exists():
            raise FileNotFoundError(f"Backup file '{safe_name}' does not exist.")

        # 1. Verify backup file integrity first
        is_healthy, integrity_msg = cls.check_sqlite_integrity(backup_path)
        if not is_healthy:
            raise ValueError(f"Cannot restore from corrupt backup: {integrity_msg}")

        source_path = cls.get_source_db_path()
        now_utc = datetime.now(timezone.utc)
        ts_str = now_utc.strftime("%Y%m%d_%H%M%S")

        # 2. Create emergency pre-restore snapshot
        pre_restore_name = f"pre_restore_snapshot_{ts_str}.db"
        pre_restore_path = backup_dir / pre_restore_name
        if source_path.exists():
            app_logger.info("Creating emergency pre-restore snapshot to {}...", pre_restore_path)
            src_conn = sqlite3.connect(str(source_path))
            dest_conn = sqlite3.connect(str(pre_restore_path))
            try:
                src_conn.backup(dest_conn)
            finally:
                dest_conn.close()
                src_conn.close()

        # 3. Clean up existing WAL and SHM files to ensure clean state
        wal_path = Path(str(source_path) + "-wal")
        shm_path = Path(str(source_path) + "-shm")
        if wal_path.exists():
            try:
                wal_path.unlink()
            except Exception as e:
                app_logger.warning("Could not unlink WAL file: {}", e)
        if shm_path.exists():
            try:
                shm_path.unlink()
            except Exception as e:
                app_logger.warning("Could not unlink SHM file: {}", e)

        # Copy the backup file to active source_path
        shutil.copy2(str(backup_path), str(source_path))

        # 4. Verify restored database integrity
        is_restored_healthy, restored_msg = cls.check_sqlite_integrity(source_path)
        if not is_restored_healthy:
            app_logger.critical("Restored database integrity failed: {}", restored_msg)
            raise RuntimeError(f"Database restoration failed integrity check: {restored_msg}")

        # 5. Audit the restore operation
        if db is not None:
            try:
                audit = SystemAuditLog(
                    event_type="DATABASE_RESTORE_COMPLETED",
                    source=f"BACKUP_SERVICE:{operator_username}",
                    message=f"Database restored from '{safe_name}'. Pre-restore snapshot: '{pre_restore_name}'. Integrity: {restored_msg}.",
                    level="WARNING",
                    created_at=now_utc,
                )
                db.add(audit)
                db.commit()
            except Exception as exc:
                app_logger.warning("Failed to record restore audit entry: {}", exc)

        app_logger.info(
            "Database successfully restored from '{}'. Pre-restore snapshot: '{}'.",
            safe_name,
            pre_restore_name,
        )

        return {
            "status": "restored",
            "restored_from": safe_name,
            "pre_restore_snapshot": pre_restore_name,
            "integrity_check": restored_msg,
            "restored_at": now_utc.isoformat(),
        }

    @classmethod
    def prune_old_backups(cls) -> int:
        """
        Prunes backups exceeding settings.BACKUP_RETENTION_DAYS or settings.BACKUP_MAX_COUNT.
        Always preserves at least 1 backup regardless of age.
        """
        backup_dir = cls.get_backup_dir()
        files = sorted(
            [f for f in backup_dir.glob("backup_market_analyzer_*.db") if f.is_file()],
            key=lambda x: x.stat().st_mtime,
        )

        if len(files) <= 1:
            return 0

        now = datetime.now(timezone.utc)
        cutoff = now - timedelta(days=settings.BACKUP_RETENTION_DAYS)
        pruned = 0

        # Prune by age, leaving at least 1 file
        for f in list(files):
            if len(files) <= 1:
                break
            mtime = datetime.fromtimestamp(f.stat().st_mtime, tz=timezone.utc)
            if mtime < cutoff:
                try:
                    f.unlink()
                    files.remove(f)
                    pruned += 1
                    app_logger.info("Pruned expired backup file: {}", f.name)
                except Exception as exc:
                    app_logger.warning("Failed to delete expired backup {}: {}", f.name, exc)

        # Prune by max count
        while len(files) > settings.BACKUP_MAX_COUNT and len(files) > 1:
            oldest = files.pop(0)
            try:
                oldest.unlink()
                pruned += 1
                app_logger.info("Pruned excess backup file: {}", oldest.name)
            except Exception as exc:
                app_logger.warning("Failed to delete excess backup {}: {}", oldest.name, exc)

        return pruned
