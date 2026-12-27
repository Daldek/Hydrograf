"""The vector tiles (MVT) of the map's layers, made by PostGIS (ADR-100).

The collections of ``/ogcapi/`` answer them (``api/endpoints/ogcapi.py``). The geometry
is simplified at one cell during the pipeline; ``ST_AsMVTGeom`` rounds it to the grid of
4096 units of a tile, which is all the reduction a zoom needs.
"""

from typing import Final

from psycopg2.errors import QueryCanceled
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError
from sqlalchemy.orm import Session
from sqlalchemy.sql.elements import TextClause

from core.errors import NotFoundError, StoreUnavailableError

# Half the width of the world in EPSG:3857 [m]
HALF_WORLD_M: Final = 20037508.3427892
# The last matrix of WebMercatorQuad
LAST_ZOOM: Final = 24
# A slow query must not hold a connection of the pool (SEC-008)
TIME_LIMIT_MS: Final = 5000
# When to ask again for a tile that was not made in time
RETRY_AFTER_S: Final = 5

# The first spatial statement of a connection loads PostGIS, GEOS and PROJ with its
# database: 0.05 s, but 7 to 32 s measured where a loaded disk has to read them again
_LOAD_POSTGIS: Final = text("""
    SELECT ST_AsMVTGeom(
        ST_Transform(ST_SetSRID(ST_MakePoint(500000, 300000), 2180), 3857),
        ST_MakeEnvelope(0, 0, 1, 1, 3857)
    )
""")

_STREAMS: Final = text("""
    WITH mvt_data AS (
        SELECT
            ST_AsMVTGeom(
                ST_Transform(s.geom, 3857),
                ST_MakeEnvelope(:xmin, :ymin, :xmax, :ymax, 3857),
                4096, 64, true
            ) AS geom,
            s.strahler_order,
            s.length_m,
            s.upstream_area_km2
        FROM stream_network s
        WHERE s.threshold_m2 = :threshold
          AND s.geom IS NOT NULL
          AND ST_Intersects(
              s.geom,
              ST_Transform(
                  ST_MakeEnvelope(:xmin, :ymin, :xmax, :ymax, 3857),
                  2180
              )
          )
    )
    SELECT ST_AsMVT(mvt_data, 'streams', 4096, 'geom') AS tile
    FROM mvt_data
""")

_LAND_COVER: Final = text("""
    WITH mvt_data AS (
        SELECT
            ST_AsMVTGeom(
                ST_Transform(lc.geom, 3857),
                ST_MakeEnvelope(:xmin, :ymin, :xmax, :ymax, 3857),
                4096, 64, true
            ) AS geom,
            lc.category,
            lc.bdot_class
        FROM land_cover lc
        WHERE lc.geom IS NOT NULL
          AND ST_Intersects(
              lc.geom,
              ST_Transform(
                  ST_MakeEnvelope(:xmin, :ymin, :xmax, :ymax, 3857),
                  2180
              )
          )
    )
    SELECT ST_AsMVT(mvt_data, 'landcover', 4096, 'geom') AS tile
    FROM mvt_data
""")

_SEWER: Final = text("""
    WITH
    bbox AS (
        SELECT
            ST_Transform(
                ST_MakeEnvelope(:xmin, :ymin, :xmax, :ymax, 3857), 2180
            ) AS geom_2180,
            ST_MakeEnvelope(:xmin, :ymin, :xmax, :ymax, 3857) AS geom_3857
    ),
    sewer_lines AS (
        SELECT
            ST_AsMVTGeom(
                ST_Transform(n.geom, 3857), b.geom_3857, 4096, 64, true
            ) AS geom
        FROM sewer_network n, bbox b
        WHERE n.geom IS NOT NULL AND ST_Intersects(n.geom, b.geom_2180)
    ),
    sewer_pts AS (
        SELECT
            ST_AsMVTGeom(
                ST_Transform(p.geom, 3857), b.geom_3857, 4096, 64, true
            ) AS geom,
            p.node_type
        FROM sewer_nodes p, bbox b
        WHERE p.geom IS NOT NULL AND ST_Intersects(p.geom, b.geom_2180)
    )
    SELECT
        COALESCE(
            (SELECT ST_AsMVT(d, 'sewer_lines', 4096, 'geom')
             FROM sewer_lines d WHERE d.geom IS NOT NULL),
            ''::bytea
        )
        ||
        COALESCE(
            (SELECT ST_AsMVT(d, 'sewer_nodes', 4096, 'geom')
             FROM sewer_pts d WHERE d.geom IS NOT NULL),
            ''::bytea
        ) AS tile
""")


def require_tile(z: int, row: int, col: int) -> None:
    """Refuse a tile that WebMercatorQuad does not have, before 2**z is computed.

    Raises
    ------
    NotFoundError
        ``unknown_tile``: ``z`` is not 0 to ``LAST_ZOOM``, or the matrix has no such row
        or column.
    """
    if not (0 <= z <= LAST_ZOOM and 0 <= row < 2**z and 0 <= col < 2**z):
        raise NotFoundError(
            "unknown_tile", reason="unknown_tile", z=z, row=row, col=col
        )


def _tile(db: Session, query: TextClause, z: int, x: int, y: int, **more: int) -> bytes:
    """Return the tile of ``query``, empty where the layer has nothing.

    Raises
    ------
    StoreUnavailableError
        ``tile_timeout``: the query met ``TIME_LIMIT_MS``, or no connection was free.
    """
    size = 2 * HALF_WORLD_M / 2**z
    west, north = -HALF_WORLD_M + x * size, HALF_WORLD_M - y * size
    try:
        _load_postgis(db)
        db.execute(
            text("SELECT set_config('statement_timeout', :limit_ms, true)"),
            {"limit_ms": str(TIME_LIMIT_MS)},
        )
        row = db.execute(
            query,
            {
                "xmin": west,
                "ymin": north - size,
                "xmax": west + size,
                "ymax": north,
                **more,
            },
        ).fetchone()
    except (OperationalError, PoolTimeoutError) as error:
        if isinstance(error, OperationalError) and not isinstance(
            error.orig, QueryCanceled
        ):
            raise
        raise StoreUnavailableError(
            "tile_timeout", reason="tile_timeout", retry_after_s=RETRY_AFTER_S
        ) from error
    return bytes(row[0]) if row and row[0] else b""


def _load_postgis(db: Session) -> None:
    """Load PostGIS into a new connection, outside the time limit of a tile."""
    kept = db.connection().info  # as long as the connection
    if not kept.get("has_postgis"):
        db.execute(_LOAD_POSTGIS)
        kept["has_postgis"] = True


def streams(threshold_m2: int, z: int, x: int, y: int, db: Session) -> bytes:
    """Return a tile of the streams that drain at least ``threshold_m2``."""
    return _tile(db, _STREAMS, z, x, y, threshold=threshold_m2)


def land_cover(z: int, x: int, y: int, db: Session) -> bytes:
    """Return a tile of the land cover of BDOT10k."""
    return _tile(db, _LAND_COVER, z, x, y)


def sewer(z: int, x: int, y: int, db: Session) -> bytes:
    """Return a tile of the storm sewers: the geometry and the role of a node alone."""
    return _tile(db, _SEWER, z, x, y)
