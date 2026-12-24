"""The extents of the map's layers are kept by the version of the data (ADR-100).

The tests commit, so they use a private database. A request may read a whole table only
before the first computation; after new data the extent follows beside the requests.
"""

import threading
from collections.abc import Iterator

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from core.table_version import start_extents, table_extent
from tests.conftest_db import requires_db
from tests.scratch_db import scratch_database

pytestmark = [requires_db, pytest.mark.db]

TABLE = "land_cover"


@pytest.fixture(scope="module")
def engine() -> Iterator[Engine]:
    with scratch_database() as url:
        bound = create_engine(url)
        yield bound
        bound.dispose()


@pytest.fixture
def scans(engine: Engine) -> Iterator[list[str]]:
    """The names of the threads that scanned a table."""
    threads: list[str] = []

    def note(conn, cursor, statement, *args):
        if "ST_Extent" in statement:
            threads.append(threading.current_thread().name)

    event.listen(engine, "before_cursor_execute", note)
    yield threads
    event.remove(engine, "before_cursor_execute", note)


def _write(engine: Engine, statement: str) -> None:
    """Commit a statement and flush its counts to the statistics."""
    with engine.connect() as connection:
        connection.execute(text(statement))
        connection.commit()
        connection.execute(text("SELECT pg_stat_force_next_flush()"))
        connection.commit()


def _wood(engine: Engine, x: int) -> None:
    _write(
        engine,
        "INSERT INTO land_cover (geom, category, imperviousness, bdot_class) VALUES "
        f"(ST_Multi(ST_MakeEnvelope({x}, 356000, {x + 1000}, 357000, 2180)), 'las', "
        "0, 'PTLZ')",
    )


def _extent(engine: Engine) -> list[float] | None:
    with Session(engine) as db:
        return table_extent(db, TABLE)


def _settled() -> None:
    """Wait until no thread computes an extent."""
    for thread in threading.enumerate():
        if thread.name == "extents":
            thread.join(timeout=60)


def test_new_data_change_the_extent_and_no_answer_scans_again(engine, scans):
    _wood(engine, 282_000)
    first = _extent(engine)
    assert first is not None
    assert [_extent(engine) for _ in range(3)] == [first] * 3
    assert len(scans) == 1

    _wood(engine, 300_000)
    # The request that finds new data gets the former extent and does not wait
    assert _extent(engine) == first
    _settled()
    second = _extent(engine)

    assert second is not None
    assert second[2] > first[2] + 0.2
    assert scans[1:] == ["extents"]

    _write(engine, "TRUNCATE land_cover")
    _extent(engine)
    _settled()
    assert _extent(engine) is None


def test_the_extent_holds_the_bent_edge_of_a_wide_area(engine):
    """The northern edge is farthest north at 19° E, between the corners."""
    _write(engine, "TRUNCATE land_cover")
    _wood(engine, 450_000)
    _wood(engine, 549_000)
    # The second point of the edge: on the axis of EPSG:2180
    _wood(engine, 499_500)

    extent = _extent(engine)
    with engine.connect() as connection:
        north = connection.execute(
            text("SELECT max(ST_YMax(ST_Transform(geom, 4326))) FROM land_cover")
        ).scalar_one()

    assert extent is not None
    assert extent[3] >= round(north, 6)


def test_the_extents_of_the_start_serve_the_first_request(engine, scans):
    _wood(engine, 282_000)

    with Session(engine) as db:
        start_extents(db, TABLE)
    _settled()

    assert _extent(engine) is not None
    assert scans == ["extents"]
