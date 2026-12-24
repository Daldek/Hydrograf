"""Who may ask the server (api/front.py; Nogat AGI-6.9, AGI-6.13, ADR-101).

Tuga's suite of AGI §6 runs against the server with a file of its clients' keys, against
the one without it and against one whose database does not answer: the same app, whose
middleware is made once for each. The other tests hold what the suite cannot see: where
the keys come from, that a front is one client of every limit, and that the admin routes
ask for the client's key first.
"""

import contextvars
import dataclasses
import json
import logging
import threading
from collections.abc import Callable, Iterator
from contextlib import nullcontext
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from starlette.types import ASGIApp, Receive, Scope, Send
from tuga import ClientKeys
from tuga.testing import Server, assert_conforms

import api.endpoints.server
import api.front
import api.traffic
from api import catalog
from api.envelope import Outcome
from api.jobs import JobStore
from api.main import app
from api.traffic import Traffic
from core.config import Settings, get_settings
from core.credentials import client_keys
from core.database import get_db
from core.errors import InvalidSettingError

OLD, NEW, EDGE = "a" * 64, "b" * 64, "c" * 64
KEY_FILE = f"latarnik {OLD}\nlatarnik {NEW}\nedge {EDGE}\n"
ADMIN_KEY = "the-operators-admin-key"
STATUS = "/api/v1/admin/status"
JOB = {
    "command": "hydrograph generate",
    "options": {
        "latitude": 52.23,
        "longitude": 21.01,
        "precipitation_mm": 45.0,
        "duration_min": 60,
    },
}

# What the app is, for the request a wrapper of ``servers`` passes on
_KEYS: contextvars.ContextVar[ClientKeys | None] = contextvars.ContextVar("keys")
_DATABASE: contextvars.ContextVar[MagicMock] = contextvars.ContextVar("database")


