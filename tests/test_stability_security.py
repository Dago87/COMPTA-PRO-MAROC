from __future__ import annotations

import sqlite3
import asyncio
from pathlib import Path

import pytest
from starlette.requests import Request

from app import database
from app.security import verify_password
from app.main import app
from app.middleware import LocalOnlyAuthenticationMiddleware
from app.services import auth_service, backup_service, company_service
from conftest import PASSWORD, csrf_from, create_company, login, setup_admin


def test_startup_initializes_database_and_wal(client):
    response = client.get("/companies", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].startswith("/setup")
    assert database.DATABASE_PATH.is_file()
    with database.connection() as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        assert {"companies", "administrator", "backup_settings", "backup_events"} <= tables
        assert db.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert db.execute("PRAGMA busy_timeout").fetchone()[0] == 30000


def test_schema_upgrade_preserves_an_existing_company_dossier(tmp_path, monkeypatch):
    legacy_path = tmp_path / "legacy.sqlite3"
    legacy = sqlite3.connect(legacy_path)
    try:
        legacy.executescript(
            """CREATE TABLE companies (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   company_name TEXT NOT NULL,
                   legal_form TEXT NOT NULL,
                   ice TEXT,
                   tax_identifier TEXT,
                   commercial_register TEXT,
                   professional_tax TEXT,
                   address TEXT,
                   city TEXT,
                   fiscal_year_start TEXT NOT NULL,
                   is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
                   created_at TEXT NOT NULL,
                   updated_at TEXT NOT NULL
               );
               CREATE TRIGGER prevent_company_dossier_deletion
               BEFORE DELETE ON companies BEGIN
                   SELECT RAISE(ABORT, 'Accounting dossiers cannot be deleted');
               END;
               INSERT INTO companies
                   (company_name, legal_form, ice, fiscal_year_start, created_at, updated_at)
               VALUES ('Dossier existant', 'SARL', '000123', '2026-01-01', '2026-01-01', '2026-01-01');"""
        )
    finally:
        legacy.close()
    monkeypatch.setattr(database, "DATABASE_PATH", legacy_path)
    database.initialize_database()
    with database.connection() as db:
        existing = db.execute("SELECT company_name, ice FROM companies WHERE id = 1").fetchone()
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert tuple(existing) == ("Dossier existant", "000123")
    assert {"administrator", "backup_settings", "backup_events"} <= tables


def test_normal_startup_schedules_a_verified_local_backup(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "database" / "startup.sqlite3")
    backup_directory = tmp_path / "scheduled-backups"
    monkeypatch.setenv("COMPTA_LOCAL_BACKUP_DIR", str(backup_directory))
    app.state.testing = False

    async def run_lifespan():
        async with app.router.lifespan_context(app):
            for _ in range(100):
                files = list(backup_directory.glob("compta_*.sqlite3")) if backup_directory.exists() else []
                if files:
                    break
                await asyncio.sleep(0.05)
            assert files, "the startup scheduler did not create its first local backup"
            assert backup_service.verify_backup(files[0]) == (True, "ok")
            assert not Path(f"{files[0]}-wal").exists()

    asyncio.run(run_lifespan())


def test_first_run_setup_hashes_password_and_local_login_logout(client):
    setup_admin(client)
    assert auth_service.administrator_exists()
    with database.connection() as db:
        encoded = db.execute("SELECT password_hash FROM administrator WHERE id = 1").fetchone()[0]
    assert PASSWORD not in encoded
    assert encoded.startswith("scrypt$")
    assert verify_password(PASSWORD, encoded)
    assert not verify_password("wrong-password", encoded)

    logout = client.get("/companies", follow_redirects=False)
    assert logout.status_code == 200
    assert client.cookies.get("compta_pro_session")
    form = client.get("/companies/new")
    response = client.post("/logout", data={"csrf_token": csrf_from(form)}, follow_redirects=False)
    assert response.status_code == 303
    assert client.get("/companies", follow_redirects=False).headers["location"].startswith("/login")
    login(client)
    assert client.get("/companies").status_code == 200


def test_password_setup_validation_and_setup_is_one_time(client):
    page = client.get("/setup")
    short = client.post(
        "/setup",
        data={"csrf_token": csrf_from(page), "password": "short", "password_confirmation": "short"},
    )
    assert short.status_code == 422
    setup_admin(client)
    repeated = client.get("/setup", follow_redirects=False)
    assert repeated.status_code == 303
    assert repeated.headers["location"] == "/login"


