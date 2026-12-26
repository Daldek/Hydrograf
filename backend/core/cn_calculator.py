"""
Land cover and CN of a watershed straight from Kartograf's data, without the database.

The same rule as the one of the pipeline (ADR-097), computed in memory: the BDOT10k
packages of the counties become the land cover of ``scripts/import_landcover.py`` (by
kind, with the complexes), SoilGrids the soil groups of ``utils/soil_groups.py`` with
group D under the wetlands, and the pieces of both inside the boundary go through
``core.land_cover.summarize_complexes``. ``determine_cn`` calls it when the database
has no land cover or no soil groups for a watershed.

The two sources are kept differently (ADR-061). The HSG raster of one analysis is read
once and not kept: Kartograf writes it as a plain file into a temporary directory. The
BDOT10k packages of the counties are the cache of raw downloads of the pipeline: they go
into its Kartograf store and a later analysis (or bootstrap) of the same county reuses
them.
"""

import logging
import tempfile
from pathlib import Path
from typing import Any

import shapely
from shapely.geometry import MultiPolygon, Polygon

from core.land_cover import ComplexRow, summarize_complexes, with_coverage
from utils.kartograf_store import (
    DEFAULT_HSG_DEPTH_RULE,
    HSG_DEPTH_RULES,
    download_bdot10k,
)
from utils.soil_groups import SoilPiece, soil_polygons

logger = logging.getLogger(__name__)

# The soil groups are read this far around the watershed [m], so that a gap of
# SoilGrids at its edge (a town, a lake) finds the nearest cell with data
SOIL_MARGIN_M = 5000.0


def land_cover_from_kartograf(
    boundary: Polygon | MultiPolygon, cache_dir: Path, teryt: str | None = None
) -> dict[str, Any] | None:
    """
    Land cover of a watershed with the CN of its soil-cover complexes, from Kartograf.

    Parameters
    ----------
    boundary : Polygon | MultiPolygon
        Watershed boundary in EPSG:2180.
    cache_dir : Path
        Cache directory of the pipeline; the packages go into its Kartograf store,
        ``<cache_dir>/kartograf``.
    teryt : str, optional
        TERYT code of the county (4 digits); None: the counties the boundary meets.

    Returns
    -------
    dict | None
        As ``core.land_cover.get_land_cover_for_boundary``: ``weighted_cn`` None when
        the soil groups are missing; None without land cover.

    Raises
    ------
    kartograf.KartografError
        Kartograf refused the request or its source did not answer.
    """
    from kartograf import BBox

    from scripts.import_landcover import (
        prepare_records,
        read_gpkg_layers,
        read_wetlands,
        soils_with_wetlands,
    )

    bounds: tuple[float, float, float, float] = boundary.bounds
    packages = (
        download_bdot10k(cache_dir, teryt=teryt)
        if teryt
        else download_bdot10k(cache_dir, bbox=BBox(*bounds, crs="EPSG:2180"))
    )
    records: list[dict[str, Any]] = []
    wetlands: list[Any] = []
    for path in packages.values():
        records += prepare_records(read_gpkg_layers(path, bbox=bounds))
        wetlands += read_wetlands(path, bbox=bounds)
    if not records:
        return None
    soils = soils_with_wetlands(soil_groups(bounds), wetlands)
    return with_coverage(
        summarize_complexes(overlay(boundary, records, soils)), boundary.area
    )


def soil_groups(bounds: tuple[float, float, float, float]) -> list[SoilPiece]:
    """
    Soil groups around the bounds of a watershed from SoilGrids, through Kartograf.

    The layers are those of Hydrograf's default ``soil.hsg_depth_rule`` (ADR-079: the
    least permeable layer of 0-100 cm); this path reads no configuration. Nothing of
    the call stays on disk (ADR-061).

    Parameters
    ----------
    bounds : tuple[float, float, float, float]
        ``(min_x, min_y, max_x, max_y)`` in EPSG:2180 [m]; ``SOIL_MARGIN_M`` is added.

    Returns
    -------
    list[SoilPiece]
        The soil polygons; none when SoilGrids has no data there or gave no file.
    """
    from kartograf import BBox, calculate_hsg

    min_x, min_y, max_x, max_y = bounds
    area = (
        min_x - SOIL_MARGIN_M,
        min_y - SOIL_MARGIN_M,
        max_x + SOIL_MARGIN_M,
        max_y + SOIL_MARGIN_M,
    )
    layers = HSG_DEPTH_RULES[DEFAULT_HSG_DEPTH_RULE]
    with tempfile.TemporaryDirectory() as directory:
        report = calculate_hsg(
            output_dir=directory,
            bbox=BBox(*area, crs="EPSG:2180"),
            depth=layers.depth,
            depth_rule=layers.depth_rule,
            cache=False,
        )
        if not report.files:
            reasons = "; ".join(f"{f.unit}: {f.error}" for f in report.failed)
            logger.error("No soil groups from SoilGrids: %s", reasons)
            return []
        return soil_polygons(report.files[0].file.path, area)


def overlay(
    boundary: Polygon | MultiPolygon,
    records: list[dict[str, Any]],
    soils: list[SoilPiece],
) -> list[ComplexRow]:
    """
    Cut the land cover to a watershed and to its soil groups.

    The query of ``core.land_cover`` (``_COMPLEXES_SQL``) in memory.

    Parameters
    ----------
    boundary : Polygon | MultiPolygon
        Watershed boundary in EPSG:2180.
    records : list[dict]
        Land cover records (``scripts.import_landcover.prepare_records``).
    soils : list[SoilPiece]
        Soil polygons in EPSG:2180, not overlapping.

    Returns
    -------
    list[ComplexRow]
        The area of every record in the watershed and of its part on each soil polygon.
    """
    shapely.prepare(boundary)
    covers = shapely.intersection(
        shapely.from_wkb([record["geom_wkb"] for record in records]), boundary
    )
    rows = [
        _row(record, None, None, area)
        for record, area in zip(records, shapely.area(covers), strict=True)
        if area > 0
    ]
    if soils:
        tree = shapely.STRtree([soil.geom for soil in soils])
        cover_idx, soil_idx = tree.query(covers, predicate="intersects")
        areas = shapely.area(
            shapely.intersection(covers[cover_idx], tree.geometries[soil_idx])
        )
        rows += [
            _row(records[i], soils[j].group, soils[j].assumed, area)
            for i, j, area in zip(cover_idx, soil_idx, areas, strict=True)
            if area > 0
        ]
    return rows


def _row(
    record: dict[str, Any], group: str | None, assumed: bool | None, area_m2: float
) -> ComplexRow:
    return ComplexRow(
        record["category"],
        record["bdot_class"],
        record["imperviousness"],
        group,
        assumed,
        float(area_m2),
    )
