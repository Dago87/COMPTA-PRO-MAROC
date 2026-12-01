"""SQLite online backups, external-disk copies, verification and restore."""

from __future__ import annotations

import logging
import os
import re
import shutil
import sqlite3
import sys
import tempfile
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path, PureWindowsPath
from typing import Iterator

from app import database
from app.config import local_backup_directory
from app.paths import restrict_directory_permissions, restrict_file_permissions


logger = logging.getLogger(__name__)
_BACKUP_NAME = re.compile(r"^(?:compta|safety)_\d{8}T\d{12}Z\.sqlite3$")
_MONTH = re.compile(r"^compta_(\d{6})\d{2}T\d{12}Z\.sqlite3$")
_DAY = re.compile(r"^compta_(\d{8})T\d{12}Z\.sqlite3$")


class BackupError(Exception):
    """Raised when a backup or restore operation cannot be completed safely."""


class DatabaseBusyError(BackupError):
    """Raised when a restore overlaps an active database operation."""


class InvalidBackupError(BackupError):
    """Raised when a selected backup is invalid or not in a managed location."""


def _timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def _record_event(
    location: str,
    *,
    status: str,
    file_name: str | None = None,
    size_bytes: int | None = None,
    verified: bool = False,
    message: str | None = None,
) -> None:
    with database.connection() as db:
        db.execute(
            """INSERT INTO backup_events
               (created_at, location, file_name, status, size_bytes, verified, message)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                location,
                file_name,
                status,
                size_bytes,
                int(verified),
                message,
            ),
        )


def _record_event_safely(location: str, **kwargs: object) -> None:
    try:
        _record_event(location, **kwargs)  # type: ignore[arg-type]
    except sqlite3.Error:
        logger.exception("Impossible d’enregistrer le résultat de sauvegarde (%s)", location)


def get_settings() -> dict[str, object]:
    with database.connection() as db:
        row = db.execute(
            "SELECT external_directory, local_retention, external_retention FROM backup_settings WHERE id = 1"
        ).fetchone()
    if row is None:
        return {"external_directory": None, "local_retention": 30, "external_retention": 12}
    return dict(row)


def update_settings(
    external_directory: str | None,
    local_retention: int,
    external_retention: int,
) -> dict[str, object]:
    if not 1 <= local_retention <= 365:
        raise ValueError("La conservation locale doit être comprise entre 1 et 365 sauvegardes quotidiennes.")
    if not 1 <= external_retention <= 120:
        raise ValueError("La conservation externe doit être comprise entre 1 et 120 sauvegardes mensuelles.")
    normalized_directory: str | None = None
    if external_directory and external_directory.strip():
        candidate = Path(external_directory.strip()).expanduser()
        if not candidate.is_absolute() or candidate == Path(candidate.anchor):
            raise ValueError("Le dossier externe doit être un chemin absolu autre que la racine du système.")
        normalized_directory = str(candidate)

    with database.connection() as db:
        db.execute(
            """UPDATE backup_settings
               SET external_directory = ?, local_retention = ?, external_retention = ?
               WHERE id = 1""",
            (normalized_directory, local_retention, external_retention),
        )
    return get_settings()


def _integrity_check(path: Path) -> tuple[bool, str]:
    if not path.is_file() or path.stat().st_size == 0:
        return False, "Fichier absent ou vide"
    uri = f"{path.resolve().as_uri()}?mode=ro"
    db: sqlite3.Connection | None = None
    try:
        db = sqlite3.connect(uri, uri=True, timeout=5.0)
        db.execute("PRAGMA busy_timeout = 5000")
        result = db.execute("PRAGMA integrity_check").fetchone()
        if result is None or result[0] != "ok":
            return False, str(result[0] if result else "aucun résultat")
        tables = {
            row[0]
            for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall()
        }
        if "companies" not in tables:
            return False, "Table companies absente"
    except sqlite3.Error as exc:
        return False, str(exc)
    finally:
        if db is not None:
            db.close()
    return True, "ok"


def verify_backup(path: Path) -> tuple[bool, str]:
    return _integrity_check(path)


def _online_backup(source_path: Path, destination_path: Path) -> None:
    source = database._connect(source_path, timeout=30.0)
    target: sqlite3.Connection | None = None
    try:
        target = sqlite3.connect(destination_path, timeout=30.0)
        source.backup(target, pages=256, sleep=0.05)
        target.commit()
        checkpoint = target.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if checkpoint is not None and int(checkpoint[0]) != 0:
            raise BackupError("Le journal WAL temporaire n’a pas pu être entièrement intégré à la sauvegarde.")
        mode = target.execute("PRAGMA journal_mode = DELETE").fetchone()
        if mode is None or str(mode[0]).lower() != "delete":
            raise BackupError("Impossible de rendre le fichier de sauvegarde autonome.")
    finally:
        if target is not None:
            target.close()
        source.close()
        Path(f"{destination_path}-wal").unlink(missing_ok=True)
        Path(f"{destination_path}-shm").unlink(missing_ok=True)


def _timestamped_backup(source_path: Path, directory: Path, prefix: str) -> Path:
    directory_existed = directory.exists()
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not directory_existed:
        restrict_directory_permissions(directory)
    descriptor, temporary_name = tempfile.mkstemp(prefix=".backup-", suffix=".sqlite3", dir=directory)
    os.close(descriptor)
    temporary = Path(temporary_name)
    destination = directory / f"{prefix}_{_timestamp()}.sqlite3"
    try:
        _online_backup(source_path, temporary)
        valid, detail = verify_backup(temporary)
        if not valid:
            raise BackupError(f"La sauvegarde créée n’est pas intègre : {detail}")
        restrict_file_permissions(temporary)
        os.replace(temporary, destination)
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
    return destination


def _prune_local(directory: Path, keep_daily: int) -> None:
    files = sorted(
        (path for path in directory.glob("compta_*.sqlite3") if _BACKUP_NAME.fullmatch(path.name)),
        key=lambda path: path.stat().st_mtime_ns,
        reverse=True,
    )
    days: set[str] = set()
    for path in files:
        match = _DAY.fullmatch(path.name)
        if match is None:
            continue
        day = match.group(1)
        if day in days or len(days) >= keep_daily:
            path.unlink(missing_ok=True)
            _forget_event("local", path.name)
        else:
            days.add(day)

    safety = sorted(
        (path for path in directory.glob("safety_*.sqlite3") if _BACKUP_NAME.fullmatch(path.name)),
        key=lambda path: path.stat().st_mtime_ns,
        reverse=True,
    )
    for path in safety[5:]:
        path.unlink(missing_ok=True)
        _forget_event("local", path.name)


def _prune_external(directory: Path, keep_monthly: int, *, directory_fd: int) -> None:
    names = os.listdir(directory_fd) if directory_fd >= 0 else os.listdir(directory)
    files = sorted(
        (
            directory / name
            for name in names
            if name.startswith("compta_") and _BACKUP_NAME.fullmatch(name)
        ),
        key=lambda path: path.stat().st_mtime_ns,
        reverse=True,
    )
    months: set[str] = set()
    for path in files:
        match = _MONTH.fullmatch(path.name)
        if match is None:
            continue
        month = match.group(1)
        if month in months or len(months) >= keep_monthly:
            if directory_fd >= 0:
                os.unlink(path.name, dir_fd=directory_fd)
            else:
                path.unlink(missing_ok=True)
            _forget_event("external", path.name)
        else:
            months.add(month)


def create_local_backup() -> Path:
    settings = get_settings()
    directory = local_backup_directory()
    destination: Path | None = None
    try:
        with database.DATABASE_LOCK:
            destination = _timestamped_backup(database.DATABASE_PATH, directory, "compta")
        _prune_local(directory, int(settings["local_retention"]))
        valid, detail = verify_backup(destination)
        if not valid:
            raise BackupError(f"La vérification de la sauvegarde locale a échoué : {detail}")
        _record_event_safely(
            "local",
            status="success",
            file_name=destination.name,
            size_bytes=destination.stat().st_size,
            verified=True,
            message="Sauvegarde locale vérifiée",
        )
        return destination
    except Exception as exc:
        _record_event_safely("local", status="failure", file_name=destination.name if destination else None, message=str(exc))
        raise


def _mount_points() -> list[Path]:
    if os.name == "nt":
        try:
            import ctypes

            drives = ctypes.windll.kernel32.GetLogicalDrives()
            return [
                Path(f"{chr(65 + index)}:\\")
                for index in range(26)
                if drives & (1 << index)
            ]
        except (AttributeError, OSError):
            return []

    if sys.platform == "darwin":
        volumes = Path("/Volumes")
        try:
            return [path for path in volumes.iterdir() if path.is_dir()]
        except OSError:
            return []

    mountinfo = Path("/proc/self/mountinfo")
    if not mountinfo.is_file():
        return []
    mounts: list[Path] = []
    try:
        for line in mountinfo.read_text(encoding="utf-8").splitlines():
            fields = line.split(" - ", maxsplit=1)[0].split()
            if len(fields) < 5:
                continue
            mount_path = fields[4]
            for escaped, actual in (("\\040", " "), ("\\011", "\t"), ("\\134", "\\")):
                mount_path = mount_path.replace(escaped, actual)
            path = Path(mount_path)
            if path != Path("/"):
                mounts.append(path)
    except OSError:
        return []
    return mounts


@contextmanager
def _open_external_destination(directory: str | Path | None) -> Iterator[tuple[Path, int, Path]]:
    if not directory:
        raise BackupError("Aucun dossier externe configuré.")
    candidate = Path(directory).expanduser().resolve()
    if candidate == Path(candidate.anchor):
        raise BackupError("Le dossier externe doit se trouver sous un répertoire de stockage.")
    mounts = _mount_points()
    mount = max(
        (path for path in mounts if candidate == path or path in candidate.parents),
        key=lambda path: len(path.parts),
        default=None,
    )
    if mount is None:
        raise BackupError("Le support externe configuré n’est pas monté. Aucune copie externe n’a été effectuée.")

    if os.name == "nt":
        try:
            if not mount.is_dir():
                raise BackupError("Le support externe configuré n’est pas monté. Aucune copie externe n’a été effectuée.")
            existing = candidate
            while not existing.exists() and existing != existing.parent:
                existing = existing.parent
            if not existing.is_dir() or not os.access(existing, os.W_OK):
                raise BackupError("Le point de montage externe n’est pas accessible en écriture.")
            candidate.mkdir(parents=True, exist_ok=True)
            if os.stat(candidate).st_dev != os.stat(mount).st_dev:
                raise BackupError("Le dossier configuré ne se trouve pas sur le support monté.")
            if not any(path == mount for path in _mount_points()):
                raise BackupError("Le support externe a été déconnecté. Aucune copie externe n’a été effectuée.")
            with tempfile.NamedTemporaryFile(prefix=".compta-test-", dir=candidate, delete=True):
                pass
            yield candidate, -1, mount
        except BackupError:
            raise
        except OSError as exc:
            raise BackupError(f"Le dossier externe n’est pas disponible en écriture : {exc}") from exc
        return

    mount_fd: int | None = None
    destination_fd: int | None = None
    try:
        mount_fd = os.open(mount, os.O_RDONLY | os.O_DIRECTORY)
        if mount not in _mount_points():
            raise BackupError("Le support externe a été déconnecté. Aucune copie externe n’a été effectuée.")

        existing = candidate
        while not existing.exists() and existing != existing.parent:
            existing = existing.parent
        if not existing.is_dir() or not os.access(existing, os.W_OK):
            raise BackupError("Le point de montage externe n’est pas accessible en écriture.")
        candidate.mkdir(parents=True, exist_ok=True)
        destination_fd = os.open(candidate, os.O_RDONLY | os.O_DIRECTORY)
        if os.fstat(destination_fd).st_dev != os.fstat(mount_fd).st_dev:
            raise BackupError("Le dossier configuré ne se trouve pas sur le support monté.")
        if mount not in _mount_points():
            raise BackupError("Le support externe a été déconnecté. Aucune copie externe n’a été effectuée.")

        probe_name = f".compta-test-{uuid.uuid4().hex}"
        probe_fd = os.open(
            probe_name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
            dir_fd=destination_fd,
        )
        os.close(probe_fd)
        os.unlink(probe_name, dir_fd=destination_fd)
        yield candidate, destination_fd, mount
    except OSError as exc:
        raise BackupError(f"Le dossier externe n’est pas disponible en écriture : {exc}") from exc
    finally:
        if destination_fd is not None:
            os.close(destination_fd)
        if mount_fd is not None:
            os.close(mount_fd)


def external_destination_status(directory: str | Path | None) -> tuple[bool, str]:
    try:
        with _open_external_destination(directory) as (_, _, mount):
            return True, f"Support monté et accessible ({mount})."
    except BackupError as exc:
        return False, str(exc)


def create_external_backup(source_path: Path) -> Path:
    settings = get_settings()
    configured = settings.get("external_directory")
    valid, detail = verify_backup(source_path)
    if not valid:
        raise InvalidBackupError(f"La sauvegarde locale à copier n’est pas intègre : {detail}")

    with _open_external_destination(str(configured) if configured else None) as (
        directory,
        directory_fd,
        _mount,
    ):
        destination = directory / source_path.name
        temporary_name = f".{source_path.name}.{uuid.uuid4().hex}.tmp"
        temporary_path = directory / temporary_name
        final_created = False
        try:
            if directory_fd >= 0:
                destination_fd = os.open(
                    temporary_name,
                    os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                    0o600,
                    dir_fd=directory_fd,
                )
                target_context = os.fdopen(destination_fd, "wb")
            else:
                target_context = temporary_path.open("xb")
            with target_context as target, source_path.open("rb") as source:
                shutil.copyfileobj(source, target, length=1024 * 1024)
                target.flush()
                os.fsync(target.fileno())

            valid, detail = verify_backup(temporary_path)
            if not valid:
                raise BackupError(f"La copie externe n’est pas intègre : {detail}")
            if directory_fd >= 0:
                os.replace(
                    temporary_name,
                    destination.name,
                    src_dir_fd=directory_fd,
                    dst_dir_fd=directory_fd,
                )
            else:
                os.replace(temporary_path, destination)
            final_created = True
            valid, detail = verify_backup(destination)
            if not valid:
                raise BackupError(f"La copie externe n’est pas intègre : {detail}")
            size_bytes = destination.stat().st_size
            _prune_external(directory, int(settings["external_retention"]), directory_fd=directory_fd)
        except Exception:
            if directory_fd >= 0:
                try:
                    os.unlink(temporary_name, dir_fd=directory_fd)
                except FileNotFoundError:
                    pass
            else:
                temporary_path.unlink(missing_ok=True)
            if final_created:
                if directory_fd >= 0:
                    try:
                        os.unlink(destination.name, dir_fd=directory_fd)
                    except FileNotFoundError:
                        pass
                else:
                    destination.unlink(missing_ok=True)
            raise

    _record_event_safely(
        "external",
        status="success",
        file_name=destination.name,
        size_bytes=size_bytes,
        verified=True,
        message="Copie externe vérifiée",
    )
    return destination


def run_backup(*, force_external: bool = False) -> dict[str, object]:
    result: dict[str, object] = {"local": None, "external": None, "external_message": None}
    local_file = create_local_backup()
    result["local"] = local_file
    settings = get_settings()
    configured = settings.get("external_directory")
    if not configured:
        result["external_message"] = "Aucun dossier externe configuré."
        return result

    if not force_external:
        current_month = datetime.now(timezone.utc).strftime("%Y%m")
        try:
            with _open_external_destination(str(configured)) as (destination, directory_fd, _mount):
                directory_names = os.listdir(directory_fd) if directory_fd >= 0 else os.listdir(destination)
                has_this_month = any(
                    (match := _MONTH.fullmatch(name)) and match.group(1) == current_month
                    for name in directory_names
                )
        except BackupError as exc:
            result["external_message"] = str(exc)
            _record_event_safely("external", status="failure", message=str(exc))
            return result
        if has_this_month:
            result["external_message"] = "Une sauvegarde externe vérifiée existe déjà pour ce mois."
            return result

    try:
        result["external"] = create_external_backup(local_file)
        result["external_message"] = "Copie externe vérifiée."
    except Exception as exc:
        result["external_message"] = str(exc)
        _record_event_safely("external", status="failure", message=str(exc))
    return result


def _forget_event(location: str, file_name: str) -> None:
    try:
        with database.connection() as db:
            db.execute("DELETE FROM backup_events WHERE location = ? AND file_name = ?", (location, file_name))
    except sqlite3.Error:
        logger.exception("Impossible de mettre à jour l’historique après rétention (%s)", file_name)


def run_scheduled_backup() -> dict[str, object]:
    return run_backup(force_external=False)


def run_manual_backup() -> dict[str, object]:
    return run_backup(force_external=True)


def backup_history(location: str) -> list[dict[str, object]]:
    if location == "local":
        directory = local_backup_directory()
        directory_available = directory.is_dir()
    elif location == "external":
        configured = get_settings().get("external_directory")
        directory_available = False
        directory = Path("/")
        if configured:
            directory_available, _ = external_destination_status(str(configured))
            if directory_available:
                directory = Path(str(configured)).expanduser().resolve()
    else:
        raise ValueError("Emplacement de sauvegarde invalide")

    history: list[dict[str, object]] = []
    if directory_available and directory.is_dir():
        for path in directory.iterdir():
            if not path.is_file() or not _BACKUP_NAME.fullmatch(path.name):
                continue
            valid, detail = verify_backup(path)
            try:
                modified = datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc)
                size = path.stat().st_size
            except OSError:
                modified = datetime.fromtimestamp(0, tz=timezone.utc)
                size = 0
            history.append(
                {
                    "file_name": path.name,
                    "location": location,
                    "modified_at": modified,
                    "size_bytes": size,
                    "verified": valid,
                    "verification_message": "Vérifiée" if valid else f"Échec : {detail}",
                    "restore_available": valid,
                }
            )

    with database.connection() as db:
        rows = db.execute(
            """SELECT created_at, file_name, status, size_bytes, verified, message
               FROM backup_events WHERE location = ? ORDER BY created_at DESC, id DESC LIMIT 20""",
            (location,),
        ).fetchall()
    indexed = {item["file_name"]: item for item in history if item["file_name"]}
    disconnected_months: set[str] = set()
    for row in rows:
        if row["file_name"] in indexed:
            indexed[row["file_name"]]["event_status"] = row["status"]
        elif row["status"] == "failure" or (location == "external" and not directory_available and row["status"] == "success"):
            try:
                when = datetime.fromisoformat(row["created_at"])
            except ValueError:
                when = datetime.fromtimestamp(0, tz=timezone.utc)
            if row["status"] == "success" and location == "external":
                month = when.strftime("%Y%m")
                if month in disconnected_months:
                    continue
                disconnected_months.add(month)
            history.append(
                {
                    "file_name": row["file_name"] or "—",
                    "location": location,
                    "modified_at": when,
                    "size_bytes": row["size_bytes"] or 0,
                    "verified": bool(row["verified"]) if row["status"] == "success" else False,
                    "verification_message": (
                        "Vérifiée lors de la copie; support déconnecté"
                        if row["status"] == "success" and row["verified"]
                        else row["message"] or "Échec de sauvegarde"
                    ),
                    "event_status": row["status"],
                    "restore_available": False,
                }
            )
    history.sort(key=lambda item: item["modified_at"], reverse=True)
    return history


def latest_successful_event(location: str) -> dict[str, object] | None:
    with database.connection() as db:
        row = db.execute(
            """SELECT created_at, file_name, size_bytes, verified, message
               FROM backup_events
               WHERE location = ? AND status = 'success' AND verified = 1
               ORDER BY created_at DESC, id DESC LIMIT 1""",
            (location,),
        ).fetchone()
    if row is None:
        return None
    try:
        modified_at = datetime.fromisoformat(row["created_at"])
    except ValueError:
        modified_at = datetime.fromtimestamp(0, tz=timezone.utc)
    return {
        "modified_at": modified_at,
        "file_name": row["file_name"],
        "size_bytes": row["size_bytes"],
        "verified": True,
    }


def _managed_backup_path(location: str, file_name: str) -> Path:
    if (
        not _BACKUP_NAME.fullmatch(file_name)
        or Path(file_name).name != file_name
        or PureWindowsPath(file_name).name != file_name
    ):
        raise InvalidBackupError("Nom de sauvegarde invalide.")
    if location == "local":
        directory = local_backup_directory()
    elif location == "external":
        configured = get_settings().get("external_directory")
        available, message = external_destination_status(str(configured) if configured else None)
        if not available:
            raise InvalidBackupError(message)
        directory = Path(str(configured)).expanduser().resolve()
    else:
        raise InvalidBackupError("Emplacement de sauvegarde invalide.")
    candidate = (directory / file_name).resolve()
    if candidate.parent != directory.resolve():
        raise InvalidBackupError("Le fichier sélectionné est en dehors du dossier de sauvegarde.")
    return candidate


def _copy_database_to_stage(source: Path, target: Path) -> None:
    shutil.copy2(source, target)
    restrict_file_permissions(target)
    db = sqlite3.connect(target, timeout=10.0)
    try:
        db.execute("PRAGMA journal_mode = WAL")
        checkpoint = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
        if checkpoint is not None and int(checkpoint[0]) != 0:
            raise BackupError("Le journal WAL temporaire n’a pas pu être fermé.")
        db.execute("PRAGMA journal_mode = DELETE")
    finally:
        db.close()


def _replace_database_file(stage: Path, database_path: Path) -> None:
    try:
        os.replace(stage, database_path)
    except PermissionError as exc:
        raise BackupError(
            "Le fichier de base ne peut pas être remplacé. Fermez les autres instances et vérifiez les droits d’écriture."
        ) from exc


def _safety_backup() -> Path:
    directory = local_backup_directory()
    with database.DATABASE_LOCK:
        destination = _timestamped_backup(database.DATABASE_PATH, directory, "safety")
    _prune_local(directory, int(get_settings()["local_retention"]))
    return destination


def restore_backup(location: str, file_name: str) -> Path:
    if not database.DATABASE_LOCK.acquire(blocking=False):
        raise DatabaseBusyError("Une opération utilise la base de données. Réessayez lorsque les écritures seront terminées.")

    database_path = database.DATABASE_PATH
    stage: Path | None = None
    safety: Path | None = None
    restored = False
    try:
        selected = _managed_backup_path(location, file_name)
        valid, detail = verify_backup(selected)
        if not valid:
            raise InvalidBackupError(f"La sauvegarde sélectionnée est invalide : {detail}")
        valid, detail = verify_backup(selected)
        if not valid:
            raise InvalidBackupError(f"La sauvegarde sélectionnée a changé ou est invalide : {detail}")

        safety = _timestamped_backup(database_path, local_backup_directory(), "safety")
        stage_fd, stage_name = tempfile.mkstemp(prefix=".restore-", suffix=".sqlite3", dir=database_path.parent)
        os.close(stage_fd)
        stage = Path(stage_name)
        _copy_database_to_stage(selected, stage)
        valid, detail = verify_backup(stage)
        if not valid:
            raise InvalidBackupError(f"La copie temporaire n’est pas intègre : {detail}")

        current = database._connect(database_path, timeout=0.0)
        try:
            current.execute("PRAGMA busy_timeout = 0")
            checkpoint = current.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
            if checkpoint is not None and int(checkpoint[0]) != 0:
                raise DatabaseBusyError("Une écriture SQLite est encore active. La restauration est annulée.")
            mode = current.execute("PRAGMA journal_mode = DELETE").fetchone()
            if mode is None or str(mode[0]).lower() != "delete":
                raise DatabaseBusyError("Impossible de fermer le journal WAL avant la restauration.")
        finally:
            current.close()

        Path(f"{database_path}-wal").unlink(missing_ok=True)
        Path(f"{database_path}-shm").unlink(missing_ok=True)
        _replace_database_file(stage, database_path)
        stage = None
        Path(f"{database_path}-wal").unlink(missing_ok=True)
        Path(f"{database_path}-shm").unlink(missing_ok=True)
        database.initialize_database()
        valid, detail = verify_backup(database_path)
        if not valid:
            raise BackupError(f"La base restaurée a échoué au contrôle d’intégrité : {detail}")
        restored = True
    except Exception:
        if not restored and safety is not None and safety.exists():
            try:
                recovery_fd, recovery_name = tempfile.mkstemp(
                    prefix=".recovery-", suffix=".sqlite3", dir=database_path.parent
                )
                os.close(recovery_fd)
                recovery = Path(recovery_name)
                _copy_database_to_stage(safety, recovery)
                Path(f"{database_path}-wal").unlink(missing_ok=True)
                Path(f"{database_path}-shm").unlink(missing_ok=True)
                _replace_database_file(recovery, database_path)
                Path(f"{database_path}-wal").unlink(missing_ok=True)
                Path(f"{database_path}-shm").unlink(missing_ok=True)
                database.initialize_database()
            except Exception:
                logger.exception("La récupération automatique depuis la sauvegarde de sécurité a échoué")
            raise
        raise
    finally:
        if stage is not None:
            stage.unlink(missing_ok=True)
        database.DATABASE_LOCK.release()

    if safety is None:
        raise BackupError("La sauvegarde de sécurité n’a pas été créée.")
    _record_event_safely(
        "local",
        status="success",
        file_name=safety.name,
        size_bytes=safety.stat().st_size,
        verified=True,
        message="Sauvegarde de sécurité créée avant restauration",
    )
    return safety
