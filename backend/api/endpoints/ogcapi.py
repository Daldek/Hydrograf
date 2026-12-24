"""
OGC API – Tiles of the map's layers, ``/ogcapi/`` (Nogat AGI-6.1, AGI-6.9, ADR-100).

The landing page, ``conformance``, ``collections`` and the one tile matrix set,
``WebMercatorQuad``. A tile is MVT at
``collections/<id>/tiles/WebMercatorQuad/<z>/<y>/<x>``, the row before the column, and
byte for byte the one the map gets: that of ``/tiles/`` where
``scripts/generate_tiles.py`` wrote the threshold, else that of ``/api/tiles/``
(``api/endpoints/tiles.py``). The terrain is an image, so its tiles are PNG, at
``collections/<id>/map/tiles/...``, those of ``/data/dem_tiles/``. A collection the
instance does not have, the terrain before its tiles are made and the sewers without the
operator's word, is in no document. A client of the standard sends no parameter of
Hydrograf's own, so the threshold of the streams is part of the collection's id; every
id is unique in the ecosystem.

The links are absolute, since QGIS and GDAL follow an ``href`` as it comes: the scheme
and ``Host`` of the request, and before ``/ogcapi/`` the prefix a client with a key or a
trusted proxy sends (``api.front``).
"""

import json
import math
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import text
from sqlalchemy.orm import Session
from tuga import absolute_link

from api import API_BASE
from api.endpoints import tiles
from core import map_files
from core.attribution import DRAINAGE, ELEVATION, TOPOGRAPHY, instance_lines
from core.config import get_settings
from core.constants import PIPELINE_THRESHOLDS_M2
from core.database import get_db
from core.errors import NotFoundError

router = APIRouter(prefix="/ogcapi", include_in_schema=False)

CONFORMANCE: Final = (
    "http://www.opengis.net/spec/ogcapi-common-1/1.0/conf/core",
    "http://www.opengis.net/spec/ogcapi-common-1/1.0/conf/landing-page",
    "http://www.opengis.net/spec/ogcapi-common-1/1.0/conf/json",
    "http://www.opengis.net/spec/ogcapi-common-2/1.0/conf/collections",
    "http://www.opengis.net/spec/ogcapi-tiles-1/1.0/conf/core",
    "http://www.opengis.net/spec/ogcapi-tiles-1/1.0/conf/tileset",
    "http://www.opengis.net/spec/ogcapi-tiles-1/1.0/conf/tilesets-list",
    "http://www.opengis.net/spec/ogcapi-tiles-1/1.0/conf/geodata-tilesets",
    "http://www.opengis.net/spec/ogcapi-tiles-1/1.0/conf/mvt",
    "http://www.opengis.net/spec/ogcapi-tiles-1/1.0/conf/png",
    "http://www.opengis.net/spec/tms/2.0/conf/tilematrixset",
    "http://www.opengis.net/spec/tms/2.0/conf/json-tilematrixset",
)
REL: Final = "http://www.opengis.net/def/rel/ogc/1.0/"
CRS84: Final = "http://www.opengis.net/def/crs/OGC/1.3/CRS84"
WEB_MERCATOR: Final = "http://www.opengis.net/def/crs/EPSG/0/3857"
TMS: Final = "WebMercatorQuad"
TMS_URI: Final = f"http://www.opengis.net/def/tilematrixset/OGC/1.0/{TMS}"
JSON: Final = "application/json"
MVT: Final = "application/vnd.mapbox-vector-tile"
PNG: Final = "image/png"
# A tile of open data: a new run of the pipeline is seen within the hour
OPEN: Final = "public, max-age=3600"
# The matrices the tile sets name, those of the pre-generated tiles
MIN_ZOOM: Final = 7
MAX_ZOOM: Final = 18
# The last matrix of WebMercatorQuad
LAST_ZOOM: Final = 24
# The conditions of reuse of GUGiK's data, which every collection is made of
GUGIK_TERMS: Final = (
    "https://www.gov.pl/web/gugik/ponowne-wykorzystanie-informacji-sektora-publicznego"
)


