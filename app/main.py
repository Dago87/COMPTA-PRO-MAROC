"""FastAPI application entry point."""

from __future__ import annotations

import logging
import sqlite3
import threading
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from app.config import PROJECT_ROOT, SESSION_HTTPS_ONLY, SESSION_SECRET_KEY
from app.database import initialize_database
from app.middleware import LocalOnlyAuthenticationMiddleware
from app.routers.auth import router as auth_router
from app.routers.backups import router as backups_router
from app.routers.companies import router as companies_router
from app.security import csrf_token_for
from app.services.backup_service import run_scheduled_backup


logger = logging.getLogger(__name__)
templates = Jinja2Templates(directory=str(PROJECT_ROOT / "app" / "templates"))
templates.env.globals["csrf_token_for"] = csrf_token_for


def _backup_scheduler(stop_event: threading.Event) -> None:
    from app.config import BACKUP_INTERVAL_SECONDS

    while not stop_event.is_set():
        try:
            run_scheduled_backup()
        except Exception:
            logger.exception("La sauvegarde planifiée a échoué")
        if stop_event.wait(BACKUP_INTERVAL_SECONDS):
            return


@asynccontextmanager
async def lifespan(application: FastAPI) -> AsyncIterator[None]:
    initialize_database()
    scheduler = None
    if not getattr(application.state, "testing", False):
        stop_event = threading.Event()
        scheduler = threading.Thread(
            target=_backup_scheduler,
            args=(stop_event,),
            name="compta-backup-scheduler",
            daemon=True,
        )
        scheduler.start()
    try:
        yield
    finally:
        if scheduler is not None:
            stop_event.set()
            scheduler.join()


app = FastAPI(title="COMPTA PRO MAROC", lifespan=lifespan)
app.add_middleware(LocalOnlyAuthenticationMiddleware)
app.add_middleware(
    SessionMiddleware,
    secret_key=SESSION_SECRET_KEY,
    session_cookie="compta_pro_session",
    max_age=12 * 60 * 60,
    same_site="strict",
    https_only=SESSION_HTTPS_ONLY,
)
app.mount(
    "/static",
    StaticFiles(directory=str(PROJECT_ROOT / "app" / "static")),
    name="static",
)
app.include_router(companies_router)
app.include_router(auth_router)
app.include_router(backups_router)


@app.get("/", include_in_schema=False)
def home() -> RedirectResponse:
    return RedirectResponse("/companies", status_code=303)


@app.exception_handler(HTTPException)
async def http_error_handler(request: Request, exc: HTTPException) -> Response:
    return templates.TemplateResponse(
        request,
        "errors/error.html",
        {
            "status_code": exc.status_code,
            "message": str(exc.detail),
            "active_company": None,
        },
        status_code=exc.status_code,
        headers=exc.headers,
    )


@app.exception_handler(sqlite3.Error)
async def database_error_handler(request: Request, exc: sqlite3.Error) -> Response:
    logger.error(
        "Unhandled SQLite error while serving %s",
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return templates.TemplateResponse(
        request,
        "errors/error.html",
        {
            "status_code": 500,
            "message": "Une erreur de base de données est survenue. Réessayez dans quelques instants.",
            "active_company": None,
        },
        status_code=500,
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> Response:
    logger.error(
        "Unhandled application error while serving %s",
        request.url.path,
        exc_info=(type(exc), exc, exc.__traceback__),
    )
    return templates.TemplateResponse(
        request,
        "errors/error.html",
        {
            "status_code": 500,
            "message": "Une erreur inattendue est survenue. Réessayez dans quelques instants.",
            "active_company": None,
        },
        status_code=500,
    )
