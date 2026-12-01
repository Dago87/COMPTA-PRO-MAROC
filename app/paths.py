"""Shared resource and per-user data paths for source and frozen builds."""

from __future__ import annotations

import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path


def _resource_root() -> Path:
    bundled_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    candidates = [bundled_root]
    if sys.platform == "darwin" and getattr(sys, "frozen", False):
        bundle_contents = Path(sys.executable).resolve().parent.parent
        candidates.insert(0, bundle_contents / "Resources")
    for candidate in candidates:
        if (candidate / "app" / "templates").is_dir() and (candidate / "database" / "schema.sql").is_file():
            return candidate
    return candidates[0]


PROJECT_ROOT = _resource_root()


def application_data_directory() -> Path:
    """Return the private, persistent data directory for the current user."""

    configured = os.environ.get("COMPTA_DATA_DIR")
    if configured:
        path = Path(configured).expanduser()
        return path if path.is_absolute() else Path.home() / path

    if os.name == "nt":
        base = os.environ.get("LOCALAPPDATA")
        return (Path(base) if base else Path.home() / "AppData" / "Local") / "COMPTA PRO MAROC"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "COMPTA PRO MAROC"

    base = os.environ.get("XDG_DATA_HOME")
    base_path = Path(base).expanduser() if base else Path.home() / ".local" / "share"
    if not base_path.is_absolute():
        base_path = Path.home() / ".local" / "share"
    return base_path / "compta-pro-maroc"


def restrict_file_permissions(path: Path, mode: int = 0o600) -> None:
    """Apply Unix owner-only permissions where the platform supports them."""

    if os.name != "nt" and path.exists():
        path.chmod(mode)


def restrict_directory_permissions(path: Path) -> None:
    if os.name != "nt" and path.exists():
        path.chmod(0o700)


def migrate_legacy_data(data_directory: Path) -> None:
    """Copy the old checkout-local data into user storage once, without deleting it."""

    if os.environ.get("COMPTA_DB_PATH"):
        return

    legacy_directory = PROJECT_ROOT / "database"
    legacy_database = legacy_directory / "compta_pro.sqlite3"
    destination_database = data_directory / "compta_pro.sqlite3"
    directory_existed = data_directory.exists()
    data_directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not directory_existed or not os.environ.get("COMPTA_DATA_DIR"):
        restrict_directory_permissions(data_directory)

    if legacy_database.is_file() and not destination_database.exists():
        stage_descriptor, stage_name = tempfile.mkstemp(
            prefix=".migration-",
            suffix=".sqlite3",
            dir=data_directory,
        )
        os.close(stage_descriptor)
        stage = Path(stage_name)
        source: sqlite3.Connection | None = None
        destination: sqlite3.Connection | None = None
        try:
            source = sqlite3.connect(legacy_database, timeout=30.0)
            destination = sqlite3.connect(stage, timeout=30.0)
            source.backup(destination)
            destination.commit()
            if destination is not None:
                destination.close()
                destination = None
            source.close()
            source = None
            os.replace(stage, destination_database)
        except Exception:
            if destination is not None:
                destination.close()
                destination = None
            stage.unlink(missing_ok=True)
            Path(f"{stage}-wal").unlink(missing_ok=True)
            Path(f"{stage}-shm").unlink(missing_ok=True)
            raise
        finally:
            if destination is not None:
                destination.close()
            if source is not None:
                source.close()
        restrict_file_permissions(destination_database)

    legacy_secret = legacy_directory / ".session_secret"
    destination_secret = data_directory / ".session_secret"
    if legacy_secret.is_file() and not destination_secret.exists():
        shutil.copy2(legacy_secret, destination_secret)
        restrict_file_permissions(destination_secret)

    legacy_backups = legacy_directory / "backups"
    destination_backups = data_directory / "backups"
    if legacy_backups.is_dir() and not destination_backups.exists():
        shutil.copytree(legacy_backups, destination_backups)
        restrict_directory_permissions(destination_backups)
        for backup in destination_backups.iterdir():
            if backup.is_file():
                restrict_file_permissions(backup)