@dataclass(frozen=True)
class Collection:
    """A layer of the map served as a collection.

    Attributes
    ----------
    id : str
        Unique in the ecosystem, registered in its ``ecosystem.yaml``.
    title, description : str
        What the layer shows, in English.
    tile : Callable[[int, int, int, Session], bytes]
        The tile of z, x and y, empty where there is nothing.
    layers : dict[str, tuple[int, dict[str, dict[str, str]]]]
        The layers inside the tiles: the dimension of their geometry, 0 for points, 1
        for lines and 2 for polygons, and the JSON Schema of the features' properties;
        none for an image.
    uses : tuple[str, ...]
        The providers' products it is made of (``core.attribution``).
    table : str or None
        The table whose extent is the collection's.
    bounds : tuple[float, ...] or None
        The extent of a collection without a table.
    threshold_m2 : int or None
        The streams' threshold, by which the pre-generated tiles are known.
    min_zoom, max_zoom : int
        The first and the last matrix with tiles.
    cache_control : str
        Of a tile that is not empty.
    """

    id: str
    title: str
    description: str
    tile: Callable[[int, int, int, Session], bytes]
    layers: dict[str, tuple[int, dict[str, dict[str, str]]]] = field(
        default_factory=dict
    )
    uses: tuple[str, ...] = ()
    table: str | None = None
    bounds: tuple[float, ...] | None = None
    threshold_m2: int | None = None
    min_zoom: int = MIN_ZOOM
    max_zoom: int = MAX_ZOOM
    cache_control: str = OPEN

    @property
    def path(self) -> str:
        """str: Where its tile sets are, below the collection."""
        return "tiles" if self.layers else "map/tiles"

    @property
    def data_type(self) -> str:
        """str: ``vector``, or ``map`` for an image."""
        return "vector" if self.layers else "map"

    @property
    def media_type(self) -> str:
        """str: That of its tiles."""
        return MVT if self.layers else PNG


def _area(threshold_m2: int) -> str:
    if threshold_m2 < 1_000_000:
        return f"{threshold_m2 // 10_000} ha"
    return f"{threshold_m2 // 1_000_000} km²"


def _streams(threshold_m2: int) -> Collection:
    def tile(z: int, x: int, y: int, db: Session) -> bytes:
        return bytes(tiles.get_streams_mvt(z, x, y, threshold_m2, db).body)

    return Collection(
        id=f"hydrograf-streams-{threshold_m2}",
        title=f"Streams from {_area(threshold_m2)}",
        description=(
            "Flow lines computed from the terrain model, from the place where they "
            f"drain at least {_area(threshold_m2)}. Computed, not surveyed: a line "
            "may be dry, or a ditch."
        ),
        layers={
            "streams": (
                1,
                {
                    "strahler_order": {"type": "integer", "title": "Strahler order"},
                    "length_m": {"type": "number", "title": "Length [m]"},
                    "upstream_area_km2": {
                        "type": "number",
                        "title": "Drained area [km²]",
                    },
                },
            )
        },
        uses=tuple(DRAINAGE),
        table="stream_network",
        tile=tile,
        threshold_m2=threshold_m2,
    )


COLLECTIONS: Final = {
    collection.id: collection
    for collection in (
        *(_streams(threshold) for threshold in PIPELINE_THRESHOLDS_M2),
        Collection(
            id="hydrograf-land-cover",
            title="Land cover",
            description=(
                "The land cover of BDOT10k in the classes Hydrograf takes the curve "
                "number from."
            ),
            layers={
                "landcover": (
                    2,
                    {
                        "category": {"type": "string", "title": "Class"},
                        "bdot_class": {"type": "string", "title": "BDOT10k class"},
                    },
                )
            },
            uses=tuple(TOPOGRAPHY),
            table="land_cover",
            tile=lambda z, x, y, db: bytes(tiles.get_landcover_tile(z, x, y, db).body),
        ),
    )
}
# The network an operator loaded, which he alone may offer to others (ADR-103)
SEWER: Final = Collection(
    id="hydrograf-sewer",
    title="Storm sewers",
    description=(
        "The storm sewer network the operator of this server loaded: its pipes and "
        "nodes. Ask the operator for the terms of its owner."
    ),
    layers={
        "sewer_lines": (1, {}),
        "sewer_nodes": (0, {"node_type": {"type": "string", "title": "Role"}}),
    },
    table="sewer_network",
    tile=lambda z, x, y, db: bytes(tiles.get_sewer_mvt(z, x, y, db).body),
    min_zoom=9,
    max_zoom=20,
    cache_control="private, no-store",
)


