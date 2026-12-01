"""Local-only request and single-account authentication boundary."""

from __future__ import annotations

import ipaddress
from urllib.parse import quote

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import PlainTextResponse, RedirectResponse, Response

from app.services.auth_service import administrator_exists


_PUBLIC_PATHS = {"/login", "/setup"}


class LocalOnlyAuthenticationMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        client_host = request.client.host if request.client else ""
        try:
            is_local = ipaddress.ip_address(client_host).is_loopback
        except ValueError:
            is_local = bool(getattr(request.app.state, "testing", False)) and client_host in {
                "testclient",
                "testserver",
            }
        if not is_local:
            return PlainTextResponse("Cette application est réservée à l’ordinateur local.", status_code=403)

        path = request.url.path
        if path in _PUBLIC_PATHS or path == "/logout" or path.startswith("/static/"):
            return await call_next(request)

        if not administrator_exists():
            return RedirectResponse("/setup", status_code=303)
        if request.session.get("authenticated") is not True:
            return RedirectResponse(f"/login?next={quote(path)}", status_code=303)
        return await call_next(request)
