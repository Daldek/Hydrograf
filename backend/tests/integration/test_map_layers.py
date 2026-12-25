"""The map's layers for a page of another server (Nogat ECO-120, ADR-103).

What the pipeline writes for Hydrograf's own map, read by the commands of the group
``layers`` and as the terrain's collection: the same bytes, features and bounds.
"""

import base64
import json
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from api import API_BASE
from api.main import app
from core.config import get_settings
from core.database import get_db
from tests.integration.test_ogcapi import EXTENT, problems

TERRAIN = "/ogcapi/collections/hydrograf-terrain"
TILE = b"\x89PNG of a tile"
IMAGE = b"\x89PNG of the terrain"
LAKES = {
    "type": "FeatureCollection",
    "features": [
        {
            "type": "Feature",
            "properties": {"nazwa": "Staw Żabi"},
            "geometry": {"type": "Point", "coordinates": [15.9, 51.0]},
        }
    ],
}
# The metadata the pipeline writes: south and west, then north and east
RASTER = {
    "bounds": [[50.98, 15.88], [51.05, 16.04]],
    "elevation_min_m": 101.5,
    "elevation_max_m": 260.0,
    "color_min_m": 110.0,
    "color_max_m": 240.0,
    "generated_at": 1798000000,
}


@pytest.fixture
def data(tmp_path, monkeypatch):
    """The directory of an instance without any layer."""
    monkeypatch.setattr(get_settings(), "frontend_data_dir", str(tmp_path))
    monkeypatch.setattr(get_settings(), "frontend_tiles_dir", str(tmp_path / "tiles"))
    return tmp_path


@pytest.fixture
def tiled(data):
    """The same with the terrain's tiles."""
    (data / "dem_tiles/10/557").mkdir(parents=True)
    (data / "dem_tiles/10/557/341.png").write_bytes(TILE)
    (data / "dem_tiles.json").write_text(
        json.dumps({**RASTER, "min_zoom": 8, "max_zoom": 16})
    )
    return data


@pytest.fixture
def client():
    session = MagicMock()
    session.execute.return_value.fetchall.return_value = []
    session.execute.return_value.scalar.return_value = False
    session.execute.return_value.one.return_value = EXTENT
    app.dependency_overrides[get_db] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.pop(get_db)


def _result(client, path):
    response = client.get(f"{API_BASE}/layers/{path}")
    assert response.status_code == 200, response.text
    return response.json()["result"]


def test_an_instance_without_layers_describes_none(client, data):
    assert _result(client, "describe") == {"schema": "hydrograf-map-layers/1"}


def test_the_layers_of_the_files_are_described(client, tiled):
    (tiled / "depressions.json").write_text(
        json.dumps({"bounds": RASTER["bounds"], "max_depth_m": 2.5})
    )
    (tiled / "soil_hsg.geojson").write_text(json.dumps(LAKES))

    layers = _result(client, "describe")

    assert layers == {
        "schema": "hydrograf-map-layers/1",
        "terrain": {
            "bounds": list(EXTENT),
            "generated_at": "2026-12-23T04:26:40Z",
            "color_min_m": 110.0,
            "color_max_m": 240.0,
            "elevation_min_m": 101.5,
            "elevation_max_m": 260.0,
            "image": False,
            "collection": "hydrograf-terrain",
            "min_zoom": 8,
            "max_zoom": 16,
        },
        "depressions": {"bounds": list(EXTENT)},
        "soils": {},
    }


def test_a_terrain_of_one_image_is_no_collection(client, data):
    (data / "dem.json").write_text(json.dumps(RASTER))
    (data / "dem.png").write_bytes(IMAGE)

    terrain = _result(client, "describe")["terrain"]
    image = _result(client, "image?layer=terrain")

    assert terrain["image"] is True
    assert "collection" not in terrain
    assert client.get(TERRAIN).status_code == 404
    assert base64.b64decode(image["data_base64"]) == IMAGE
    assert image["bounds"] == terrain["bounds"] == list(EXTENT)
    assert "Główny Urząd Geodezji i Kartografii" in image["attribution"][0]


def test_the_export_gives_the_features_of_the_file(client, data):
    (data / "bdot_lakes.geojson").write_text(json.dumps(LAKES), encoding="utf-8")

    exported = _result(client, "export?layer=lakes")

    assert exported["geojson"] == LAKES
    assert exported["attribution"]


@pytest.mark.parametrize(
    "path", ["image?layer=terrain", "image?layer=depressions", "export?layer=soils"]
)
def test_a_layer_the_instance_lacks_is_no_data(client, data, path):
    response = client.get(f"{API_BASE}/layers/{path}")

    assert response.status_code == 404
    assert response.json()["code"] == "no_data"
    assert response.json()["details"]["reason"] == "layer_missing"


@pytest.mark.parametrize("path", ["image?layer=../instance", "export?layer=dem"])
def test_no_other_file_can_be_named(client, data, path):
    assert client.get(f"{API_BASE}/layers/{path}").status_code == 400


def test_the_terrain_is_a_collection_of_map_tiles(client, tiled):
    collection = client.get(TERRAIN).json()
    tileset = client.get(f"{TERRAIN}/map/tiles/WebMercatorQuad").json()

    assert problems(collection, "collectionInfo") == []
    assert problems(tileset, "tileSet") == []
    assert collection["dataType"] == tileset["dataType"] == "map"
    assert collection["extent"]["spatial"]["bbox"] == [list(EXTENT)]
    assert [limit["tileMatrix"] for limit in tileset["tileMatrixSetLimits"]] == [
        str(z) for z in range(8, 17)
    ]
    for link in (
        *collection["links"],
        *client.get(f"{TERRAIN}/map/tiles").json()["links"],
    ):
        if link["rel"] != "license":
            assert client.get(link["href"]).status_code == 200, link


def test_a_tile_of_the_terrain_is_the_file_of_the_map(client, tiled):
    tiles = f"{TERRAIN}/map/tiles/WebMercatorQuad"

    tile = client.get(f"{tiles}/10/341/557")
    empty = client.get(f"{tiles}/10/341/558")

    assert (tile.status_code, tile.content) == (200, TILE)
    assert tile.headers["content-type"] == "image/png"
    assert tile.headers["cache-control"] == "public, max-age=3600"
    assert (empty.status_code, empty.headers["cache-control"]) == (204, "no-store")


@pytest.mark.parametrize(
    "path",
    [
        f"{TERRAIN}/tiles/WebMercatorQuad/10/341/557",
        "/ogcapi/collections/hydrograf-land-cover/map/tiles/WebMercatorQuad/10/341/557",
    ],
)
def test_each_collection_has_one_kind_of_tiles(client, tiled, path):
    assert client.get(path).status_code == 404
