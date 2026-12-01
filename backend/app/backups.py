"""Dated backups of the SQLite database, and restore.

Backups use SQLite's online backup API, so they are consistent even while the app is running.
"""

from __future__ import annotations

import sqlite3
from datetime import UTC, datetime
from pathlib import Path


def _timestamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")


def backup_database(db_path: Path, backup_dir: Path, label: str) -> Path:
    """Copy db_path into backup_dir as <label>-<timestamp>.db. Returns the new file."""
    backup_dir.mkdir(parents=True, exist_ok=True)
    target = backup_dir / f"{label}-{_timestamp()}.db"
    source = sqlite3.connect(db_path)
    try:
        dest = sqlite3.connect(target)
        try:
            source.backup(dest)
        finally:
            dest.close()
    finally:
        source.close()
    if check_integrity(target) != "ok":
        raise RuntimeError(f"backup {target} failed its integrity check")
    return target


def check_integrity(db_path: Path) -> str:
    con = sqlite3.connect(db_path)
    try:
        return con.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        con.close()


def restore_database(backup_path: Path, db_path: Path) -> None:
    """Replace db_path with backup_path, after checking the backup is a valid database."""
    try:
        if check_integrity(backup_path) != "ok":
            raise ValueError(f"{backup_path} is not a valid database")
    except sqlite3.DatabaseError:
        raise ValueError(f"{backup_path} is not a valid database") from None
    db_path.parent.mkdir(parents=True, exist_ok=True)
    source = sqlite3.connect(backup_path)
    try:
        dest = sqlite3.connect(db_path)
        try:
            source.backup(dest)
        finally:
            dest.close()
    finally:
        source.close()
