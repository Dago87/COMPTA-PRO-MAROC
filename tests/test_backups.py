from __future__ import annotations

import threading
from pathlib import Path

import pytest

from app import database
from app.services import backup_service, company_service
from app.services.backup_service import DatabaseBusyError
from conftest import create_company, csrf_from, setup_admin


def test_local_backup_online_integrity_and_restore(client):
    setup_admin(client)
    create_company(client, company_name="Avant sauvegarde")
    original = backup_service.create_local_backup()
    assert original.is_file()
    assert backup_service.verify_backup(original) == (True, "ok")
    assert not Path(f"{original}-wal").exists()
    assert not Path(f"{original}-shm").exists()

    create_company(client, company_name="Après sauvegarde")
    assert len(company_service.list_companies()) == 2

    safety = backup_service.restore_backup("local", original.name)
    assert safety.is_file()
    assert safety.name.startswith("safety_")
    assert backup_service.verify_backup(database.DATABASE_PATH) == (True, "ok")
    assert [row["company_name"] for row in company_service.list_companies()] == ["Avant sauvegarde"]
    with database.connection() as db:
        assert db.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"


def test_external_copy_is_verified_and_mount_failure_is_not_silently_redirected(
    client, tmp_path, monkeypatch
):
    setup_admin(client)
    create_company(client, company_name="Entreprise USB")
    external_directory = tmp_path / "mounted-usb" / "compta"
    external_directory.mkdir(parents=True)
    backup_service.update_settings(str(external_directory), 30, 12)

    monkeypatch.setattr(backup_service, "_mount_points", lambda: [tmp_path])
    available, mount_message = backup_service.external_destination_status(str(external_directory))
    assert available, mount_message
    result = backup_service.run_manual_backup()
    local = result["local"]
    external = result["external"]
    assert local.is_file()
    assert external is not None, result["external_message"]
    assert external.is_file()
    assert external.parent == external_directory
    assert backup_service.verify_backup(external) == (True, "ok")
    assert external.read_bytes() == local.read_bytes()

    external_before = set(external_directory.iterdir())
    monkeypatch.setattr(backup_service, "_mount_points", lambda: [])
    unavailable_result = backup_service.run_manual_backup()
    assert unavailable_result["external"] is None
    assert "n’est pas monté" in unavailable_result["external_message"]
    assert set(external_directory.iterdir()) == external_before


def test_restore_is_refused_while_another_thread_holds_database_lock(client):
    setup_admin(client)
    create_company(client, company_name="Dossier conservé")
    backup = backup_service.create_local_backup()
    locked = threading.Event()
    release = threading.Event()

    def hold_lock() -> None:
        with database.DATABASE_LOCK:
            locked.set()
            release.wait(timeout=5)

    worker = threading.Thread(target=hold_lock)
    worker.start()
    assert locked.wait(timeout=3)
    try:
        with pytest.raises(DatabaseBusyError, match="utilise la base de données"):
            backup_service.restore_backup("local", backup.name)
    finally:
        release.set()
        worker.join(timeout=5)
    assert not worker.is_alive()


def test_corrupt_backup_fails_integrity_verification(client, tmp_path):
    setup_admin(client)
    corrupt = tmp_path / "corrupt.sqlite3"
    corrupt.write_bytes(b"not a sqlite database")
    valid, message = backup_service.verify_backup(corrupt)
    assert not valid
    assert message


def test_backup_page_and_explicit_restore_confirmation(client):
    setup_admin(client)
    create_company(client, company_name="État sauvegardé")
    backup = backup_service.create_local_backup()
    create_company(client, company_name="État après sauvegarde")

    page = client.get("/backups")
    assert page.status_code == 200
    assert "DERNIÈRE SAUVEGARDE LOCALE" in page.text
    assert "Historique local" in page.text
    assert backup.name in page.text
    assert "Conservation USB (mois)" in page.text

    rejected = client.post(
        f"/backups/local/{backup.name}/restore",
        data={"csrf_token": csrf_from(page), "confirmation": "oui"},
        follow_redirects=False,
    )
    assert rejected.status_code == 303
    assert len(company_service.list_companies()) == 2

    page = client.get("/backups")
    restored = client.post(
        f"/backups/local/{backup.name}/restore",
        data={"csrf_token": csrf_from(page), "confirmation": "RESTAURER"},
        follow_redirects=False,
    )
    assert restored.status_code == 303
    assert [row["company_name"] for row in company_service.list_companies()] == ["État sauvegardé"]
