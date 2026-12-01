"""French-language backup management and restore endpoints."""

from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.config import PROJECT_ROOT, local_backup_directory
from app.security import csrf_token_for, valid_csrf_token
from app.services import backup_service
from app.services import company_service
from app.services.backup_service import BackupError


router = APIRouter()
templates = Jinja2Templates(directory=str(PROJECT_ROOT / "app" / "templates"))
templates.env.globals["csrf_token_for"] = csrf_token_for
templates.env.filters["size_fr"] = lambda value: _size_fr(int(value or 0))
templates.env.filters["date_time_fr"] = lambda value: _date_time_fr(value)


def _size_fr(size: int) -> str:
    units = ("o", "Ko", "Mo", "Go", "To")
    value = float(size)
    for unit in units:
        if value < 1024 or unit == units[-1]:
            return f"{value:.0f} {unit}" if unit == "o" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{size} o"


def _date_time_fr(value: object) -> str:
    if isinstance(value, datetime):
        return value.astimezone().strftime("%d/%m/%Y à %H:%M")
    try:
        return datetime.fromisoformat(str(value)).astimezone().strftime("%d/%m/%Y à %H:%M")
    except (TypeError, ValueError):
        return str(value)


def _flash(request: Request, message: str, kind: str = "success") -> None:
    request.session["backup_notice"] = {"message": message, "kind": kind}


def _render(request: Request, *, status_code: int = 200) -> Response:
    settings = backup_service.get_settings()
    external_directory = settings.get("external_directory")
    external_available, external_status = backup_service.external_destination_status(
        str(external_directory) if external_directory else None
    )
    local_history = backup_service.backup_history("local")
    external_history = backup_service.backup_history("external")
    notice = request.session.pop("backup_notice", None)
    last_local = backup_service.latest_successful_event("local") or next(
        (item for item in local_history if item["verified"] and item.get("event_status") != "failure"), None
    )
    last_external = backup_service.latest_successful_event("external") or next(
        (item for item in external_history if item["verified"] and item.get("event_status") != "failure"), None
    )

    return templates.TemplateResponse(
        request,
        "backups/manage.html",
        {
            "active_company": company_service.get_company(request.session.get("active_company_id"))
            if str(request.session.get("active_company_id", "")).isdigit()
            else None,
            "csrf_token": csrf_token_for(request),
            "settings": settings,
            "local_directory": local_backup_directory(),
            "external_available": external_available,
            "external_status": external_status,
            "local_history": local_history,
            "external_history": external_history,
            "last_local": last_local,
            "last_external": last_external,
            "notice": notice,
        },
        status_code=status_code,
    )


async def _check_csrf(request: Request) -> bool:
    form = await request.form()
    return valid_csrf_token(request, form.get("csrf_token"))


@router.get("/backups", name="backup_management")
def backup_management(request: Request) -> Response:
    return _render(request)


@router.post("/backups/create", name="backup_create")
async def backup_create(request: Request) -> Response:
    if not await _check_csrf(request):
        _flash(request, "Le formulaire a expiré. Rechargez la page.", "error")
        return _render(request, status_code=403)
    try:
        result = backup_service.run_manual_backup()
        local_file = result.get("local")
        external_file = result.get("external")
        message = f"Sauvegarde locale créée et vérifiée : {local_file.name}."
        if external_file:
            message += f" Copie externe vérifiée : {external_file.name}."
            _flash(request, message, "success")
        elif result.get("external_message"):
            message += f" {result['external_message']}"
            _flash(request, message, "warning")
        else:
            _flash(request, message, "success")
    except Exception as exc:
        _flash(request, f"La sauvegarde locale a échoué : {exc}", "error")
    return RedirectResponse("/backups", status_code=303)


@router.post("/backups/configure", name="backup_configure")
async def backup_configure(request: Request) -> Response:
    form = await request.form()
    if not valid_csrf_token(request, form.get("csrf_token")):
        _flash(request, "Le formulaire a expiré. Rechargez la page.", "error")
        return RedirectResponse("/backups", status_code=303)
    try:
        backup_service.update_settings(
            str(form.get("external_directory", "")),
            int(str(form.get("local_retention", "30"))),
            int(str(form.get("external_retention", "12"))),
        )
    except (ValueError, TypeError) as exc:
        _flash(request, str(exc) or "La configuration est invalide.", "error")
        return RedirectResponse("/backups", status_code=303)
    _flash(request, "Configuration des sauvegardes enregistrée.", "success")
    return RedirectResponse("/backups", status_code=303)


@router.post("/backups/{location}/{file_name}/restore", name="backup_restore")
async def backup_restore(location: str, file_name: str, request: Request) -> Response:
    form = await request.form()
    if not valid_csrf_token(request, form.get("csrf_token")):
        _flash(request, "Le formulaire a expiré. Rechargez la page.", "error")
        return RedirectResponse("/backups", status_code=303)
    if form.get("confirmation") != "RESTAURER":
        _flash(request, "Saisissez RESTAURER pour confirmer le remplacement de la base.", "error")
        return RedirectResponse("/backups", status_code=303)
    try:
        safety_file = backup_service.restore_backup(location, file_name)
    except BackupError as exc:
        _flash(request, str(exc), "error")
    except Exception as exc:
        _flash(request, f"La restauration a échoué : {exc}", "error")
    else:
        _flash(request, f"Restauration terminée et vérifiée. Copie de sécurité préalable : {safety_file.name}.")
    return RedirectResponse("/backups", status_code=303)
