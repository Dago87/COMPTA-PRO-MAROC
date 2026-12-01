"""Single administrator account setup and authentication."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from app.database import connection
from app.security import hash_password, verify_password


MINIMUM_PASSWORD_LENGTH = 12


class AdministratorAlreadyConfigured(Exception):
    """Raised when first-run setup has already been completed."""


def administrator_exists() -> bool:
    with connection() as db:
        return db.execute("SELECT 1 FROM administrator WHERE id = 1").fetchone() is not None


def configure_administrator(password: str) -> None:
    if len(password) < MINIMUM_PASSWORD_LENGTH:
        raise ValueError(f"Le mot de passe doit contenir au moins {MINIMUM_PASSWORD_LENGTH} caractères.")

    encoded = hash_password(password)
    with connection() as db:
        db.execute("BEGIN IMMEDIATE")
        if db.execute("SELECT 1 FROM administrator WHERE id = 1").fetchone() is not None:
            raise AdministratorAlreadyConfigured
        db.execute(
            "INSERT INTO administrator (id, username, password_hash, created_at) VALUES (1, ?, ?, ?)",
            ("comptable", encoded, datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )


def authenticate_administrator(password: str) -> bool:
    with connection() as db:
        row = db.execute(
            "SELECT password_hash FROM administrator WHERE id = 1 AND username = ?",
            ("comptable",),
        ).fetchone()
    if row is None:
        return False
    return verify_password(password, str(row["password_hash"]))
