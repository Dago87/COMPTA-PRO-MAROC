"""First-run administrator setup and local login/logout pages."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import RedirectResponse, Response
from fastapi.templating import Jinja2Templates

from app.config import PROJECT_ROOT
from app.security import csrf_token_for, valid_csrf_token
from app.services import auth_service
from app.services.auth_service import AdministratorAlreadyConfigured


router = APIRouter()
templates = Jinja2Templates(directory=str(PROJECT_ROOT / "app" / "templates"))
templates.env.globals["csrf_token_for"] = csrf_token_for


def _render(request: Request, page: str, *, error: str | None = None, status_code: int = 200) -> Response:
    return templates.TemplateResponse(
        request,
        page,
        {"csrf_token": csrf_token_for(request), "error": error},
        status_code=status_code,
    )


@router.get("/setup", name="admin_setup")
def setup_page(request: Request) -> Response:
    if auth_service.administrator_exists():
        return RedirectResponse("/login", status_code=303)
    return _render(request, "auth/setup.html")


@router.post("/setup", name="admin_setup_submit")
async def setup_submit(request: Request) -> Response:
    form = await request.form()
    if not valid_csrf_token(request, form.get("csrf_token")):
        return _render(request, "auth/setup.html", error="Le formulaire a expiré. Rechargez la page.", status_code=403)
    password = str(form.get("password", ""))
    confirmation = str(form.get("password_confirmation", ""))
    if password != confirmation:
        return _render(request, "auth/setup.html", error="Les deux mots de passe ne correspondent pas.", status_code=422)
    try:
        auth_service.configure_administrator(password)
    except ValueError as exc:
        return _render(request, "auth/setup.html", error=str(exc), status_code=422)
    except AdministratorAlreadyConfigured:
        return RedirectResponse("/login", status_code=303)

    request.session.clear()
    request.session["authenticated"] = True
    csrf_token_for(request)
    return RedirectResponse("/companies", status_code=303)


@router.get("/login", name="login")
def login_page(request: Request) -> Response:
    if request.session.get("authenticated") is True:
        return RedirectResponse("/companies", status_code=303)
    if not auth_service.administrator_exists():
        return RedirectResponse("/setup", status_code=303)
    return _render(request, "auth/login.html")


@router.post("/login", name="login_submit")
async def login_submit(request: Request) -> Response:
    form = await request.form()
    if not valid_csrf_token(request, form.get("csrf_token")):
        return _render(request, "auth/login.html", error="Le formulaire a expiré. Rechargez la page.", status_code=403)
    password = str(form.get("password", ""))
    if not auth_service.authenticate_administrator(password):
        return _render(request, "auth/login.html", error="Mot de passe incorrect.", status_code=401)

    request.session.clear()
    request.session["authenticated"] = True
    csrf_token_for(request)
    return RedirectResponse("/companies", status_code=303)


@router.post("/logout", name="logout")
async def logout(request: Request) -> Response:
    form = await request.form()
    if not valid_csrf_token(request, form.get("csrf_token")):
        return Response("Le formulaire a expiré. Rechargez la page.", status_code=403)
    request.session.clear()
    return RedirectResponse("/login", status_code=303)
