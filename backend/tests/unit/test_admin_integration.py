"""Every admin route refuses a request without the right key (Nogat DEV-15.13, ADR-086).

The routes are those the application documents under `/admin/` of the API's base
`/api/v1` (the OpenAPI paths are relative to it), so a new route is checked as soon as
it exists: with no key on the server, without the header and with a wrong one, each
answers the problem `unauthorized` with the reason of DEV-15.13 and, like every admin
answer, `Cache-Control: no-store`. Neither the server's key nor a guess reaches a log.

Every other address under the admin API is an admin route too (Nogat DEV-15.20): it
refuses the same way, and answers `not_found` only with the key, so a caller without it
cannot tell which admin routes exist.
"""

import json

import pytest
from fastapi.testclient import TestClient

from api import API_BASE
from api.main import app
from core.config import get_settings

KEY = "the-operators-admin-key"

ADMIN_ROUTES = sorted(
    (method.upper(), API_BASE + path.replace("{feedback_id}", "1"))
    for path, operations in app.openapi()["paths"].items()
    if path.startswith("/admin/")
    for method in operations
)
# Addresses under the admin API that no admin route has, the bare base included
UNKNOWN_ADMIN = [
    ("GET", "/api/v1/admin"),
    ("GET", "/api/v1/admin/"),
    ("GET", "/api/v1/admin/no-such-route"),
    ("POST", "/api/v1/admin/bootstrap/no-such-step"),
    ("PUT", "/api/v1/admin/status/extra"),
    ("PATCH", "/api/v1/admin/feedback"),
    ("DELETE", "/api/v1/admin/stats"),
]
REFUSALS = [
    ("", KEY, "admin_key_not_configured"),
    (KEY, None, "admin_key_missing"),
    (KEY, "a-wrong-key", "admin_key_invalid"),
]


@pytest.fixture
def server_key(tmp_path, monkeypatch):
    """Set the server's key in its file, empty for no file."""
    path = tmp_path / "admin.key"

    def set_key(key: str) -> None:
        path.write_text(key)
        path.chmod(0o600)
        name = str(path) if key else None
        monkeypatch.setattr(get_settings(), "hydrograf_admin_api_key_file", name)

    return set_key


def test_the_core_routes_of_dev_15_13_are_admin_routes():
    assert {
        ("GET", "/api/v1/admin/feedback"),
        ("PATCH", "/api/v1/admin/feedback/1"),
        ("DELETE", "/api/v1/admin/feedback/1"),
        ("GET", "/api/v1/admin/stats"),
        ("GET", "/api/v1/admin/status"),
    } <= set(ADMIN_ROUTES)


@pytest.mark.parametrize(("method", "path"), ADMIN_ROUTES)
@pytest.mark.parametrize(("configured", "sent", "reason"), REFUSALS)
def test_every_admin_route_refuses_without_the_key(
    server_key, method, path, configured, sent, reason
):
    server_key(configured)
    headers = {} if sent is None else {"X-Admin-Key": sent}

    response = TestClient(app).request(method, path, headers=headers)

    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "unauthorized"
    assert response.json()["details"]["reason"] == reason
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(("method", "path"), UNKNOWN_ADMIN)
@pytest.mark.parametrize(("configured", "sent", "reason"), REFUSALS)
def test_an_unknown_admin_address_refuses_without_the_key(
    server_key, method, path, configured, sent, reason
):
    server_key(configured)
    headers = {} if sent is None else {"X-Admin-Key": sent}

    response = TestClient(app).request(method, path, headers=headers)

    assert response.status_code == 401
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "unauthorized"
    assert response.json()["details"]["reason"] == reason
    assert response.headers["cache-control"] == "no-store"


@pytest.mark.parametrize(("method", "path"), UNKNOWN_ADMIN)
def test_an_unknown_admin_address_is_not_found_with_the_key(server_key, method, path):
    server_key(KEY)

    response = TestClient(app).request(method, path, headers={"X-Admin-Key": KEY})

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "not_found"
    assert response.json()["details"] == {"reason": "route_not_found", "path": path}
    assert response.headers["cache-control"] == "no-store"


def test_the_admin_routes_win_over_the_unknown_address(server_key):
    server_key(KEY)

    response = TestClient(app).get("/api/v1/admin/stats", headers={"X-Admin-Key": KEY})

    assert response.status_code == 200
    assert "days" in response.json()


def test_no_key_reaches_a_log(server_key, log_records, caplog):
    client = TestClient(app)
    server_key(KEY)
    client.get("/api/v1/admin/stats", headers={"X-Admin-Key": KEY})
    client.get("/api/v1/admin/stats", headers={"X-Admin-Key": "a-wrong-key"})
    server_key("")
    client.get("/api/v1/admin/stats", headers={"X-Admin-Key": KEY})

    logged = json.dumps(log_records()) + caplog.text

    assert "/api/v1/admin/stats" in logged
    assert KEY not in logged
    assert "a-wrong-key" not in logged
