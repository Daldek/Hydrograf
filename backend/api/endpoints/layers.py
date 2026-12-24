"""
The commands of the group ``layers`` (ADR-091).

What the layers panel of the map needs to know of the server's data: which optional
layers hold any, the thresholds of the precomputed stream network and sub-catchments,
from which a delineation's ``threshold_m2`` is chosen, the providers' lines of what the
layers show, the map's layers with where each is read, and those that are no tiles: an
image or the features of a layer.
"""

import base64
import json
import logging
from collections.abc import Iterable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from api.endpoints import ogcapi
from api.envelope import Outcome
from core import map_files
from core.attribution import (
    CATCHMENT,
    ELEVATION,
    LAYER_KINDS,
    SOILS,
    TOPOGRAPHY,
    instance_lines,
)
from core.config import get_settings
from core.data_sources import instance_vertical_crs
from core.errors import NoDataError
from models.schemas import (
    LayerAttribution,
    LayerAvailability,
    LayerExportQuery,
    LayerGeoJson,
    LayerImage,
    LayerImageQuery,
    LayerThresholds,
    MapLayers,
    NoOptions,
)

logger = logging.getLogger(__name__)


def _sewer_shown(db: Session) -> bool:
    """Whether others may see the sewers (HYDROGRAF_SEWER_PUBLIC) and there are any."""
    if not get_settings().hydrograf_sewer_public:
        return False
    try:
        return bool(
            db.execute(
                text(
                    "SELECT EXISTS (SELECT 1 FROM sewer_network)"
                    " OR EXISTS (SELECT 1 FROM sewer_nodes)"
                )
            ).scalar()
        )
    except Exception as e:
        logger.warning("Sewer availability check failed: %s", e)
        db.rollback()
        return False


def layer_availability(options: NoOptions, db: Session) -> Outcome:
    """
    Report which optional map layers have data: ``layers availability``.

    Public, read-only; lets the layers panel hide entries whose tiles
    would always be empty.

    Returns
    -------
    Outcome
        ``LayerAvailability``: ``sewer`` is True when the operator offers the sewer
        network to others and it or its nodes hold at least one row (False when the
        tables cannot be read).
    """
    return Outcome(LayerAvailability(sewer=_sewer_shown(db)))


def layer_thresholds(options: NoOptions, db: Session) -> Outcome:
    """
    List the flow accumulation thresholds of the data: ``layers thresholds``.

    Queries distinct threshold_m2 from stream_network and stream_catchments
    so the frontend can build dropdown options dynamically.

    Returns
    -------
    Outcome
        ``LayerThresholds``; ``catchments`` is empty while stream_catchments does not
        exist yet.
    """
    streams_rows = db.execute(
        text("SELECT DISTINCT threshold_m2 FROM stream_network ORDER BY threshold_m2")
    ).fetchall()
    streams = [row[0] for row in streams_rows]

    try:
        catchments_rows = db.execute(
            text(
                "SELECT DISTINCT threshold_m2"
                " FROM stream_catchments ORDER BY threshold_m2"
            )
        ).fetchall()
        catchments = [row[0] for row in catchments_rows]
    except Exception:
        catchments = []

    return Outcome(LayerThresholds(streams=streams, catchments=catchments))


def lines_of_layers() -> LayerAttribution:
    """Return the lines of the service's data and of each kind of the map's layers."""
    directory = get_settings().frontend_data_dir

    def lines(uses: Iterable[str]) -> dict[str, tuple[str, ...]]:
        return asdict(instance_lines(uses, directory))

    return LayerAttribution.model_validate(
        {
            **lines(CATCHMENT),
            "layers": {kind: lines(uses) for kind, uses in LAYER_KINDS.items()},
        }
    )


def layer_attribution(options: NoOptions, db: Session) -> Outcome:
    """
    Give the providers' lines of the map's layers: ``layers attribution``.

    Returns
    -------
    Outcome
        ``LayerAttribution``: every line of the service's data, and those of each kind
        of data the layers show.
    """
    return Outcome(lines_of_layers())


