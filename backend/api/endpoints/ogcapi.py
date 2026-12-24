"""
OGC API – Tiles of the map's layers, ``/ogcapi/`` (Nogat AGI-6.1, AGI-6.9, ADR-100).

The landing page, ``conformance``, ``collections`` and the one tile matrix set,
``WebMercatorQuad``. A tile is MVT at
``collections/<id>/tiles/WebMercatorQuad/<z>/<y>/<x>``, the row before the column, and
byte for byte the one the map gets: that of ``/tiles/`` where
``scripts/generate_tiles.py`` wrote the threshold, else that of ``/api/tiles/``
(``api/endpoints/tiles.py``). A client of the standard sends no parameter of Hydrograf's
own, so the threshold of the streams is part of the collection's id; every id is unique
in the ecosystem.

The links are absolute, since QGIS and GDAL follow an ``href`` as it comes: the scheme
and ``Host`` of the request, and before ``/ogcapi/`` the prefix a proxy sends.
"""

import json
import math
from collections.abc import Callable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any, Final

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from api import API_BASE
from api.endpoints import tiles
from api.traffic import is_proxy
from core.attribution import DRAINAGE, TOPOGRAPHY, instance_lines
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
    layer : str
        The layer's name inside the tiles.
    geometry_dimension : int
        1 for lines, 2 for polygons.
    properties : dict[str, dict[str, str]]
        The JSON Schema of the features' properties.
    uses : tuple[str, ...]
        The providers' products it is made of (``core.attribution``).
    table : str
        The table whose extent is the collection's.
    tile : Callable[[int, int, int, Session], Response]
        The answer of ``/api/tiles/`` for z, x and y.
    threshold_m2 : int or None
        The streams' threshold, by which the pre-generated tiles are known.
    """

    id: str
    title: str
    description: str
    layer: str
    geometry_dimension: int
    properties: dict[str, dict[str, str]]
    uses: tuple[str, ...]
    table: str
    tile: Callable[[int, int, int, Session], Response]
    threshold_m2: int | None = None


def _area(threshold_m2: int) -> str:
    if threshold_m2 < 1_000_000:
        return f"{threshold_m2 // 10_000} ha"
    return f"{threshold_m2 // 1_000_000} km²"


def _streams(threshold_m2: int) -> Collection:
    def tile(z: int, x: int, y: int, db: Session) -> Response:
        return tiles.get_streams_mvt(z, x, y, threshold_m2, db)

    return Collection(
        id=f"hydrograf-streams-{threshold_m2}",
        title=f"Streams from {_area(threshold_m2)}",
        description=(
            "Flow lines computed from the terrain model, from the place where they "
            f"drain at least {_area(threshold_m2)}. Computed, not surveyed: a line "
            "may be dry, or a ditch."
        ),
        layer="streams",
        geometry_dimension=1,
        properties={
            "strahler_order": {"type": "integer", "title": "Strahler order"},
            "length_m": {"type": "number", "title": "Length [m]"},
            "upstream_area_km2": {"type": "number", "title": "Drained area [km²]"},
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
            layer="landcover",
            geometry_dimension=2,
            properties={
                "category": {"type": "string", "title": "Class"},
                "bdot_class": {"type": "string", "title": "BDOT10k class"},
            },
            uses=tuple(TOPOGRAPHY),
            table="land_cover",
            tile=tiles.get_landcover_tile,
        ),
    )
}


def link_base(request: Request) -> str:
    """Return the absolute address of ``/ogcapi`` the client of ``request`` uses."""
    scheme, prefix = request.url.scheme, ""
    if is_proxy(request.client.host if request.client else ""):
        sent = request.headers.get("x-forwarded-proto", "").split(",")[-1].strip()
        if sent in ("http", "https"):
            scheme = sent
        if get_settings().hydrograf_proxy_prefix:
            prefix = request.headers.get("x-forwarded-prefix", "").rstrip("/")
            if not prefix.startswith("/") or prefix.startswith("//"):
                prefix = ""
    return f"{scheme}://{request.headers['host']}{prefix}/ogcapi"


def _link(
    href: str, rel: str, title: str, media: str = JSON, **more: Any
) -> dict[str, Any]:
    return {"href": href, "rel": rel, "type": media, "title": title, **more}


def _collection(collection_id: str) -> Collection:
    if collection_id not in COLLECTIONS:
        raise NotFoundError(
            "unknown_collection", reason="unknown_collection", collection=collection_id
        )
    return COLLECTIONS[collection_id]


def _check_tms(tms: str) -> None:
    if tms != TMS:
        raise NotFoundError(
            "unknown_tile_matrix_set",
            reason="unknown_tile_matrix_set",
            tms=tms,
            allowed=[TMS],
        )


def _extent(collection: Collection, db: Session) -> list[float] | None:
    """Return the WGS84 bounding box of the collection's table, None without rows."""
    row = db.execute(
        text(
            "SELECT ST_XMin(b), ST_YMin(b), ST_XMax(b), ST_YMax(b) FROM (SELECT "
            "ST_Transform(ST_SetSRID(ST_Extent(geom), 2180), 4326) AS b "
            f"FROM {collection.table}) AS e"
        )
    ).one()
    return None if row[0] is None else [round(float(v), 6) for v in row]