def bearer(key: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {key}"}


def database(works: bool = True) -> MagicMock:
    session = MagicMock()
    session.execute.return_value.one.return_value = (15.88, 50.98, 16.04, 51.05)
    if not works:
        session.execute.side_effect = OSError("no database")
    return session


@pytest.fixture
def keys(tmp_path) -> ClientKeys:
    """The keys of a front, during a change of its key, and of a network edge."""
    path = tmp_path / "front.key"
    path.write_text(KEY_FILE)
    path.chmod(0o600)
    found = client_keys({"HYDROGRAF_FRONT_KEY_FILE": str(path)})
    assert found is not None
    return found


@pytest.fixture
def server(monkeypatch) -> Iterator[Callable[..., ASGIApp]]:
    """Make the app as a process with or without the clients' keys serves it."""
    for module in (api.front, api.traffic, api.endpoints.server):
        monkeypatch.setattr(module, "front_keys", _KEYS.get)
    app.dependency_overrides[get_db] = lambda: _DATABASE.get()

    def make(keys: ClientKeys | None, session: MagicMock | None = None) -> ASGIApp:
        stack = app.build_middleware_stack()
        answers = session or database()

        async def served(scope: Scope, receive: Receive, send: Send) -> None:
            if scope["type"] != "lifespan":  # the suite's own; the app's is not run
                _KEYS.set(keys)
                _DATABASE.set(answers)
                await stack({**scope, "app": app}, receive, send)

        return served

    yield make
    app.dependency_overrides.clear()


@pytest.fixture
def held_jobs(monkeypatch) -> Iterator[None]:
    """Keep every job of ``hydrograph generate`` running until the test ends."""
    release = threading.Event()

    def hold(options: object, db: object) -> Outcome:
        release.wait(60)
        return Outcome({})

    command = dataclasses.replace(catalog.BY_NAME["hydrograph generate"], run=hold)
    monkeypatch.setitem(catalog.BY_NAME, command.name, command)
    store = JobStore(None, session=lambda: nullcontext(MagicMock()))
    monkeypatch.setattr(app.state, "jobs", store)
    yield
    release.set()


@pytest.mark.usefixtures("held_jobs")
def test_the_server_keeps_agi_6(server, keys, log_records, monkeypatch):
    monkeypatch.setattr(get_settings(), "hydrograf_trusted_proxies", "127.0.0.1")

    report = assert_conforms(
        Server(
            app=server(keys),
            keys=(OLD, NEW),
            local=server(None),
            failing=server(None, database(works=False)),
            job=JOB,
            ogcapi="/ogcapi/collections",
            skip={"page_routes": "the routes of Hydrograf's own page leave with it"},
        )
    )

    # Hydrograf has no command whose run needs a key
    assert set(report.skipped) == {
        "page_routes",
        "keyed_run_front",
        "keyed_run_local",
        "keyed_run_head",
        "keyed_run_other_path",
        "keyed_job",
    }
    logged = json.dumps(log_records())
    assert "/api/v1/server" in logged
    assert not [key for key in (OLD, NEW) if key in logged]


# --- where the keys come from ---------------------------------------------------------


@pytest.fixture
def key_files(tmp_path, monkeypatch):
    """Write the fixed file and the named one; name the latter."""
    fixed = tmp_path / "nogat" / "keys" / "hydrograf-front.key"
    named = tmp_path / "named.key"
    fixed.parent.mkdir(parents=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    monkeypatch.setenv("HYDROGRAF_FRONT_KEY_FILE", str(named))

    def write(path, text: str) -> None:
        path.write_text(text)
        path.chmod(0o600)

    write(named, f"named {OLD}\n")
    write(fixed, f"fixed {NEW}\n")
    return fixed


def _keys_of_the_environment() -> ClientKeys | None:
    return client_keys(Settings(_env_file=None).credential_environ())


def test_the_fixed_file_comes_before_the_named_one(key_files):
    first = _keys_of_the_environment()
    key_files.unlink()
    second = _keys_of_the_environment()

    assert first is not None and first.names == ("fixed",)
    assert second is not None and second.names == ("named",)


@pytest.mark.usefixtures("key_files")
@pytest.mark.parametrize(
    ("setting", "value", "reason"),
    [
        ("hydrograf_front_key", OLD, "credential_in_environment"),
        ("hydrograf_front_key_file", " ", "key_file_unnamed"),
        ("hydrograf_admin_api_key", ADMIN_KEY, "credential_in_environment"),
        ("hydrograf_admin_api_key_file", "/no/such/file", "key_file_unreadable"),
        ("hydrograf_trusted_proxies", "nginx", "trusted_proxy_invalid"),
        ("hydrograf_allowed_hosts", "maps example", "host_invalid"),
    ],
)
def test_a_wrong_setting_stops_the_start(capsys, monkeypatch, setting, value, reason):
    monkeypatch.setattr(get_settings(), setting, value)
    api.front.front_keys.cache_clear()
    try:
        with pytest.raises(InvalidSettingError), TestClient(app):
            pass
    finally:
        api.front.front_keys.cache_clear()

    document = json.loads(capsys.readouterr().err.splitlines()[-1])
    assert document["details"]["reason"] == reason
    assert not [key for key in (OLD, NEW, ADMIN_KEY) if key in json.dumps(document)]


# --- a front is one client ------------------------------------------------------------


@pytest.fixture
def limits(tmp_path) -> Callable[..., Traffic]:
    """Give the app the limits of a new process."""

    def install(**changed: int) -> Traffic:
        settings = Settings(_env_file=None, hydrograf_data_dir=str(tmp_path))
        traffic = Traffic(settings.model_copy(update=changed))
        app.state.traffic = traffic
        return traffic

    return install


@pytest.mark.parametrize(
    ("limit", "method", "path", "most", "reason"),
    [
        ("hydrograf_request_limit", "GET", "/api/v1/gui", 1, "request_limit"),
        (
            "hydrograf_request_limit",
            "GET",
            "/ogcapi/collections/hydrograf-land-cover/tiles/WebMercatorQuad/99/0/0",
            10,
            "tile_limit",
        ),
        ("hydrograf_feedback_limit", "POST", "/api/v1/feedback", 1, "feedback_limit"),
    ],
    ids=["requests", "tiles", "reports"],
)
def test_the_limits_count_each_key(
    server, keys, limits, limit, method, path, most, reason
):
    limits(**{limit: 1})
    client = TestClient(server(keys))

    def ask(key: str, address: str):
        headers = {**bearer(key), "X-Forwarded-For": address}
        return client.request(method, path, headers=headers)

    first = [ask(OLD, f"203.0.113.{n}").status_code for n in range(most)]
    over = ask(OLD, "203.0.113.200")

    assert 429 not in first
    assert over.status_code == 429
    assert over.json()["details"]["reason"] == reason
    assert ask(EDGE, "203.0.113.1").status_code != 429


@pytest.mark.usefixtures("held_jobs")
def test_the_deployment_sets_the_jobs_of_its_front(server, keys, monkeypatch):
    monkeypatch.setattr(get_settings(), "hydrograf_job_limit", 3)
    client = TestClient(server(keys))

    statuses = [
        client.post("/api/v1/jobs", json=JOB, headers=bearer(OLD)).status_code
        for _ in range(4)
    ]

    assert statuses == [202, 202, 202, 429]


def test_a_front_is_no_visitor(server, keys, limits):
    traffic = limits()

    TestClient(server(keys)).get("/api/v1/gui", headers=bearer(OLD))
    assert traffic.usage.totals()["visitors"] == 0
    TestClient(server(None)).get("/api/v1/gui")
    assert traffic.usage.totals()["visitors"] == 1


# --- the admin routes -----------------------------------------------------------------


@pytest.fixture
def admin_key(tmp_path, monkeypatch) -> dict[str, str]:
    path = tmp_path / "admin.key"
    path.write_text(ADMIN_KEY)
    path.chmod(0o600)
    monkeypatch.setattr(get_settings(), "hydrograf_admin_api_key_file", str(path))
    return {"X-Admin-Key": ADMIN_KEY}


@pytest.mark.parametrize(
    ("path", "status"),
    [
        (STATUS, 200),
        ("/api/v1/admin/resources", 404),
        ("/api/admin/bootstrap/status", 200),
        ("/api/admin/no-such-route", 404),
    ],
)
def test_the_admin_api_asks_for_the_clients_key_first(
    server, keys, admin_key, path, status
):
    client = TestClient(server(keys))

    without_client = client.get(path, headers=admin_key)
    without_admin = client.get(path, headers=bearer(EDGE))
    with_both = client.get(path, headers={**bearer(EDGE), **admin_key})

    assert without_client.status_code == 401
    assert without_client.json()["details"]["reason"] == "front_key_missing"
    assert without_admin.status_code == 401
    assert without_admin.json()["details"]["reason"] == "admin_key_missing"
    assert with_both.status_code == status


def test_no_key_reaches_a_log(server, keys, admin_key, log_records, caplog):
    with caplog.at_level(logging.DEBUG):
        client = TestClient(server(keys))
        client.get(STATUS, headers={**bearer(EDGE), **admin_key})
        client.get(STATUS, headers={**bearer("d" * 64), **admin_key})

    logged = json.dumps(log_records()) + caplog.text
    assert STATUS in logged
    assert not [key for key in (EDGE, "d" * 64, ADMIN_KEY) if key in logged]


# --- the pages of other sites ---------------------------------------------------------


def test_the_servers_own_address_is_a_host_of_it(monkeypatch):
    table = json.dumps({"hydrograf": "https://maps.example/", "hydrolog": "/hydrolog/"})
    monkeypatch.setattr(get_settings(), "hydrograf_gui", table)
    client = TestClient(app)

    answers = {
        host: client.get("/api/v1/gui", headers={"Host": host})
        for host in ("maps.example", "localhost:8080", "127.0.0.1", "other.example")
    }

    assert [a.status_code for a in answers.values()] == [200, 200, 200, 403]
    refused = answers["other.example"].json()
    assert refused["details"]["reason"] == "invalid_host"


def test_no_other_origin_reads_the_api_by_default():
    assert Settings(_env_file=None).cors_origins == ""
    answer = TestClient(app).get(
        "/api/v1/gui", headers={"Origin": "http://localhost:8080"}
    )

    assert "access-control-allow-origin" not in answer.headers
