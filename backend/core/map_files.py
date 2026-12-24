"""The files of the map's layers that the pipeline writes (Nogat ECO-120).

A bootstrap leaves the image of the terrain and its tiles, the image of the depressions
and the GeoJSON of the lakes, the BDOT10k streams and the soil groups in
``<frontend_data_dir>``. nginx serves them to Hydrograf's own page under ``/data/``; the
commands of the group ``layers`` and the collection of the terrain read them here. Each
is read as it is now, so a new run of the pipeline needs no restart.
"""

import json
import logging
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Final

logger = logging.getLogger(__name__)

# The metadata of the terrain's tiles, whose directory has the same name
TERRAIN_TILES: Final = "dem_tiles"
# An image and its metadata: ``<name>.png`` and ``<name>.json``
IMAGES: Final = {"terrain": "dem", "depressions": "depressions"}
GEOJSON: Final = {
    "lakes": "bdot_lakes.geojson",
    "bdot_streams": "bdot_streams.geojson",
    "soils": "soil_hsg.geojson",
}


def _read(path: Path) -> dict[str, Any] | None:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as error:
        logger.warning("%s cannot be read: %s", path, error)
        return None
    return document if isinstance(document, dict) else None


def raster(directory: str, name: str) -> dict[str, Any] | None:
    """Return the metadata of a raster layer, None when the pipeline left none.

    Parameters
    ----------
    directory : str
        ``Settings.frontend_data_dir``.
    name : str
        ``TERRAIN_TILES`` or a value of ``IMAGES``.

    Returns
    -------
    dict[str, Any] or None
        The members of ``<name>.json``, with ``bounds`` as west, south, east and north
        in WGS84 degrees and ``generated_at`` as RFC 3339 where the file has it.
    """
    meta = _read(Path(directory) / f"{name}.json")
    if meta is None:
        return None
    (south, west), (north, east) = meta["bounds"]
    found = {**meta, "bounds": [west, south, east, north]}
    if "generated_at" in meta:
        moment = datetime.fromtimestamp(meta["generated_at"], UTC)
        found["generated_at"] = moment.isoformat().replace("+00:00", "Z")
    return found


def image(directory: str, layer: str) -> bytes | None:
    """Return the PNG of ``layer``, a key of ``IMAGES``; None without one."""
    try:
        return (Path(directory) / f"{IMAGES[layer]}.png").read_bytes()
    except OSError:
        return None


def has_geojson(directory: str, layer: str) -> bool:
    """Whether the instance has the file of ``layer``, a key of ``GEOJSON``."""
    return (Path(directory) / GEOJSON[layer]).is_file()


def geojson(directory: str, layer: str) -> dict[str, Any] | None:
    """Return the FeatureCollection of ``layer``, a key of ``GEOJSON``."""
    return _read(Path(directory) / GEOJSON[layer])


def terrain_tile(directory: str, z: int, x: int, y: int) -> bytes:
    """Return a tile of the terrain, a PNG, empty where there is none."""
    path = Path(directory) / TERRAIN_TILES / str(z) / str(x) / f"{y}.png"
    return path.read_bytes() if path.is_file() else b""
