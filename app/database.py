"""SQLite connection management and first-run schema initialization."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import DATABASE_PATH
from app.paths import PROJECT_ROOT, restrict_file_permissions


SCHEMA_PATH = PROJECT_ROOT / "database" / "schema.sql"
DATABASE_LOCK = threading.RLock()


def _connect(path: Path | None = None, *, timeout: float = 30.0) -> sqlite3.Connection:
    database_path = path or DATABASE_PATH
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(database_path, timeout=timeout)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 30000")
    return connection


@contextmanager
def connection() -> Iterator[sqlite3.Connection]:
    """Yield a connection and commit or roll back the current transaction."""

    with DATABASE_LOCK:
        db = _connect()
        try:
            yield db
            db.commit()
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()


def initialize_database() -> None:
    """Create the schema on first run; subsequent starts leave data intact."""

    schema = SCHEMA_PATH.read_text(encoding="utf-8")
    with DATABASE_LOCK:
        db = _connect()
        try:
            db.execute("PRAGMA journal_mode = WAL")
            db.executescript(schema)
            db.commit()
        finally:
            db.close()
        for protected_file in (
            DATABASE_PATH,
            Path(f"{DATABASE_PATH}-wal"),
            Path(f"{DATABASE_PATH}-shm"),
        ):
            restrict_file_permissions(protected_file)