def terrain() -> Collection | None:
    """Return the collection of the terrain's image, None before its tiles are made."""
    directory = get_settings().frontend_data_dir
    meta = map_files.raster(directory, map_files.TERRAIN_TILES)
    if meta is None:
        return None
    return Collection(
        id="hydrograf-terrain",
        title="Terrain",
        description=(
            "The terrain model as an image: heights in colours from "
            f"{meta['color_min_m']} to {meta['color_max_m']} m above sea level, with "
            "hill shading."
        ),
        uses=tuple(ELEVATION),
        bounds=tuple(meta["bounds"]),
        tile=lambda z, x, y, db: map_files.terrain_tile(directory, z, x, y),
        min_zoom=meta["min_zoom"],
        max_zoom=meta["max_zoom"],
    )


def served() -> dict[str, Collection]:
    """Return the collections of this instance by their ids."""
    collections = dict(COLLECTIONS)
    raster = terrain()
    if raster is not None:
        collections[raster.id] = raster
    if get_settings().hydrograf_sewer_public:
        collections[SEWER.id] = SEWER
    return collections


def link_base(request: Request) -> str:
    """Return the absolute address of ``/ogcapi`` the client of ``request`` uses."""
    return absolute_link(request.scope, "/ogcapi")


def _link(
    href: str, rel: str, title: str, media: str = JSON, **more: Any
) -> dict[str, Any]:
    return {"href": href, "rel": rel, "type": media, "title": title, **more}


def _collection(collection_id: str) -> Collection:
    collection = served().get(collection_id)
    if collection is None:
        raise NotFoundError(
            "unknown_collection", reason="unknown_collection", collection=collection_id
        )
    return collection


def _tiled(collection_id: str, request: Request) -> Collection:
    """Return the collection of a route of tiles, where that kind of tiles is."""
    collection = _collection(collection_id)
    here = f"/collections/{collection_id}/{collection.path}"
    if here not in request.url.path:
        raise NotFoundError(
            "route_not_found", reason="route_not_found", path=request.url.path
        )
    return collection


def _check_tms(tms: str) -> None:
    if tms != TMS:
        raise NotFoundError(
            "unknown_tile_matrix_set",
            reason="unknown_tile_matrix_set",
            tms=tms,
            allowed=[TMS],
        )


def extent(collection: Collection, db: Session) -> list[float] | None:
    """Return the WGS84 bounding box of the collection's data, None without any."""
    if collection.table is None:
        return list(collection.bounds or ()) or None
    row = db.execute(
        text(
            "SELECT ST_XMin(b), ST_YMin(b), ST_XMax(b), ST_YMax(b) FROM (SELECT "
            "ST_Transform(ST_SetSRID(ST_Extent(geom), 2180), 4326) AS b "
            f"FROM {collection.table}) AS e"
        )
    ).one()
    return None if row[0] is None else [round(float(v), 6) for v in row]


def _describe(
    collection: Collection, base: str, box: list[float] | None
) -> dict[str, Any]:
    here = f"{base}/collections/{collection.id}"
    lines = instance_lines(collection.uses, get_settings().frontend_data_dir)
    document: dict[str, Any] = {
        "id": collection.id,
        "title": collection.title,
        "description": " ".join([collection.description, *lines.attribution]),
        "attribution": " · ".join(lines.attribution),
        "dataType": collection.data_type,
        "crs": [CRS84, WEB_MERCATOR],
        "links": [
            _link(here, "self", "This collection"),
            _link(
                f"{here}/{collection.path}",
                f"{REL}tilesets-{collection.data_type}",
                "Its tile sets",
            ),
        ],
    }
    if collection.uses:
        document["links"].append(
            _link(GUGIK_TERMS, "license", "GUGiK's conditions of reuse", "text/html")
        )
    if box is not None:
        document["extent"] = {"spatial": {"bbox": [box], "crs": CRS84}}
    return document


