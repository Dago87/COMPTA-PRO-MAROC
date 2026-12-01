"""Parameterized SQLite operations for company dossiers."""

from __future__ import annotations

from datetime import datetime, timezone

from app.database import connection
from app.models.company import CompanyInput


def list_companies() -> list[dict[str, object]]:
    with connection() as db:
        rows = db.execute(
            """
            SELECT id, company_name, legal_form, ice, tax_identifier,
                   commercial_register, professional_tax, address, city,
                   fiscal_year_start, is_active, created_at, updated_at
            FROM companies
            ORDER BY is_active DESC, company_name COLLATE NOCASE, id
            """
        ).fetchall()
    return [dict(row) for row in rows]


def get_company(company_id: int) -> dict[str, object] | None:
    with connection() as db:
        row = db.execute(
            """
            SELECT id, company_name, legal_form, ice, tax_identifier,
                   commercial_register, professional_tax, address, city,
                   fiscal_year_start, is_active, created_at, updated_at
            FROM companies
            WHERE id = ?
            """,
            (company_id,),
        ).fetchone()
    return dict(row) if row is not None else None


def create_company(company: CompanyInput) -> dict[str, object]:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    values = company.model_dump()
    values["fiscal_year_start"] = company.fiscal_year_start.isoformat()

    with connection() as db:
        cursor = db.execute(
            """
            INSERT INTO companies (
                company_name, legal_form, ice, tax_identifier,
                commercial_register, professional_tax, address, city,
                fiscal_year_start, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                values["company_name"],
                values["legal_form"],
                values["ice"],
                values["tax_identifier"],
                values["commercial_register"],
                values["professional_tax"],
                values["address"],
                values["city"],
                values["fiscal_year_start"],
                now,
                now,
            ),
        )
        company_id = cursor.lastrowid

    created = get_company(company_id)
    if created is None:
        raise RuntimeError("The company row was not available after insertion")
    return created


def set_company_active(company_id: int, is_active: bool) -> dict[str, object] | None:
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with connection() as db:
        cursor = db.execute(
            "UPDATE companies SET is_active = ?, updated_at = ? WHERE id = ?",
            (int(is_active), now, company_id),
        )
        if cursor.rowcount == 0:
            return None

    return get_company(company_id)
