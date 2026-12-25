"""What the API keeps of whole tables is kept by the version of their data.

The version of a table is its file node and its write counters in PostgreSQL's
cumulative statistics: cheap to read, and new after every change.
"""

import logging
import threading
from typing import Final

from sqlalchemy import Connection, Engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# (file node, writes) of each table in the order asked; NULLs for one that is missing
_VERSION_SQL: Final = text("""
    SELECT pg_relation_filenode(t.oid) AS filenode,
           pg_stat_get_tuples_inserted(t.oid) + pg_stat_get_tuples_updated(t.oid)
               + pg_stat_get_tuples_deleted(t.oid) AS writes
    FROM (SELECT n, to_regclass(name) AS oid
          FROM unnest(CAST(:tables AS text[])) WITH ORDINALITY AS u(name, n)) AS t
    ORDER BY t.n
""")

_Extent = tuple[tuple[int | None, ...], list[float] | None]
# The extent of each table with the version of the data it was computed from
_extents: dict[str, _Extent] = {}
# One computation at a time: a scan of a large table takes seconds from a cold disk
_extents_lock = threading.Lock()


def table_version(db: Session, *tables: str) -> tuple[int | None, ...]:
    """Return the version of the data of ``tables``.

    Every row inserted, updated or deleted adds to the counters, and TRUNCATE gives a
    table a new file node. The writer's backend adds a transaction's counts after the
    transaction ends: when it goes idle, but at most once a second (otherwise ten
    seconds later), or when it disconnects. So a new version never comes before the
    rows it counts are committed, and comes seconds after. A reset of the statistics or
    a write that is rolled back changes the version without changing the data.

    Parameters
    ----------
    db : Session
        Database session. PostgreSQL keeps the statistics a transaction read first
        until it ends, so a session reads a new version in a new transaction.
    tables : str
        Names of tables.

    Returns
    -------
    tuple[int | None, ...]
        File node and writes of each table; None for a table that does not exist.
    """
    rows = db.execute(_VERSION_SQL, {"tables": list(tables)}).fetchall()
    return tuple(value for row in rows for value in (row.filenode, row.writes))


def table_extent(db: Session, table: str) -> list[float] | None:
    """Return the WGS84 bounding box of the geometries of ``table``.

    The box is kept in the process with the version of the data, so an answer reads no
    table in full. After a change of the data it is computed again beside the requests,
    which get the former one until then. Only a request that comes before the first
    computation (:func:`start_extents`, at the start of the API) has to wait for it.

    Parameters
    ----------
    db : Session
        Database session. The computation opens a session of its own on the same bind.
    table : str
        Name of a table with ``geom`` in EPSG:2180; never a text of a request.

    Returns
    -------
    list[float] or None
        West, south, east and north in degrees; None for a table without rows.
    """
    kept = _extents.get(table)
    if kept is None:
        with _extents_lock:
            kept = _extents.get(table) or _compute(db, table)
    elif kept[0] != table_version(db, table):
        start_extents(db, table)
    return kept[1]


def start_extents(db: Session, *tables: str) -> None:
    """Compute the extents of ``tables`` in a daemon thread, unless one computes."""
    if _extents_lock.acquire(blocking=False):
        threading.Thread(
            target=_compute_all,
            args=(db.get_bind(), tables),
            name="extents",
            daemon=True,
        ).start()


def _compute_all(bind: Engine | Connection, tables: tuple[str, ...]) -> None:
    try:
        for table in tables:
            with Session(bind) as db:
                _compute(db, table)
    except SQLAlchemyError as error:
        logger.warning("The extents of the map's layers are not computed: %s", error)
    finally:
        _extents_lock.release()


def _compute(db: Session, table: str) -> _Extent:
    """Scan ``table`` and keep its extent; the caller holds the lock."""
    # The version first: rows written meanwhile then make a new one
    version = table_version(db, table)
    # The edges of the box in EPSG:2180 bend in degrees, so not only its corners count
    row = db.execute(
        text(
            "SELECT ST_XMin(b), ST_YMin(b), ST_XMax(b), ST_YMax(b) FROM "
            "(SELECT ST_Transform(ST_Segmentize("
            "ST_SetSRID(ST_Extent(geom)::geometry, 2180), 1000), 4326) AS b "
            f"FROM {table}) AS e"
        )
    ).one()
    box = None if row[0] is None else [round(float(v), 6) for v in row]
    _extents[table] = (version, box)
    return _extents[table]