def _streams(db: Session) -> dict[str, Any] | None:
    """Return the streams' collections by threshold, None without any streams."""
    found = db.execute(text("SELECT DISTINCT threshold_m2 FROM stream_network"))
    thresholds = {row[0] for row in found.fetchall()}
    collections = [
        collection
        for collection in ogcapi.COLLECTIONS.values()
        if collection.threshold_m2 in thresholds
    ]
    if not collections:
        return None
    first = collections[0]
    metadata = Path(get_settings().frontend_tiles_dir) / "tiles_metadata.json"
    try:
        tiles = json.loads(metadata.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        tiles = {}
    return {
        "collections": {str(c.threshold_m2): c.id for c in collections},
        "bounds": tiles.get("bounds") or ogcapi.extent(first, db),
        "min_zoom": first.min_zoom,
        "max_zoom": first.max_zoom,
        "threshold_min_zoom": tiles.get("threshold_min_zoom", {}),
    }


def _tiles_of(collection: ogcapi.Collection) -> dict[str, Any]:
    return {
        "collection": collection.id,
        "min_zoom": collection.min_zoom,
        "max_zoom": collection.max_zoom,
    }


def describe_layers(options: NoOptions, db: Session) -> Outcome:
    """
    Describe the layers of the map this instance has: ``layers describe``.

    Returns
    -------
    Outcome
        ``MapLayers``; a layer the instance does not have is absent.
    """
    directory = get_settings().frontend_data_dir
    collections = ogcapi.served()
    layers: dict[str, Any] = {}

    streams = _streams(db)
    if streams is not None:
        layers["streams"] = streams
    if db.execute(text("SELECT EXISTS (SELECT 1 FROM land_cover)")).scalar():
        layers["land_cover"] = _tiles_of(collections["hydrograf-land-cover"])
    tiles = map_files.raster(directory, map_files.TERRAIN_TILES)
    image = map_files.raster(directory, map_files.IMAGES["terrain"])
    terrain = tiles or image
    if terrain is not None:
        layers["terrain"] = {
            "vertical_crs": instance_vertical_crs(directory),
            **terrain,
            "image": image is not None,
        }
        if tiles is not None:
            layers["terrain"] |= _tiles_of(collections["hydrograf-terrain"])
    depressions = map_files.raster(directory, map_files.IMAGES["depressions"])
    if depressions is not None:
        layers["depressions"] = depressions
    for layer in map_files.GEOJSON:
        if map_files.has_geojson(directory, layer):
            layers[layer] = {}
    if _sewer_shown(db):
        layers["sewer"] = _tiles_of(ogcapi.SEWER)
    return Outcome(MapLayers.model_validate(layers).model_dump(exclude_none=True))


def _missing(layer: str) -> NoDataError:
    return NoDataError("layer_missing", reason="layer_missing", layer=layer)


def layer_image(options: LayerImageQuery, db: Session) -> Outcome:
    """
    Give a layer that is one image: ``layers image``.

    Raises
    ------
    NoDataError
        ``no_data`` (404, ``layer_missing``) when the instance has no such image.
    """
    directory = get_settings().frontend_data_dir
    meta = map_files.raster(directory, map_files.IMAGES[options.layer])
    png = map_files.image(directory, options.layer)
    if meta is None or png is None:
        raise _missing(options.layer)
    return Outcome(
        LayerImage(
            layer=options.layer,
            media_type="image/png",
            bounds=meta["bounds"],
            data_base64=base64.b64encode(png).decode("ascii"),
            **asdict(instance_lines(ELEVATION, directory)),
        ),
        cache_control=ogcapi.OPEN,
    )


def layer_export(options: LayerExportQuery, db: Session) -> Outcome:
    """
    Give the features of a layer as GeoJSON: ``layers export``.

    Raises
    ------
    NoDataError
        ``no_data`` (404, ``layer_missing``) when the instance has no such layer.
    """
    directory = get_settings().frontend_data_dir
    features = map_files.geojson(directory, options.layer)
    if features is None:
        raise _missing(options.layer)
    uses = SOILS if options.layer == "soils" else TOPOGRAPHY
    return Outcome(
        LayerGeoJson(
            layer=options.layer,
            geojson=features,
            **asdict(instance_lines(uses, directory)),
        ),
        cache_control=ogcapi.OPEN,
    )
