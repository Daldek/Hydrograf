"""Hydrologic soil groups (HSG) of an area as polygons, from Kartograf's raster.

The one rule of the soil groups of Hydrograf (ADR-097), used by bootstrap step 5 and by
the CN computed from Kartograf's data (``core/cn_calculator.py``): the raster on cells
of 250 m in EPSG:2180, a cell without data takes the group of the nearest cell that has
one, and the polygon says so (``assumed``), so the share of a watershed whose soil was
not read but assumed can be reported. The soil under the wetlands of BDOT10k is group D
afterwards (``scripts.import_landcover.soils_with_wetlands``, ADR-078).
"""

import logging
from pathlib import Path
from typing import Any, NamedTuple

from core.cn_tables import HSG_GROUPS

logger = logging.getLogger(__name__)

# The cell of the soil groups [m]: the resolution of SoilGrids
CELL_M = 250.0
# Fragments of a cell below this area are left out [m²]
MIN_POLYGON_M2 = 50.0


class SoilPiece(NamedTuple):
    """A polygon of one soil group.

    ``geom`` is a polygon in EPSG:2180, ``group`` one of ``HSG_GROUPS`` and ``assumed``
    tells that the soil data have no group there: it is the nearest one with data, or
    the one the operator gave (``soil.default_hsg``).
    """

    geom: Any
    group: str
    assumed: bool


def soil_polygons(
    raster: Path,
    bbox: tuple[float, float, float, float],
    default_group: str | None = None,
) -> list[SoilPiece]:
    """Return the soil groups of an area as polygons that cover it.

    Parameters
    ----------
    raster : Path
        Kartograf's HSG raster (uint8: 1 A, 2 B, 3 C, 4 D, 0 no data), any CRS.
    bbox : tuple[float, float, float, float]
        The area ``(min_x, min_y, max_x, max_y)`` in EPSG:2180 [m].
    default_group : str, optional
        The group of an area without any soil data, given by the operator.

    Returns
    -------
    list[SoilPiece]
        The polygons, not overlapping. Without any data in the area: one polygon of
        ``default_group``, assumed, or none without it.
    """
    import numpy as np
    import rasterio
    from rasterio.features import shapes
    from rasterio.transform import from_bounds
    from rasterio.warp import Resampling, reproject
    from scipy.ndimage import distance_transform_edt
    from shapely.geometry import box, shape

    min_x, min_y, max_x, max_y = bbox
    width = max(1, int((max_x - min_x) / CELL_M))
    height = max(1, int((max_y - min_y) / CELL_M))
    transform = from_bounds(min_x, min_y, max_x, max_y, width, height)
    codes = np.zeros((height, width), dtype=np.uint8)
    with rasterio.open(raster) as src:
        reproject(
            source=rasterio.band(src, 1),
            destination=codes,
            src_transform=src.transform,
            src_crs=src.crs,
            dst_transform=transform,
            dst_crs="EPSG:2180",
            resampling=Resampling.nearest,
        )

    groups = len(HSG_GROUPS)
    missing = (codes < 1) | (codes > groups)
    if missing.all():
        if default_group is None:
            return []
        logger.warning(
            "HSG: no soil data in the area, group %s of soil.default_hsg", default_group
        )
        return [SoilPiece(box(*bbox), default_group, True)]
    if missing.any():
        nearest = distance_transform_edt(
            missing, return_distances=False, return_indices=True
        )
        # An assumed group is its code after the groups, so it is a polygon of its own
        codes = np.where(missing, codes[tuple(nearest)] + groups, codes)
        logger.info(
            "HSG: %d of %d cells without data take the nearest group",
            missing.sum(),
            codes.size,
        )

    pieces = []
    for geometry, value in shapes(codes.astype(np.uint8), transform=transform):
        geom = shape(geometry)
        if geom.area >= MIN_POLYGON_M2:
            code = int(value) - 1
            pieces.append(SoilPiece(geom, HSG_GROUPS[code % groups], code >= groups))
    return pieces
