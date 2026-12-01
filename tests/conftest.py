from __future__ import annotations

import re
import socket
import threading
import time
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, HTTPRedirectHandler, Request, build_opener

import pytest
import uvicorn

from app import database
from app.main import app


PASSWORD = "UnMotDePasseLocal-2026!"


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class _CookieView:
    def __init__(self, jar: CookieJar):
        self.jar = jar

    def get(self, name: str):
        return next((cookie.value for cookie in self.jar if cookie.name == name), None)


class TestResponse:
    def __init__(self, status_code: int, headers, body: bytes):
        self.status_code = status_code
        self.headers = headers
        self.text = body.decode("utf-8", errors="replace")


class LocalHTTPClient:
    def __init__(self, base_url: str):
        self.base_url = base_url
        self.cookie_jar = CookieJar()
        self.cookies = _CookieView(self.cookie_jar)

    def new_session(self) -> "LocalHTTPClient":
        return LocalHTTPClient(self.base_url)

    def _request(self, method: str, path: str, *, data=None, follow_redirects: bool = True) -> TestResponse:
        encoded = urlencode(data or {}).encode("utf-8") if data is not None else None
        request = Request(
            self.base_url + path,
            data=encoded,
            method=method,
            headers={"Content-Type": "application/x-www-form-urlencoded"} if encoded is not None else {},
        )
        handlers = [HTTPCookieProcessor(self.cookie_jar)]
        if follow_redirects:
            handlers.append(HTTPRedirectHandler())
        else:
            handlers.append(_NoRedirect())
        opener = build_opener(*handlers)
        try:
            response = opener.open(request, timeout=10)
        except HTTPError as exc:
            return TestResponse(exc.code, exc.headers, exc.read())
        with response:
            return TestResponse(response.status, response.headers, response.read())

    def get(self, path: str, *, follow_redirects: bool = True) -> TestResponse:
        return self._request("GET", path, follow_redirects=follow_redirects)

    def post(self, path: str, *, data=None, follow_redirects: bool = True) -> TestResponse:
        return self._request("POST", path, data=data, follow_redirects=follow_redirects)


@pytest.fixture
def client(tmp_path, monkeypatch):
    from app.main import app

    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "database" / "test.sqlite3")
    app.state.testing = True
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("127.0.0.1", 0))
    listener.listen(128)
    port = listener.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="critical", lifespan="on"))
    thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]}, daemon=True)
    thread.start()
    try:
        deadline = time.monotonic() + 10
        while not server.started and thread.is_alive() and time.monotonic() < deadline:
            time.sleep(0.02)
        assert server.started, "Uvicorn did not complete application startup"
        yield LocalHTTPClient(f"http://127.0.0.1:{port}")
    finally:
        server.should_exit = True
        thread.join(timeout=10)
        listener.close()
        app.state.testing = False


def csrf_from(response) -> str:
    match = re.search(r'name="csrf_token" value="([^"]+)"', response.text)
    assert match, "CSRF token missing from rendered form"
    return match.group(1)


def setup_admin(client: LocalHTTPClient, password: str = PASSWORD) -> None:
    page = client.get("/setup")
    assert page.status_code == 200
    response = client.post(
        "/setup",
        data={
            "csrf_token": csrf_from(page),
            "password": password,
            "password_confirmation": password,
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/companies"


def login(client: LocalHTTPClient, password: str = PASSWORD) -> None:
    page = client.get("/login")
    assert page.status_code == 200
    response = client.post(
        "/login",
        data={"csrf_token": csrf_from(page), "password": password},
        follow_redirects=False,
    )
    assert response.status_code == 303


def create_company(client: TestClient, **overrides: str) -> dict[str, str]:
    values = {
        "company_name": "Alpha SARL",
        "legal_form": "SARL",
        "ice": "001234567890123",
        "tax_identifier": "IF-00045",
        "commercial_register": "RC/000073",
        "professional_tax": "TP 00 89",
        "address": "10 rue Atlas",
        "city": "Rabat",
        "fiscal_year_start": "2026-01-01",
    }
    values.update(overrides)
    page = client.get("/companies/new")
    response = client.post(
        "/companies",
        data={"csrf_token": csrf_from(page), **values},
        follow_redirects=False,
    )
    assert response.status_code == 303
    return values
