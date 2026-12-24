"""The admin key of every admin route (Nogat DEV-13.1, DEV-15.22; ADR-086, ADR-101)."""

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from api.dependencies.admin_auth import verify_admin_key
from api.errors import install_error_handlers
from core.config import get_settings


@pytest.fixture
def probe() -> TestClient:
    """A client of an app with one route behind the admin key."""
    app = FastAPI()
    install_error_handlers(app)

    @app.get("/probe", dependencies=[Depends(verify_admin_key)])
    def route():
        return {"ok": True}

    return TestClient(app)


@pytest.fixture
def named_file(tmp_path, monkeypatch):
    """The file HYDROGRAF_ADMIN_API_KEY_FILE names; not written yet."""
    path = tmp_path / "admin.key"
    monkeypatch.setattr(get_settings(), "hydrograf_admin_api_key_file", str(path))
    return path


def write(path, text: str, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    path.chmod(mode)


def reason(probe: TestClient, key: str | bytes | None) -> str | None:
    """The reason of the refusal of ``key``; None when it opens the route."""
    response = probe.get("/probe", headers={} if key is None else {"X-Admin-Key": key})
    if response.status_code == 200:
        return None
    assert response.status_code == 401
    assert response.json()["code"] == "unauthorized"
    return str(response.json()["details"]["reason"])


@pytest.mark.parametrize("sent", [None, "", "anything"])
def test_a_server_without_a_key_refuses_every_request(probe, sent):
    assert reason(probe, sent) == "admin_key_not_configured"


def test_the_key_of_the_named_file(probe, named_file):
    write(named_file, "file-key\n")

    assert reason(probe, "file-key") is None
    assert reason(probe, "another") == "admin_key_invalid"
    assert reason(probe, "klucz-ż".encode()) == "admin_key_invalid"
    assert reason(probe, "") == "admin_key_missing"
    assert reason(probe, None) == "admin_key_missing"


def test_the_fixed_file_comes_first(probe, named_file, tmp_path, monkeypatch):
    write(named_file, "named-key\n")
    write(tmp_path / "nogat" / "keys" / "hydrograf-admin.key", "fixed-key\n")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))

    assert reason(probe, "fixed-key") is None
    assert reason(probe, "named-key") == "admin_key_invalid"


def test_a_key_in_a_variable_opens_nothing(probe, named_file, monkeypatch):
    write(named_file, "file-key\n")
    monkeypatch.setenv("ADMIN_API_KEY", "former-key")
    assert reason(probe, "former-key") == "admin_key_invalid"

    monkeypatch.setattr(get_settings(), "hydrograf_admin_api_key", "env-key")
    assert reason(probe, "env-key") == "admin_key_not_configured"
    assert reason(probe, "file-key") == "admin_key_not_configured"


@pytest.mark.parametrize(
    ("content", "mode"), [(None, 0), ("", 0o600), (" \n", 0o600), ("a-key\n", 0o644)]
)
def test_a_file_that_cannot_be_used_is_no_key(probe, named_file, content, mode):
    if content is not None:
        write(named_file, content, mode)

    assert reason(probe, "a-key") == "admin_key_not_configured"


def test_the_file_is_read_on_every_request(probe, named_file):
    """A rotated key file applies at once, without a restart."""
    write(named_file, "old-key\n")
    assert reason(probe, "old-key") is None

    write(named_file, "new-key\n")

    assert reason(probe, "old-key") == "admin_key_invalid"
    assert reason(probe, "new-key") is None


def test_the_query_names_no_key(probe, named_file):
    write(named_file, "file-key\n")

    response = probe.get("/probe?expected_key=pwned", headers={"X-Admin-Key": "pwned"})

    assert response.json()["details"]["reason"] == "admin_key_invalid"