def _describe(
    collection: Collection, base: str, extent: list[float] | None
) -> dict[str, Any]:
    here = f"{base}/collections/{collection.id}"
    lines = instance_lines(collection.uses, get_settings().frontend_data_dir)
    document: dict[str, Any] = {
        "id": collection.id,
        "title": collection.title,
        "description": " ".join([collection.description, *lines.attribution]),
        "attribution": " · ".join(lines.attribution),
        "dataType": "vector",
        "crs": [CRS84, WEB_MERCATOR],
        "links": [
            _link(here, "self", "This collection"),
            _link(f"{here}/tiles", f"{REL}tilesets-vector", "Its tile sets"),
            _link(GUGIK_TERMS, "license", "GUGiK's conditions of reuse", "text/html"),
        ],
    }
    if extent is not None:
        document["extent"] = {"spatial": {"bbox": [extent], "crs": CRS84}}
    return document


@router.get("/")
def landing(request: Request) -> dict[str, Any]:
    """Answer the landing page."""
    base = link_base(request)
    root = base.removesuffix("/ogcapi")
    return {
        "title": "Hydrograf",
        "description": "Streams and land cover of the area this server has data of, "
        "as vector tiles.",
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
    extents: dict[str, list[float] | None] = {}
    listed = []
    for collection in COLLECTIONS.values():
        if collection.table not in extents:
            extents[collection.table] = _extent(collection, db)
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
    return _describe(collection, link_base(request), _extent(collection, db))


def _tile_range(extent: list[float], z: int) -> dict[str, Any]:
    """Return the rows and columns of matrix ``z`` that ``extent`` touches."""
    west, south, east, north = extent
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
    here = f"{base}/collections/{collection.id}/tiles/{TMS}"
    return {
        "title": collection.title,
        "dataType": "vector",
        "crs": WEB_MERCATOR,
        "tileMatrixSetURI": TMS_URI,
        "links": [
            _link(here, "self", "This tile set"),
            _link(f"{base}/tileMatrixSets/{TMS}", f"{REL}tiling-scheme", TMS),
            _link(
                f"{here}/{{tileMatrix}}/{{tileRow}}/{{tileCol}}",
                "item",
                "The tiles",
                MVT,
                templated=True,
            ),
        ],
    }


@router.get("/collections/{collection_id}/tiles")
def tilesets(collection_id: str, request: Request) -> dict[str, Any]:
    """List the tile sets of a collection: one."""
    collection, base = _collection(collection_id), link_base(request)
    return {
        "links": [
            _link(f"{base}/collections/{collection.id}/tiles", "self", "This document")
        ],
        "tilesets": [_tileset(collection, base)],
    }


@router.get("/collections/{collection_id}/tiles/{tms}")
def tileset(
    collection_id: str, tms: str, request: Request, db: Session = Depends(get_db)
) -> dict[str, Any]:
    """Describe a tile set, with the tiles its data touch.

    GDAL asks for every tile of the limits, so they are those of the data.
    """
    collection = _collection(collection_id)
    _check_tms(tms)
    extent = _extent(collection, db)
    document = _tileset(collection, link_base(request))
    document["layers"] = [
        {
            "id": collection.layer,
            "dataType": "vector",
            "geometryDimension": collection.geometry_dimension,
            "minTileMatrix": str(MIN_ZOOM),
            "maxTileMatrix": str(MAX_ZOOM),
            "propertiesSchema": {
                "type": "object",
                "properties": collection.properties,
            },
        }
    ]
    if extent is not None:
        document["boundingBox"] = {
            "lowerLeft": extent[:2],
            "upperRight": extent[2:],
            "crs": CRS84,
        }
        document["tileMatrixSetLimits"] = [
            _tile_range(extent, z) for z in range(MIN_ZOOM, MAX_ZOOM + 1)
        ]
    return document


@router.get("/collections/{collection_id}/tiles/{tms}/{z}/{row}/{col}")
def tile(
    collection_id: str,
    tms: str,
    z: int,
    row: int,
    col: int,
    db: Session = Depends(get_db),
) -> Response:
    """Answer a tile; 204 where the collection has nothing."""
    collection = _collection(collection_id)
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
        content = bytes(collection.tile(z, col, row, db).body)
    return Response(
        content=content or None,
        status_code=200 if content else 204,
        media_type=MVT if content else None,
        # A new run of the pipeline replaces the pre-generated tiles, which the map
        # never caches either
        headers={
            "Cache-Control": "no-store"
            if not content or static is not None
            else "public, max-age=86400"
        },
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
