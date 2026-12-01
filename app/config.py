"""Application settings for the local COMPTA PRO MAROC instance."""

from __future__ import annotations

import os
import secrets
from pathlib import Path

from app.paths import (
    PROJECT_ROOT,
    application_data_directory,
    migrate_legacy_data,
    restrict_file_permissions,
)


DATA_DIRECTORY = application_data_directory()
migrate_legacy_data(DATA_DIRECTORY)


def _database_path() -> Path:
    configured_path = os.environ.get("COMPTA_DB_PATH")
    if not configured_path:
        return DATA_DIRECTORY / "compta_pro.sqlite3"

    path = Path(configured_path).expanduser()
    return path if path.is_absolute() else DATA_DIRECTORY / path


DATABASE_PATH = _database_path()

def _session_secret() -> str:
    configured = os.environ.get("COMPTA_SESSION_SECRET")
    if configured:
        if len(configured) < 32:
            raise RuntimeError("COMPTA_SESSION_SECRET must contain at least 32 characters")
        return configured

    secret_path = DATABASE_PATH.parent / ".session_secret"
    secret_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        descriptor = os.open(secret_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    except FileExistsError:
        secret = secret_path.read_text(encoding="utf-8").strip()
        if len(secret) < 32:
            raise RuntimeError(f"The session secret file is invalid: {secret_path}")
        restrict_file_permissions(secret_path)
        return secret

    secret = secrets.token_urlsafe(48)
    with os.fdopen(descriptor, "w", encoding="utf-8") as secret_file:
        secret_file.write(secret + "\n")
    restrict_file_permissions(secret_path)
    return secret


SESSION_SECRET_KEY = _session_secret()
SESSION_HTTPS_ONLY = os.environ.get("COMPTA_HTTPS_ONLY", "0").lower() in {
    "1",
    "true",
    "yes",
}
BACKUP_INTERVAL_SECONDS = max(60, int(os.environ.get("COMPTA_BACKUP_INTERVAL_SECONDS", "86400")))


def local_backup_directory() -> Path:
    configured = os.environ.get("COMPTA_LOCAL_BACKUP_DIR")
    if not configured:
        from app import database

        return database.DATABASE_PATH.parent / "backups"
    path = Path(configured).expanduser()
    return path if path.is_absolute() else DATA_DIRECTORY / path