def test_company_registration_validation_and_identifier_text_preservation(client):
    setup_admin(client)
    values = create_company(client)
    company = company_service.list_companies()[0]
    assert company["ice"] == values["ice"]
    assert company["tax_identifier"] == values["tax_identifier"]
    assert company["commercial_register"] == values["commercial_register"]
    assert company["professional_tax"] == values["professional_tax"]

    page = client.get("/companies/new")
    invalid = client.post(
        "/companies",
        data={"csrf_token": csrf_from(page), "company_name": "   ", "legal_form": "SARL", "fiscal_year_start": "2026-01-01"},
    )
    assert invalid.status_code == 422
    assert len(company_service.list_companies()) == 1


def test_company_listing_selection_activation_and_deactivation(client):
    setup_admin(client)
    create_company(client, company_name="Alpha")
    first = company_service.list_companies()[0]
    create_company(client, company_name="Beta")
    page = client.get("/companies")
    assert "Alpha" in page.text and "Beta" in page.text

    response = client.post(
        f"/companies/{first['id']}/select",
        data={"csrf_token": csrf_from(page)},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert client.get("/companies").text.count("Dossier sélectionné") == 1

    page = client.get("/companies")
    deactivated = client.post(
        f"/companies/{first['id']}/deactivate",
        data={"csrf_token": csrf_from(page)},
        follow_redirects=False,
    )
    assert deactivated.status_code == 303
    assert client.get("/companies").text.find("Aucun dossier sélectionné") >= 0
    assert company_service.get_company(first["id"])["is_active"] == 0

    page = client.get("/companies")
    activated = client.post(
        f"/companies/{first['id']}/activate",
        data={"csrf_token": csrf_from(page)},
        follow_redirects=False,
    )
    assert activated.status_code == 303
    assert company_service.get_company(first["id"])["is_active"] == 1


def test_open_dossier_selects_company_and_shows_its_company_file(client):
    setup_admin(client)
    values = create_company(client, company_name="Dossier Atlas", ice="001234567000089")
    company = company_service.list_companies()[0]
    listing = client.get("/companies")

    assert "Ouvrir le dossier" in listing.text
    response = client.post(
        f"/companies/{company['id']}/open",
        data={"csrf_token": csrf_from(listing)},
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == f"/companies/{company['id']}"
    dossier_page = client.get(response.headers["location"])
    assert dossier_page.status_code == 200
    assert "Informations de l’entreprise" in dossier_page.text
    assert values["ice"] in dossier_page.text
    assert "Dossier actif" in dossier_page.text
    assert '<a class="active-company-name"' in dossier_page.text


def test_csrf_is_required_and_permanent_company_deletion_is_blocked(client):
    setup_admin(client)
    create_company(client)
    page = client.get("/companies/new")
    values = {"company_name": "Rejected", "legal_form": "SARL", "fiscal_year_start": "2026-01-01"}
    missing_token = client.post("/companies", data=values)
    assert missing_token.status_code == 403

    company_id = company_service.list_companies()[0]["id"]
    with pytest.raises(sqlite3.IntegrityError, match="Accounting dossiers cannot be deleted"):
        with database.connection() as db:
            db.execute("DELETE FROM companies WHERE id = ?", (company_id,))
    assert company_service.get_company(company_id) is not None


def test_active_dossier_is_session_scoped(client):
    setup_admin(client)
    create_company(client, company_name="Dossier A")
    company_a = company_service.list_companies()[0]
    create_company(client, company_name="Dossier B")
    company_b = next(item for item in company_service.list_companies() if item["company_name"] == "Dossier B")

    other = client.new_session()
    login(other)
    first_page = client.get("/companies")
    client.post(f"/companies/{company_a['id']}/select", data={"csrf_token": csrf_from(first_page)})
    second_page = other.get("/companies")
    other.post(f"/companies/{company_b['id']}/select", data={"csrf_token": csrf_from(second_page)})
    first_html = client.get("/companies").text
    second_html = other.get("/companies").text
    assert f'<a class="active-company-name" href="/companies/{company_a["id"]}" title="Ouvrir le dossier actif">Dossier A' in first_html
    assert f'<a class="active-company-name" href="/companies/{company_b["id"]}" title="Ouvrir le dossier actif">Dossier B' in second_html


def test_security_boundary_rejects_non_loopback_clients(client):
    scope = {
        "type": "http",
        "method": "GET",
        "path": "/setup",
        "headers": [],
        "client": ("192.0.2.8", 5000),
        "server": ("example.test", 80),
        "scheme": "http",
        "query_string": b"",
        "app": app,
    }
    middleware = LocalOnlyAuthenticationMiddleware(app)

    async def call_next(_request):
        raise AssertionError("A non-loopback request must not reach the route")

    response = asyncio.run(middleware.dispatch(Request(scope), call_next))
    assert response.status_code == 403
