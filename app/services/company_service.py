"""Company dossier operations and lifecycle rules."""

from __future__ import annotations

from app.models.company import CompanyInput
from app.repositories import company_repository


class CompanyNotFoundError(Exception):
    """Raised when a requested company ID does not exist."""


class InactiveCompanyError(Exception):
    """Raised when an inactive company is selected as the active dossier."""


def list_companies() -> list[dict[str, object]]:
    return company_repository.list_companies()


def get_company(company_id: int) -> dict[str, object] | None:
    return company_repository.get_company(company_id)


def register_company(raw_values: dict[str, object]) -> dict[str, object]:
    company = CompanyInput.model_validate(raw_values)
    return company_repository.create_company(company)


def select_company(company_id: int) -> dict[str, object]:
    company = company_repository.get_company(company_id)
    if company is None:
        raise CompanyNotFoundError
    if not company["is_active"]:
        raise InactiveCompanyError
    return company


def set_company_active(company_id: int, is_active: bool) -> dict[str, object]:
    company = company_repository.set_company_active(company_id, is_active)
    if company is None:
        raise CompanyNotFoundError
    return company
