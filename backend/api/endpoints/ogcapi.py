"""
The collections of the map's layers by OGC API – Common, ``/ogcapi/`` (Nogat AGI-6.9).

The landing page, ``conformance`` and ``collections``. A client of the standard sends no
parameter of Hydrograf's own, so the threshold of the streams is part of the
collection's id; every id is unique in the ecosystem (ADR-100).

The links are absolute, since QGIS and GDAL follow an ``href`` as it comes: the scheme
and ``Host`` of the request, and before ``/ogcapi/`` the prefix a proxy sends.
"""

from dataclasses import dataclass
from typing import Any, Final

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.orm import Session

from api import API_BASE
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
)
REL: Final = "http://www.opengis.net/def/rel/ogc/1.0/"
CRS84: Final = "http://www.opengis.net/def/crs/OGC/1.3/CRS84"
JSON: Final = "application/json"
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
    uses : tuple[str, ...]
        The providers' products it is made of (``core.attribution``).
    table : str
        The table whose extent is the collection's.
    """

    id: str
    title: str
    description: str
    uses: tuple[str, ...]
    table: str


def _area(threshold_m2: int) -> str:
    if threshold_m2 < 1_000_000:
        return f"{threshold_m2 // 10_000} ha"
    return f"{threshold_m2 // 1_000_000} km²"


def _streams(threshold_m2: int) -> Collection:
    return Collection(
        id=f"hydrograf-streams-{threshold_m2}",
        title=f"Streams from {_area(threshold_m2)}",
        description=(
            "Flow lines computed from the terrain model, from the place where they "
            f"drain at least {_area(threshold_m2)}. Computed, not surveyed: a line "
            "may be dry, or a ditch."
        ),
        uses=tuple(DRAINAGE),
        table="stream_network",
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
            uses=tuple(TOPOGRAPHY),
            table="land_cover",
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
        "links": [
            _link(here, "self", "This collection"),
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
        "description": "Streams and land cover of the area this server has data of.",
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
