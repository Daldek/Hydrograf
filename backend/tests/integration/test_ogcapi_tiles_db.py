"""The tiles of the OGC API against PostGIS: those of the map (ADR-100)."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from api.endpoints.ogcapi import COLLECTIONS
from api.main import app
from core.database import get_db
from tests.conftest_db import requires_db
from tests.scratch_db import scratch_database

pytestmark = [pytest.mark.db, requires_db]

# A stream and a wood of some 3 km near (51.0 N, 15.9 E), EPSG:2180
LINE = "LINESTRING(282000 356000, 283000 357500, 285000 358000)"
WOOD = "MULTIPOLYGON(((282000 356000, 285000 356000, 285000 359000, 282000 356000)))"
THRESHOLDS = (10000, 100000)
MAP_TILES = {
    **{
        f"hydrograf-streams-{threshold}": (
            f"/api/tiles/streams/{{z}}/{{x}}/{{y}}.pbf?threshold={threshold}"
        )
        for threshold in (10000, 100000, 1000000, 10000000)
    },
    "hydrograf-land-cover": "/api/tiles/landcover/{z}/{x}/{y}.pbf",
}


@pytest.fixture(scope="module")
def client():
    with scratch_database() as url:
        engine = create_engine(url)
        with engine.begin() as connection:
            for threshold in THRESHOLDS:
                connection.execute(
                    text(
                        "INSERT INTO stream_network (geom, threshold_m2, segment_idx, "
                        "strahler_order, length_m, upstream_area_km2, source) VALUES "
                        "(ST_GeomFromText(:geom, 2180), :threshold, 1, 2, 3900, 4.5, "
                        "'DEM_DERIVED')"
                    ),
                    {"geom": LINE, "threshold": threshold},
                )
            connection.execute(
                text(
                    "INSERT INTO land_cover (geom, category, imperviousness, "
                    "bdot_class) VALUES (ST_GeomFromText(:geom, 2180), 'las', 0, "
                    "'PTLZ')"
                ),
                {"geom": WOOD},
            )
        with Session(engine) as session:
            app.dependency_overrides[get_db] = lambda: session
            yield TestClient(app)
        app.dependency_overrides.pop(get_db)
        engine.dispose()


@pytest.mark.parametrize("collection", sorted(COLLECTIONS))
def test_every_tile_of_the_limits_is_the_one_of_the_map(client, collection):
    tiles = f"/ogcapi/collections/{collection}/tiles/WebMercatorQuad"
    limits = client.get(tiles).json()["tileMatrixSetLimits"]
    drawn = 0
    for limit in limits:
        z = int(limit["tileMatrix"])
        if z > 14:
            break
        for row in range(limit["minTileRow"], limit["maxTileRow"] + 1):
            for col in range(limit["minTileCol"], limit["maxTileCol"] + 1):
                own = client.get(f"{tiles}/{z}/{row}/{col}")
                map_tile = client.get(MAP_TILES[collection].format(z=z, x=col, y=row))

                assert own.content == map_tile.content
                assert own.status_code == (200 if map_tile.content else 204)
                if own.content:
                    drawn += 1
                    assert own.headers["content-type"] == (
                        "application/vnd.mapbox-vector-tile"
                    )

    has_data = collection == "hydrograf-land-cover" or any(
        collection.endswith(f"-{threshold}") for threshold in THRESHOLDS
    )
    assert (drawn > 0) == has_data


@pytest.mark.parametrize("collection", ["hydrograf-streams-10000"])
def test_nothing_lies_outside_the_limits(client, collection):
    """The limits hold every tile with data: their neighbours are empty."""
    tiles = f"/ogcapi/collections/{collection}/tiles/WebMercatorQuad"
    limit = client.get(tiles).json()["tileMatrixSetLimits"][13 - 7]
    rows = range(limit["minTileRow"] - 1, limit["maxTileRow"] + 2)
    cols = range(limit["minTileCol"] - 1, limit["maxTileCol"] + 2)

    for row in rows:
        for col in cols:
            if row in (rows[0], rows[-1]) or col in (cols[0], cols[-1]):
                assert client.get(f"{tiles}/13/{row}/{col}").status_code == 204


@pytest.mark.parametrize(
    ("path", "reason"),
    [
        ("WorldCRS84Quad/10/340/560", "unknown_tile_matrix_set"),
        ("WebMercatorQuad/10/1024/560", "unknown_tile"),
        ("WebMercatorQuad/25/0/0", "unknown_tile"),
    ],
)
def test_a_tile_that_cannot_exist_is_a_problem(client, path, reason):
    response = client.get(f"/ogcapi/collections/hydrograf-land-cover/tiles/{path}")

    assert response.status_code == 404
    assert response.json()["details"]["reason"] == reason