@router.get("/")
def landing(request: Request) -> dict[str, Any]:
    """Answer the landing page."""
    base = link_base(request)
    root = base.removesuffix("/ogcapi")
    return {
        "title": "Hydrograf",
        "description": "Streams, land cover and terrain of the area this server has "
        "data of, as map tiles.",
        "links": [
            _link(f"{base}/", "self", "This document"),
            _link(
                f"{root}{API_BASE}/openapi.json",
                "service-desc",
                "The OpenAPI definition of the server",
                "application/vnd.oai.openapi+json;version=3.1",
            ),
            _link(f"{base}/conformance", "conformance", "The conformance classes"),
            _link(f"{base}/conformance", f"{REL}conformance", "The same"),
            _link(f"{base}/collections", "data", "The collections"),
            _link(f"{base}/collections", f"{REL}data", "The same"),
            _link(f"{base}/tileMatrixSets", f"{REL}tiling-schemes", "Tile matrix sets"),
        ],
    }


@router.get("/conformance")
def conformance() -> dict[str, Any]:
    """List the conformance classes."""
    return {"conformsTo": list(CONFORMANCE)}


@router.get("/collections")
def collections(request: Request, db: Session = Depends(get_db)) -> dict[str, Any]:
    """List the collections."""
    base = link_base(request)
    extents: dict[str | None, list[float] | None] = {}
    listed = []
    for collection in served().values():
        if collection.table not in extents:
            extents[collection.table] = extent(collection, db)
        listed.append(_describe(collection, base, extents[collection.table]))
    return {
        "links": [_link(f"{base}/collections", "self", "This document")],
        "collections": listed,
    }


@router.get("/collections/{collection_id}")
def one_collection(
    collection_id: str, request: Request, db: Session = Depends(get_db)
) -> dict[str, Any]:
    """Describe one collection."""
    collection = _collection(collection_id)
    return _describe(collection, link_base(request), extent(collection, db))


