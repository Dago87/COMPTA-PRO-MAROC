"""Server-rendered company registration and dossier selection pages."""

from __future__ import annotations

import logging
import sqlite3
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError

from app.config import PROJECT_ROOT
from app.models.company import COMPANY_FIELD_LABELS
from app.security import csrf_token_for, valid_csrf_token
from app.services import company_service
from app.services.company_service import (
    CompanyNotFoundError,
    InactiveCompanyError,
)


logger = logging.getLogger(__name__)
router = APIRouter()
templates = Jinja2Templates(directory=str(PROJECT_ROOT / "app" / "templates"))
templates.env.globals["csrf_token_for"] = csrf_token_for


def _date_fr(value: object) -> str:
    try:
        return date.fromisoformat(str(value)).strftime("%d/%m/%Y")
    except (TypeError, ValueError):
        return str(value)


templates.env.filters["date_fr"] = _date_fr

FORM_FIELDS = tuple(COMPANY_FIELD_LABELS)
NOTICES = {
    "created": ("Société enregistrée.", "success"),
    "selected": ("Dossier sélectionné.", "success"),
    "activated": ("Société activée.", "success"),
    "deactivated": ("Société désactivée. Le dossier et ses données sont conservés.", "success"),
}


def _active_company(request: Request) -> dict[str, object] | None:
    raw_company_id = request.session.get("active_company_id")
    try:
        company_id = int(raw_company_id)
    except (TypeError, ValueError):
        request.session.pop("active_company_id", None)
        return None

    company = company_service.get_company(company_id)
    if company is None or not company["is_active"]:
        request.session.pop("active_company_id", None)
        return None
    return company


def _render_companies(
    request: Request,
    *,
    status_code: int = 200,
    notice: str | None = None,
    notice_kind: str = "success",
) -> Response:
    companies = company_service.list_companies()
    active_company = _active_company(request)
    return templates.TemplateResponse(
        request,
        "companies/list.html",
        {
            "companies": companies,
            "active_company": active_company,
            "csrf_token": csrf_token_for(request),
            "notice": notice,
            "notice_kind": notice_kind,
        },
        status_code=status_code,
    )


def _form_errors(validation_error: ValidationError) -> dict[str, list[str]]:
    errors: dict[str, list[str]] = {}
    for issue in validation_error.errors():
        field = str(issue["loc"][0]) if issue.get("loc") else "form"
        label = COMPANY_FIELD_LABELS.get(field, "Formulaire")
        issue_type = issue.get("type")

        if issue_type == "string_too_long":
            maximum = issue.get("ctx", {}).get("max_length", "")
            message = f"Le champ « {label} » ne peut pas dépasser {maximum} caractères."
        elif issue_type in {"date_from_datetime_parsing", "date_parsing", "date_type"}:
            message = f"Saisissez une date valide pour « {label} »."
        elif issue_type in {"missing", "string_too_short", "string_type"}:
            message = f"Le champ « {label} » est obligatoire."
        elif issue_type == "value_error":
            message = str(issue["msg"]).removeprefix("Value error, ")
        else:
            message = f"Vérifiez le champ « {label} »."
        errors.setdefault(field, []).append(message)
    return errors


def _form_values(form: Any) -> dict[str, object]:
    return {field: form.get(field) for field in FORM_FIELDS}


def _render_form(
    request: Request,
    *,
    values: dict[str, object] | None = None,
    errors: dict[str, list[str]] | None = None,
    status_code: int = 200,
) -> Response:
    return templates.TemplateResponse(
        request,
        "companies/form.html",
        {
            "values": values or {},
            "errors": errors or {},
            "csrf_token": csrf_token_for(request),
            "active_company": _active_company(request),
        },
        status_code=status_code,
    )


async def _read_and_check_csrf(request: Request) -> Any:
    form = await request.form()
    if not valid_csrf_token(request, form.get("csrf_token")):
        raise HTTPException(status_code=403, detail="Le formulaire a expiré. Rechargez la page et réessayez.")
    return form


@router.get("/companies", name="company_list")
def company_list(request: Request, notice: str | None = None) -> Response:
    message, kind = NOTICES.get(notice or "", (None, "success"))
    return _render_companies(request, notice=message, notice_kind=kind)


@router.get("/companies/new", name="company_new")
def company_new(request: Request) -> Response:
    return _render_form(request)


@router.get("/companies/{company_id}", name="company_detail")
def company_detail(company_id: int, request: Request) -> Response:
    company = company_service.get_company(company_id)
    if company is None:
        raise HTTPException(status_code=404, detail="Cette société est introuvable.")
    active_company = _active_company(request)
    return templates.TemplateResponse(
        request,
        "companies/detail.html",
        {
            "company": company,
            "active_company": active_company,
        },
    )


@router.post("/companies", name="company_create")
async def company_create(request: Request) -> Response:
    form = await _read_and_check_csrf(request)
    values = _form_values(form)
    try:
        company_service.register_company(values)
    except ValidationError as exc:
        return _render_form(request, values=values, errors=_form_errors(exc), status_code=422)
    except sqlite3.Error:
        logger.exception("SQLite failed while registering a company")
        return _render_form(
            request,
            values=values,
            errors={"form": ["L’enregistrement a échoué. Réessayez dans quelques instants."]},
            status_code=500,
        )

    return RedirectResponse("/companies?notice=created", status_code=303)


@router.post("/companies/{company_id}/select", name="company_select")
async def company_select(company_id: int, request: Request) -> Response:
    await _read_and_check_csrf(request)
    try:
        company_service.select_company(company_id)
    except CompanyNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Cette société est introuvable.") from exc
    except InactiveCompanyError as exc:
        raise HTTPException(status_code=409, detail="Activez cette société avant de sélectionner son dossier.") from exc

    request.session["active_company_id"] = company_id
    return RedirectResponse("/companies?notice=selected", status_code=303)


@router.post("/companies/{company_id}/open", name="company_open")
async def company_open(company_id: int, request: Request) -> Response:
    await _read_and_check_csrf(request)
    try:
        company_service.select_company(company_id)
    except CompanyNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Cette société est introuvable.") from exc
    except InactiveCompanyError as exc:
        raise HTTPException(status_code=409, detail="Activez cette société avant d’ouvrir son dossier.") from exc

    request.session["active_company_id"] = company_id
    return RedirectResponse(f"/companies/{company_id}", status_code=303)


@router.post("/companies/{company_id}/activate", name="company_activate")
async def company_activate(company_id: int, request: Request) -> Response:
    await _read_and_check_csrf(request)
    try:
        company_service.set_company_active(company_id, True)
    except CompanyNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Cette société est introuvable.") from exc
    except sqlite3.Error as exc:
        logger.exception("SQLite failed while activating company %s", company_id)
        raise HTTPException(status_code=500, detail="L’activation a échoué. Réessayez.") from exc
    return RedirectResponse("/companies?notice=activated", status_code=303)


@router.post("/companies/{company_id}/deactivate", name="company_deactivate")
async def company_deactivate(company_id: int, request: Request) -> Response:
    await _read_and_check_csrf(request)
    try:
        company_service.set_company_active(company_id, False)
    except CompanyNotFoundError as exc:
        raise HTTPException(status_code=404, detail="Cette société est introuvable.") from exc
    except sqlite3.Error as exc:
        logger.exception("SQLite failed while deactivating company %s", company_id)
        raise HTTPException(status_code=500, detail="La désactivation a échoué. Réessayez.") from exc

    if request.session.get("active_company_id") == company_id:
        request.session.pop("active_company_id", None)
    return RedirectResponse("/companies?notice=deactivated", status_code=303)
