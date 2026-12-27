"""Requests that PostGIS has no time or no connection for (``api/errors.py``)."""

import logging
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from api.main import app
from core import map_tiles
from core.config import get_settings
from core.database import get_db
from tests.conftest_db import requires_db
from tests.scratch_db import scratch_database

pytestmark = [pytest.mark.db, requires_db]

# Of a query, but for that of a tile, which sets its own
LIMIT_MS = 3000
TILE = "/ogcapi/collections/hydrograf-streams-100000/tiles/WebMercatorQuad/13/2740/4457"
# A command that wraps what it does not expect in an error of its own, and one that
# does not
DEPRESSIONS = "/api/v1/depressions/list"
THRESHOLDS = "/api/v1/layers/thresholds"
AVAILABILITY = "/api/v1/layers/availability"
# What each reads
TABLES = {
    TILE: "stream_network",
    DEPRESSIONS: "depressions",
    THRESHOLDS: "stream_catchments",
    AVAILABILITY: "sewer_network",
}


@pytest.fixture(scope="module")
def database() -> Iterator[Engine]:
    with scratch_database() as url:
        engine = create_engine(url)
        yield engine
        engine.dispose()


@pytest.fixture
def one_connection(database: Engine, monkeypatch) -> Iterator[Engine]:
    """A pool of one connection behind the app, so that a broken one would show."""
    engine = create_engine(
        database.url,
        pool_size=1,
        max_overflow=0,
        pool_timeout=0.2,
        connect_args={"options": f"-c statement_timeout={LIMIT_MS}"},
    )

    def session() -> Iterator[Session]:
        with Session(engine) as db:
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, session)
    monkeypatch.setattr(get_settings(), "hydrograf_sewer_public", True)
    yield engine
    engine.dispose()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app, raise_server_exceptions=False)


def _assert_asks_to_try_again(response, reason: str) -> None:
    assert response.status_code == 503
    assert response.headers["content-type"] == "application/problem+json"
    assert response.headers["retry-after"] == "5"
    assert response.headers["cache-control"] == "no-store"
    problem = response.json()
    assert problem["code"] == "store_unavailable"
    assert problem["details"] == {"reason": reason, "retry_after_s": 5}


@pytest.mark.parametrize("path", TABLES)
def test_a_query_over_its_limit(one_connection, database, client, caplog, path):
    with database.connect() as other, caplog.at_level(logging.WARNING):
        other.execute(text(f"LOCK TABLE {TABLES[path]} IN ACCESS EXCLUSIVE MODE"))
        _assert_asks_to_try_again(client.get(path), "query_timeout")
        other.rollback()

    assert [(r.levelname, r.exc_info) for r in caplog.records] == [("WARNING", None)]
    assert client.get(path).status_code in (200, 204)


@pytest.mark.parametrize("path", TABLES)
def test_no_free_connection(one_connection, client, path):
    with one_connection.connect():
        _assert_asks_to_try_again(client.get(path), "no_free_connection")


def test_a_tile_has_a_limit_of_its_own(one_connection, client, monkeypatch):
    """The shorter one, and without the start of the connection."""
    monkeypatch.setattr(map_tiles, "TIME_LIMIT_MS", LIMIT_MS // 3)
    slow = f"SELECT pg_sleep({LIMIT_MS / 2 / 1000})"
    load = text(f"{slow}, ({map_tiles._LOAD_POSTGIS})")
    monkeypatch.setattr(map_tiles, "_LOAD_POSTGIS", load)
    assert client.get(TILE).status_code in (200, 204)

    monkeypatch.setattr(map_tiles, "_STREAMS", text(slow))
    _assert_asks_to_try_again(client.get(TILE), "query_timeout")


@pytest.mark.parametrize(
    ("path", "reason"),
    [(TILE, "unexpected_exception"), (DEPRESSIONS, "depressions_query_failed")],
)
def test_another_failure_of_the_database_is_no_reason_to_try_again(
    one_connection, database, client, path, reason
):
    with one_connection.connect() as kept:
        pid = kept.execute(text("SELECT pg_backend_pid()")).scalar_one()
    with database.connect() as other:
        other.execute(text("SELECT pg_terminate_backend(:pid, 5000)"), {"pid": pid})

    response = client.get(path)

    assert response.status_code == 500
    assert response.json()["details"]["reason"] == reason
    assert "retry-after" not in response.headers