def _tile_range(box: list[float], z: int) -> dict[str, Any]:
    """Return the rows and columns of matrix ``z`` that ``box`` touches."""
    west, south, east, north = box
    size = 1 << z

    def column(lon: float) -> int:
        return min(max(int((lon + 180) / 360 * size), 0), size - 1)

    def row(lat: float) -> int:
        y = (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2
        return min(max(int(y * size), 0), size - 1)

    return {
        "tileMatrix": str(z),
        "minTileRow": row(north),
        "maxTileRow": row(south),
        "minTileCol": column(west),
        "maxTileCol": column(east),
    }


def _tileset(collection: Collection, base: str) -> dict[str, Any]:
    here = f"{base}/collections/{collection.id}/{collection.path}/{TMS}"
    return {
        "title": collection.title,
        "dataType": collection.data_type,
        "crs": WEB_MERCATOR,
        "tileMatrixSetURI": TMS_URI,
        "links": [
            _link(here, "self", "This tile set"),
            _link(f"{base}/tileMatrixSets/{TMS}", f"{REL}tiling-scheme", TMS),
            _link(
                f"{here}/{{tileMatrix}}/{{tileRow}}/{{tileCol}}",
                "item",
                "The tiles",
                collection.media_type,
                templated=True,
            ),
        ],
    }


@router.get("/collections/{collection_id}/tiles")
@router.get("/collections/{collection_id}/map/tiles")
def tilesets(
    request: Request, collection: Collection = Depends(_tiled)
) -> dict[str, Any]:
    """List the tile sets of a collection: one."""
    base = link_base(request)
    here = f"{base}/collections/{collection.id}/{collection.path}"
    return {
        "links": [_link(here, "self", "This document")],
        "tilesets": [_tileset(collection, base)],
    }


@router.get("/collections/{collection_id}/tiles/{tms}")
@router.get("/collections/{collection_id}/map/tiles/{tms}")
def tileset(
    tms: str,
    request: Request,
    collection: Collection = Depends(_tiled),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Describe a tile set, with the tiles its data touch.

    GDAL asks for every tile of the limits, so they are those of the data.
    """
    _check_tms(tms)
    box = extent(collection, db)
    document = _tileset(collection, link_base(request))
    if collection.layers:
        document["layers"] = [
            {
                "id": layer,
                "dataType": "vector",
                "geometryDimension": dimension,
                "minTileMatrix": str(collection.min_zoom),
                "maxTileMatrix": str(collection.max_zoom),
                "propertiesSchema": {"type": "object", "properties": properties},
            }
            for layer, (dimension, properties) in collection.layers.items()
        ]
    if box is not None:
        document["boundingBox"] = {
            "lowerLeft": box[:2],
            "upperRight": box[2:],
            "crs": CRS84,
        }
        document["tileMatrixSetLimits"] = [
            _tile_range(box, z)
            for z in range(collection.min_zoom, collection.max_zoom + 1)
        ]
    return document


@router.get("/collections/{collection_id}/tiles/{tms}/{z}/{row}/{col}")
@router.get("/collections/{collection_id}/map/tiles/{tms}/{z}/{row}/{col}")
def tile(
    tms: str,
    z: int,
    row: int,
    col: int,
    collection: Collection = Depends(_tiled),
    db: Session = Depends(get_db),
) -> Response:
    """Answer a tile; 204 where the collection has nothing."""
    _check_tms(tms)
    if not (0 <= z <= LAST_ZOOM and 0 <= row < 2**z and 0 <= col < 2**z):
        raise NotFoundError(
            "unknown_tile", reason="unknown_tile", z=z, row=row, col=col
        )
    static = _static_tiles(collection)
    if static is not None:
        path = static / str(z) / str(col) / f"{row}.pbf"
        content = path.read_bytes() if path.is_file() else b""
    else:
        content = collection.tile(z, col, row, db)
    return Response(
        content=content or None,
        status_code=200 if content else 204,
        media_type=collection.media_type if content else None,
        headers={"Cache-Control": collection.cache_control if content else "no-store"},
    )


def _static_tiles(collection: Collection) -> Path | None:
    """Return the directory of the pre-generated tiles the map takes, if any."""
    if collection.threshold_m2 is None:
        return None
    directory = Path(get_settings().frontend_tiles_dir)
    metadata = directory / "tiles_metadata.json"
    try:
        stamp = metadata.stat().st_mtime_ns
    except OSError:
        return None
    if collection.threshold_m2 not in _static_thresholds(metadata, stamp):
        return None
    return directory / f"streams_{collection.threshold_m2}"


@lru_cache(maxsize=1)
def _static_thresholds(metadata: Path, stamp: int) -> frozenset[int]:
    """Return the thresholds of ``tiles_metadata.json`` as it was at ``stamp``."""
    try:
        document = json.loads(metadata.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return frozenset()
    # The condition of the map (js/map.js, streamsTiles)
    if not isinstance(document, dict) or document.get("format") != "pbf":
        return frozenset()
    return frozenset(document.get("thresholds") or ())


@router.get("/tileMatrixSets")
def tile_matrix_sets(request: Request) -> dict[str, Any]:
    """List the tile matrix sets: one."""
    link = _link(f"{link_base(request)}/tileMatrixSets/{TMS}", "self", TMS)
    return {
        "tileMatrixSets": [
            {"id": TMS, "title": TMS, "uri": TMS_URI, "crs": WEB_MERCATOR}
            | {"links": [link]}
        ]
    }


@router.get("/tileMatrixSets/{tms}")
def tile_matrix_set(tms: str) -> dict[str, Any]:
    """Answer ``WebMercatorQuad`` as OGC's Tile Matrix Set 2.0 defines it."""
    _check_tms(tms)
    return _web_mercator_quad()


@lru_cache(maxsize=1)
def _web_mercator_quad() -> dict[str, Any]:
    half = 20037508.3427892
    pixel_m = 0.00028
    matrices = []
    for z in range(LAST_ZOOM + 1):
        cell = 2 * half / 256 / 2**z
        matrices.append(
            {
                "id": str(z),
                "scaleDenominator": cell / pixel_m,
                "cellSize": cell,
                "cornerOfOrigin": "topLeft",
                "pointOfOrigin": [-half, half],
                "matrixWidth": 2**z,
                "matrixHeight": 2**z,
                "tileWidth": 256,
                "tileHeight": 256,
            }
        )
    return {
        "id": TMS,
        "title": "Google Maps Compatible for the World",
        "uri": TMS_URI,
        "crs": WEB_MERCATOR,
        "orderedAxes": ["X", "Y"],
        "wellKnownScaleSet": (
            "http://www.opengis.net/def/wkss/OGC/1.0/GoogleMapsCompatible"
        ),
        "tileMatrices": matrices,
    }
