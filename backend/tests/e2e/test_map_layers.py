"""The map's layers of an instance as another page reads them (ADR-103, ADR-104).

What the pipeline left in the database and in its files comes back by the public routes
alone: every layer ``layers describe`` names has tiles, an image or features.
"""

import base64
import json
import shutil
import urllib.request
from typing import Any

import pytest


def _get(address: str) -> tuple[int, bytes]:
    with urllib.request.urlopen(address, timeout=60) as response:
        return response.status, response.read()


def _result(site: str, path: str) -> dict[str, Any]:
    result: dict[str, Any] = json.loads(_get(f"{site}/api/v1/layers/{path}")[1])[
        "result"
    ]
    return result


def _drawn_tile(site: str, collection: str, tiles: str) -> bytes:
    """The first tile with data of the collection."""
    sets = f"{site}/ogcapi/collections/{collection}/{tiles}/WebMercatorQuad"
    for limit in json.loads(_get(sets)[1])["tileMatrixSetLimits"]:
        for row in range(limit["minTileRow"], limit["maxTileRow"] + 1):
            for col in range(limit["minTileCol"], limit["maxTileCol"] + 1):
                status, tile = _get(f"{sets}/{limit['tileMatrix']}/{row}/{col}")
                if status == 200:
                    return tile
    raise AssertionError(f"no tile of {collection} has data")


@pytest.fixture(scope="module")
def layers(site: str) -> dict[str, Any]:
    return _result(site, "describe")


def test_every_layer_of_the_pipeline_is_described(layers):
    assert set(layers) == {
        "schema",
        "streams",
        "land_cover",
        "terrain",
        "depressions",
        "lakes",
        "bdot_streams",
        "soils",
        "sewer",
    }


def test_the_vector_layers_have_tiles(site, layers):
    collections = [
        *layers["streams"]["collections"].values(),
        layers["land_cover"]["collection"],
        layers["sewer"]["collection"],
    ]
    for collection in collections:
        assert _drawn_tile(site, collection, "tiles")


@pytest.mark.skipif(not shutil.which("gdal2tiles.py"), reason="needs gdal2tiles.py")
def test_the_terrain_has_tiles(site, layers):
    tile = _drawn_tile(site, layers["terrain"]["collection"], "map/tiles")

    assert tile.startswith(b"\x89PNG")


@pytest.mark.parametrize("layer", ["terrain", "depressions"])
def test_the_images_are_given_whole(site, layers, layer):
    image = _result(site, f"image?layer={layer}")

    assert base64.b64decode(image["data_base64"]).startswith(b"\x89PNG")
    # The terrain's described bounds are those of its tiles, some metres off
    assert image["bounds"] == pytest.approx(layers[layer]["bounds"], abs=1e-4)


@pytest.mark.parametrize("layer", ["lakes", "bdot_streams", "soils"])
def test_the_features_are_given_whole(site, layer):
    exported = _result(site, f"export?layer={layer}")

    assert exported["geojson"]["features"]
