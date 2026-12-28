"""
The commands ``watershed delineate`` and ``watershed preview`` (ADR-091).

``watershed delineate`` has two modes:
- Precomputed (threshold_m2 given): BFS on pre-computed catchment graph,
  ST_Union boundary
- Precise (no threshold): the watershed of the cell of the point, delineated and
  measured on the rasters; the BFS at the finest threshold (DEFAULT_THRESHOLD_M2,
  10 000 m²) gives only the window they are read in

``watershed preview``: the sub-catchments precomputed mode will merge, without
the slow merge, for a progress animation in the GUI.

Each run takes the command's options and a database session and gives an
``Outcome``; ``api.endpoints.commands`` serves it at the catalog's route.
"""

import logging
import math
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any, Final

import numpy as np
import rasterio
from shapely import wkb
from shapely.geometry import MultiPolygon, Point, Polygon
from shapely.geometry.base import BaseGeometry
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.envelope import Outcome
from core.attribution import DRAINAGE, ProviderLines, instance_lines
from core.catchment_graph import CatchmentGraph, loaded_catchment_graph
from core.config import get_settings
from core.constants import DEFAULT_THRESHOLD_M2, HYDROGRAPH_AREA_LIMIT_KM2
from core.data_sources import instance_vertical_crs
from core.divide_flow_path import NO_FLOW_PATHS
from core.errors import (
    CalculationError,
    HydrografError,
    InternalError,
    InvalidRequestError,
    NotFoundError,
    StoreUnavailableError,
)
from core.formula_versions import formula_versions, watershed_specs
from core.handoff import (
    build_handoff,
    delineated_origin,
    watershed_name,
    watershed_parameters,
)
from core.network_delineation import Click, open_network_rasters, snap_point
from core.watershed_service import (
    boundary_to_polygon,
    build_hsg_stats,
    build_land_cover_stats,
    build_morph_dict_from_graph,
    cascade_escalate,
    catchments_bounds,
    ensure_outlet_within_boundary,
    flow_path_geojson,
    get_catchment_levels_feature_collection,
    get_main_channel_feature_collection,
    get_main_stream_geojson,
    get_segment_outlet,
    get_stream_info_by_segment_idx,
    measured,
    merge_catchment_boundaries,
    watershed_lines,
)
from models.schemas import (
    DelineateNotice,
    DelineatePreviewRequest,
    DelineatePreviewResponse,
    DelineateQuery,
    DelineateRequest,
    DelineateResponse,
    Gap,
    HypsometricPoint,
    MorphometricParameters,
    OutletInfo,
    StreamInfo,
    WatershedResponse,
)
from utils.geometry import (
    polygon_to_geojson_feature,
    transform_pl1992_to_wgs84,
    transform_polygon_pl1992_to_wgs84,
    transform_wgs84_to_pl1992,
)

logger = logging.getLogger(__name__)


def _smooth_polygon_sql(polygon: BaseGeometry, db: Session) -> BaseGeometry:
    """Apply PostGIS smoothing pipeline to a raw polygon.

    Same pipeline as merge_catchment_boundaries: SimplifyPreserveTopology(5.0) +
    ChaikinSmoothing(3).
    """
    query = text("""
        SELECT ST_AsBinary(
            ST_Multi(ST_Buffer(
                ST_ChaikinSmoothing(
                    ST_SimplifyPreserveTopology(
                        ST_GeomFromWKB(:wkb, 2180),
                    5.0),
                3),
            0))
        ) as geom
    """)
    result = db.execute(query, {"wkb": polygon.wkb}).fetchone()
    if result and result.geom:
        return wkb.loads(bytes(result.geom))
    return polygon


def _boundary_feature(boundary_poly: Polygon, area_km2: float) -> dict[str, Any]:
    """GeoJSON Feature (WGS84) of the boundary of a watershed with its area."""
    return polygon_to_geojson_feature(
        transform_polygon_pl1992_to_wgs84(boundary_poly),
        properties={"area_km2": round(area_km2, 2)},
    )


def _build_watershed_response(
    cg: CatchmentGraph,
    point_2180: Point,
    boundary_2180: BaseGeometry,
    boundary_poly: Polygon,
    upstream_indices_for_stats: np.ndarray,
    outlet_idx_for_stats: int,
    merge_threshold: int,
    area_km2: float,
    stats: dict[str, Any],
    include_hypsometric_curve: bool,
    db: Session,
    gaps: Iterable[Gap] = (),
) -> WatershedResponse:
    """Build WatershedResponse of a precomputed delineation from the graph.

    The outlet is the end of the segment of ``outlet_idx_for_stats`` at
    ``merge_threshold``, where the merged sub-catchments close: after a cascade to a
    coarser threshold (``cascade_escalate``) the end of the coarser segment, at or
    below the end of the clicked one. ``gaps`` are those of the boundary; the ones of
    the statistics join them.
    """
    found: set[Gap] = set(gaps)
    # Outlet
    outlet_segment_idx = cg.get_segment_idx(outlet_idx_for_stats)
    outlet_info = get_segment_outlet(outlet_segment_idx, merge_threshold, db)
    if outlet_info is None:
        segment = get_stream_info_by_segment_idx(
            outlet_segment_idx, merge_threshold, db
        )
        if segment:
            outlet_x, outlet_y = segment["downstream_x"], segment["downstream_y"]
        else:
            outlet_x, outlet_y = point_2180.x, point_2180.y
    else:
        outlet_x, outlet_y = outlet_info["x"], outlet_info["y"]

    outlet_x, outlet_y = ensure_outlet_within_boundary(
        outlet_x, outlet_y, boundary_2180
    )
    outlet_elevation = stats.get("elevation_min_m") or 0.0
    outlet_lon, outlet_lat = transform_pl1992_to_wgs84(outlet_x, outlet_y)

    # Morphometry
    morph_dict = build_morph_dict_from_graph(
        cg,
        upstream_indices_for_stats,
        boundary_2180,
        outlet_x,
        outlet_y,
        outlet_segment_idx,
        merge_threshold,
        db=db,
        outlet_idx=outlet_idx_for_stats,
    )

    vertical_crs = instance_vertical_crs(get_settings().frontend_data_dir)
    morph_dict["vertical_crs"] = vertical_crs

    # Override area from precise raster stats if different
    morph_dict["area_km2"] = round(area_km2, 4)

    # Hypsometric curve
    hypso_curve = None
    if include_hypsometric_curve:
        hypso_data = cg.aggregate_hypsometric(upstream_indices_for_stats)
        if hypso_data:
            hypso_curve = [HypsometricPoint(**p) for p in hypso_data]

    # Main channel
    main_channel_nodes = morph_dict.pop("_main_channel_nodes", [])
    flow_paths = morph_dict.pop("_flow_paths", NO_FLOW_PATHS)
    main_stream_geojson = get_main_channel_feature_collection(
        cg,
        main_channel_nodes,
        merge_threshold,
        db,
    )
    if main_stream_geojson is None:
        # The outlet segment of the merged threshold, not the clicked one
        main_stream_geojson = get_main_stream_geojson(
            outlet_segment_idx, merge_threshold, db
        )

    # Hydrograph
    hydrograph_available = area_km2 <= HYDROGRAPH_AREA_LIMIT_KM2

    # Land cover and soils (simplify boundary for large watersheds)
    lc_simplify = 20.0 if area_km2 > 5 else None
    lc_stats = measured(
        lambda: build_land_cover_stats(
            boundary_poly, db, simplify_tolerance=lc_simplify
        ),
        "land_cover_failed",
        found,
    )
    hsg_stats_data = measured(
        lambda: build_hsg_stats(boundary_poly, db, simplify_tolerance=lc_simplify),
        "soils_failed",
        found,
    )

    # Inject CN and Lutz's shares of forest and urbanised land
    if lc_stats is not None:
        morph_dict["cn"] = lc_stats.weighted_cn
        morph_dict["imperviousness"] = round(lc_stats.weighted_imperviousness, 3)
        morph_dict["forest_percent"] = lc_stats.forest_percent
        morph_dict["urban_percent"] = lc_stats.urban_percent

    return WatershedResponse(
        boundary_geojson=_boundary_feature(boundary_poly, area_km2),
        outlet=OutletInfo(
            latitude=outlet_lat,
            longitude=outlet_lon,
            elevation_m=outlet_elevation,
            vertical_crs=vertical_crs,
        ),
        area_km2=round(area_km2, 2),
        hydrograph_available=hydrograph_available,
        morphometry=MorphometricParameters(**morph_dict),
        hypsometric_curve=hypso_curve,
        land_cover_stats=lc_stats,
        hsg_stats=hsg_stats_data,
        main_stream_geojson=main_stream_geojson,
        longest_flow_path_geojson=flow_path_geojson(
            flow_paths.longest, "longest_flow_path"
        ),
        divide_flow_path_geojson=flow_path_geojson(
            flow_paths.divide, "divide_flow_path"
        ),
        reaches_data_edge=flow_paths.reaches_data_edge,
        formula_versions=formula_versions(
            watershed_specs(
                cn_from_land_cover=morph_dict.get("cn") is not None,
                equal_area_slope=morph_dict.get("flow_path_equal_area_slope_m_per_m")
                is not None,
            )
        ),
    ).with_gaps(found)


# Above this many sub-catchments the boundary is merged from a coarser
# threshold (cascade_escalate).
_MAX_MERGE = 300

# Preview polygons are simplified to about one screen pixel once the map is
# fitted to the watershed: its extent is ~sqrt(area), drawn ~500 px across.
_PREVIEW_PX_ACROSS = 500
_PREVIEW_MIN_TOLERANCE_M = 1.0

# The preview carries at most this many sub-catchments, the ones nearest the
# outlet in BFS order (the largest watershed of the current data has ~4400).
_PREVIEW_MAX_CATCHMENTS = 5000

# An outlet farther than this from the point of the request gets the notice
# outlet_far_from_point (E7-GAP-04)
OUTLET_NOTICE_DISTANCE_M = 500.0
# A land cover of less of the watershed than this [%] gets the notice
# land_cover_incomplete; the outlines of BDOT10k and of the watershed differ by slivers
LAND_COVER_NOTICE_PERCENT = 99.0


# The notices of what a watershed lacks or has only roughly
GAP_MESSAGES: Final[dict[Gap, str]] = {
    "land_cover_failed": (
        "Nie udało się obliczyć pokrycia terenu tej zlewni, choć dane są: ich "
        "geometria jest uszkodzona. Brakuje CN i udziałów pokrycia. Hydrogram "
        "obliczysz po podaniu własnego CN."
    ),
    "soils_failed": (
        "Nie udało się obliczyć udziałów grup glebowych tej zlewni, choć dane są: ich "
        "geometria jest uszkodzona."
    ),
    "boundary_coarse": (
        "Granica zlewni jest przybliżona, z dokładnością do ok. 50 m, bo dokładna nie "
        "powstała na czas. Powierzchnia jest dokładna, a obwód, wskaźniki kształtu "
        "oraz udziały pokrycia i gleb, także CN, są przybliżone. Spróbuj ponownie za "
        "chwilę."
    ),
}


@dataclass(frozen=True)
class _Selection:
    """Sub-catchments a precomputed delineation selects for a click."""

    threshold: int  # of the clicked sub-catchment, after the ADR-026 floor
    clicked_idx: int
    bfs_segment_idxs: list[int]  # BFS at `threshold` (MVT highlighting)
    merge_idxs: list[int]  # merged into the boundary
    merge_threshold: int  # coarser than `threshold` after a cascade
    upstream_indices: np.ndarray  # graph nodes of merge_idxs (stats)
    outlet_idx: int  # graph node of the outlet at merge_threshold
    stats: dict[str, Any]
    area_km2: float


def _loaded_catchment_graph(db: Session) -> CatchmentGraph:
    """Return the catchment graph of the network in the database.

    Parameters
    ----------
    db : Session
        Database session the graph is loaded from.

    Returns
    -------
    CatchmentGraph
        The loaded graph (``loaded_catchment_graph``: reloaded first when the
        network in the database changed).

    Raises
    ------
    StoreUnavailableError
        ``store_unavailable`` (503) when the graph cannot be loaded.
    """
    cg = loaded_catchment_graph(db)
    if cg is None:
        raise StoreUnavailableError(
            "catchment_graph_unavailable", reason="catchment_graph_unavailable"
        )
    return cg


def _nearest_stored(
    point_2180: Point, threshold_m2: int, cg: CatchmentGraph, db: Session
) -> dict[str, float] | None:
    """Return the nearest place on a stream that works, for a cell not stored.

    The processing deleted the detached parts of a sub-catchment below 50 m2, single
    cells joined to it at a corner: a point there lies in a unit of the label raster
    but in no polygon of ``stream_catchments``.

    Parameters
    ----------
    point_2180 : Point
        The point, in no stored sub-catchment, EPSG:2180.
    threshold_m2 : int
        Threshold of the sub-catchments looked up [m2].
    cg : CatchmentGraph
        The loaded graph.
    db : Session
        Database session.

    Returns
    -------
    dict[str, float] or None
        ``area_km2`` that drains to the cell of the point; ``nearest_latitude``,
        ``nearest_longitude``, ``nearest_distance_m`` and ``nearest_area_km2`` of the
        nearest cell that a stored sub-catchment holds: on the stream nearest the
        point, in its unit, else in the next units down the flow. ``area_km2`` alone
        when no cell within 50 m along the stream is stored. None when the point lies
        in no unit of this threshold, as where the water leaves the terrain before it
        reaches a stream, and without the rasters that say so.
    """
    click = Click("point", point_2180.x, point_2180.y)
    settings = get_settings()
    labels_path = settings.resolve_subcatchment_labels_path(threshold_m2)
    if labels_path is None:
        return None
    with rasterio.open(labels_path) as labels:
        if next(labels.sample([(click.x, click.y)]))[0] <= 0:
            return None
    try:
        with open_network_rasters(settings) as (rasters, _):
            transform = rasters.labels.transform
            cell_km2 = rasters.cellsize_m**2 / 1_000_000
            cells = int(next(rasters.acc.sample([(click.x, click.y)]))[0])
            here = {"area_km2": round(cells * cell_km2, 6)}
            try:
                control = snap_point(rasters, cg, click, DEFAULT_THRESHOLD_M2)
            except NotFoundError:
                return here
    except StoreUnavailableError:
        return None
    unit = control.place.unit
    found = [
        (Point(transform @ (place.cell[1] + 0.5, place.cell[0] + 0.5)), place)
        for place in (control.place, *control.path, *control.upstream)
    ]
    found.sort(key=lambda f: (f[1].unit != unit, point_2180.distance(f[0])))
    for centre, place in found:
        try:
            cg.find_catchment_at_point(centre.x, centre.y, threshold_m2, db)
        except ValueError:
            continue
        longitude, latitude = transform_pl1992_to_wgs84(centre.x, centre.y)
        return {
            **here,
            "nearest_latitude": round(latitude, 6),
            "nearest_longitude": round(longitude, 6),
            "nearest_distance_m": round(point_2180.distance(centre), 1),
            "nearest_area_km2": round(place.accumulation_cells * cell_km2, 6),
        }
    return here


def _catchment_at(
    point_2180: Point, threshold_m2: int, cg: CatchmentGraph, db: Session
) -> int:
    """Return the graph node of the sub-catchment at a point.

    Raises
    ------
    NotFoundError
        ``catchment_cell_not_stored`` with the nearest place on a stream that works
        when the storing left the cell out; else ``no_catchment_at_point``.
    """
    try:
        return cg.find_catchment_at_point(point_2180.x, point_2180.y, threshold_m2, db)
    except ValueError as e:
        nearest = _nearest_stored(point_2180, threshold_m2, cg, db)
        if nearest is None:
            raise NotFoundError(
                "no_catchment_at_point",
                reason="no_catchment_at_point",
                threshold_m2=threshold_m2,
            ) from e
        if "nearest_latitude" not in nearest:
            raise NotFoundError(
                "catchment_cells_not_stored",
                reason="catchment_cell_not_stored",
                threshold_m2=threshold_m2,
                area_km2=nearest["area_km2"],
            ) from e
        raise NotFoundError(
            "catchment_cell_not_stored",
            reason="catchment_cell_not_stored",
            threshold_m2=threshold_m2,
            area_km2=nearest["area_km2"],
            nearest_latitude=nearest["nearest_latitude"],
            nearest_longitude=nearest["nearest_longitude"],
            nearest_distance_m=nearest["nearest_distance_m"],
            nearest_area_km2=nearest["nearest_area_km2"],
        ) from e


def _select_precomputed(
    threshold_m2: int,
    point_2180: Point,
    cg: CatchmentGraph,
    db: Session,
) -> _Selection:
    """Sub-catchments merged for a click in precomputed mode.

    Shared by the delineation and its preview, so both cover the same area:
    threshold floor, sub-catchment at the point (404 if none), BFS upstream
    and the cascade to a coarser threshold above _MAX_MERGE segments.
    """
    threshold = threshold_m2

    # ADR-026: catchments only for threshold >= DEFAULT_THRESHOLD_M2
    if threshold < DEFAULT_THRESHOLD_M2:
        threshold = DEFAULT_THRESHOLD_M2
        logger.info(
            f"Threshold {threshold_m2} escalated to {threshold} "
            f"(no catchments below {DEFAULT_THRESHOLD_M2})"
        )

    clicked_idx = _catchment_at(point_2180, threshold, cg, db)

    upstream_indices = cg.traverse_upstream(clicked_idx)
    bfs_segment_idxs = cg.get_segment_indices(upstream_indices, threshold)
    stats = cg.aggregate_stats(upstream_indices, outlet_idx=clicked_idx)

    escalation = cascade_escalate(
        cg,
        point_2180.x,
        point_2180.y,
        threshold,
        bfs_segment_idxs,
        _MAX_MERGE,
        db,
    )
    if escalation is None:
        return _Selection(
            threshold=threshold,
            clicked_idx=clicked_idx,
            bfs_segment_idxs=bfs_segment_idxs,
            merge_idxs=bfs_segment_idxs,
            merge_threshold=threshold,
            upstream_indices=upstream_indices,
            outlet_idx=clicked_idx,
            stats=stats,
            area_km2=stats["area_km2"],
        )

    merge_idxs, merge_threshold, merge_upstream, outlet_idx, stats, area_km2 = (
        escalation
    )
    logger.info(
        "Cascade: %d -> %d (%d -> %d segments)",
        threshold,
        merge_threshold,
        len(bfs_segment_idxs),
        len(merge_idxs),
    )
    return _Selection(
        threshold=threshold,
        clicked_idx=clicked_idx,
        bfs_segment_idxs=bfs_segment_idxs,
        merge_idxs=merge_idxs,
        merge_threshold=merge_threshold,
        upstream_indices=merge_upstream,
        outlet_idx=outlet_idx,
        stats=stats,
        area_km2=area_km2,
    )


def _preview_tolerance_m(area_km2: float) -> float:
    """Simplification tolerance of preview polygons for a watershed area."""
    return max(
        math.sqrt(area_km2 * 1_000_000) / _PREVIEW_PX_ACROSS,
        _PREVIEW_MIN_TOLERANCE_M,
    )


def _delineate_precomputed(
    request: DelineateRequest,
    point_2180: Point,
    cg: CatchmentGraph,
    db: Session,
    include_hypsometric_curve: bool,
) -> dict[str, Any]:
    """Precomputed mode: BFS on graph + ST_Union boundary."""
    if request.threshold_m2 is None:
        raise ValueError("Precomputed mode needs threshold_m2")
    selection = _select_precomputed(request.threshold_m2, point_2180, cg, db)
    threshold = selection.threshold

    segment_idx = cg.get_segment_idx(selection.clicked_idx)
    segment = get_stream_info_by_segment_idx(segment_idx, threshold, db)

    # Boundary
    gaps: set[Gap] = set()
    boundary_2180 = merge_catchment_boundaries(
        selection.merge_idxs, selection.merge_threshold, db, gaps
    )
    if boundary_2180 is None:
        raise CalculationError("boundary_build_failed", reason="boundary_build_failed")

    boundary_poly = boundary_to_polygon(boundary_2180)

    watershed_response = _build_watershed_response(
        cg,
        point_2180,
        boundary_2180,
        boundary_poly,
        selection.upstream_indices,
        selection.outlet_idx,
        selection.merge_threshold,
        selection.area_km2,
        selection.stats,
        include_hypsometric_curve,
        db,
        gaps,
    )

    # Stream info
    stream_info = StreamInfo(
        segment_idx=segment_idx,
        strahler_order=segment["strahler_order"] if segment else None,
        length_m=segment["length_m"] if segment else None,
        upstream_area_km2=segment["upstream_area_km2"] if segment else None,
    )

    info_message = (
        (
            f"Zlewnie cząstkowe niedostępne dla progu {request.threshold_m2} m². "
            f"Zaznaczono z progu {threshold} m²."
        )
        if threshold != request.threshold_m2
        else None
    )

    logger.info(
        "Precomputed delineation: %.2f km2, %d segments at %d m2, %d merged at %d m2",
        selection.area_km2,
        len(selection.bfs_segment_idxs),
        threshold,
        len(selection.merge_idxs),
        selection.merge_threshold,
    )

    return {
        "watershed_response": watershed_response,
        "stream_info": stream_info,
        "upstream_segment_indices": selection.bfs_segment_idxs,
        "display_threshold_m2": threshold,
        "info_message": info_message,
    }


def _delineate_precise(
    request: DelineateRequest,
    point_2180: Point,
    cg: CatchmentGraph,
    db: Session,
    include_hypsometric_curve: bool,
) -> dict[str, Any]:
    """Precise mode: the watershed of the cell of the point, from the rasters.

    The raster delineation reads a window around the watershed of a BFS at the
    finest threshold, which holds the watershed of the point (core.raster_service).
    The outlet is the cell of the point, and all the parameters are measured from
    the cells above it (core.network_delineation.measure_basin).
    """
    from core.network_delineation import measure_basin
    from core.raster_service import delineate_from_point

    threshold = DEFAULT_THRESHOLD_M2

    clicked_idx = _catchment_at(point_2180, threshold, cg, db)

    # Raster delineation, in a window around the precomputed watershed of the point
    upstream_indices = cg.traverse_upstream(clicked_idx)
    x, y = point_2180.x, point_2180.y
    bounds = catchments_bounds(
        cg.get_segment_indices(upstream_indices, threshold), threshold, db
    )
    raster_result = delineate_from_point(x, y, bounds or (x, y, x, y))

    # Boundary from raster + smoothing
    boundary_raw = raster_result["polygon"]
    boundary_2180 = _smooth_polygon_sql(boundary_raw, db)

    # Ensure it's a MultiPolygon for consistency
    if isinstance(boundary_2180, Polygon):
        boundary_2180 = MultiPolygon([boundary_2180])

    boundary_poly = boundary_to_polygon(boundary_2180)

    watershed_response = measure_basin(
        cg,
        db,
        raster_result["window"],
        raster_result["mask"],
        raster_result["outlet"],
        boundary_2180,
    )
    watershed_response.boundary_geojson = _boundary_feature(
        boundary_poly, watershed_response.area_km2
    )
    if not include_hypsometric_curve:
        watershed_response.hypsometric_curve = None

    logger.info(f"Precise delineation: {watershed_response.area_km2:.2f} km2")

    # No cascade, no stream info, no upstream_segment_indices
    return {
        "watershed_response": watershed_response,
    }


def _watershed_handoff(
    watershed: WatershedResponse, lines: ProviderLines
) -> dict[str, Any] | None:
    """Return the hand-off of a delineated watershed, without rainfall and result.

    Parameters
    ----------
    watershed : WatershedResponse
        The delineated watershed.
    lines : ProviderLines
        The lines of its data (``watershed_lines``).

    Returns
    -------
    dict[str, Any] or None
        ``nogat-handoff/1`` of the watershed named after its outlet (ADR-068), None
        without morphometry.
    """
    if watershed.morphometry is None:
        return None
    outlet = watershed.outlet
    name = watershed_name(outlet.latitude, outlet.longitude)
    return build_handoff(
        name=name,
        watershed=watershed_parameters(
            watershed.morphometry.model_dump(exclude_none=True), name
        ),
        watershed_origin=delineated_origin(outlet.latitude, outlet.longitude),
        lines=lines,
    )


def _snap_distance_m(point_2180: Point, outlet: OutletInfo) -> float:
    """Return the distance [m] from the point of the request to the outlet."""
    outlet_2180 = transform_wgs84_to_pl1992(outlet.latitude, outlet.longitude)
    return float(point_2180.distance(outlet_2180))


def _outlet_notices(snap_distance_m: float) -> list[DelineateNotice]:
    """Return the notice of an outlet far from the point of the request (E7-GAP-04).

    Parameters
    ----------
    snap_distance_m : float
        Distance from the point of the request to the outlet [m].

    Returns
    -------
    list[DelineateNotice]
        ``outlet_far_from_point`` above ``OUTLET_NOTICE_DISTANCE_M``, with the distance
        in metres below 1 km and in km to 0.1 km above; none within it.
    """
    if snap_distance_m <= OUTLET_NOTICE_DISTANCE_M:
        return []
    distance = (
        f"{snap_distance_m:.0f} m"
        if snap_distance_m < 1000
        else f"{snap_distance_m / 1000:.1f} km".replace(".", ",")
    )
    return [
        DelineateNotice(
            level="warning",
            code="outlet_far_from_point",
            message=(
                f"Ujście zlewni leży {distance} od wskazanego punktu, na dolnym końcu "
                "odcinka linii spływu, do którego spływa woda z tego miejsca. Zlewnia "
                "obejmuje więc też teren, z którego woda dopływa między punktem a "
                "ujściem."
            ),
        )
    ]


def _data_notices(watershed: WatershedResponse) -> list[DelineateNotice]:
    """Return the notices of a watershed whose data end inside it.

    Parameters
    ----------
    watershed : WatershedResponse
        The delineated watershed.

    Returns
    -------
    list[DelineateNotice]
        ``reaches_data_edge`` when the watershed meets the edge of the terrain's data
        away from its outlet, and ``land_cover_incomplete`` when the land cover covers
        less than ``LAND_COVER_NOTICE_PERCENT`` of it; one for each of its gaps.
    """
    notices = [
        DelineateNotice(level="warning", code=gap, message=message)
        for gap, message in GAP_MESSAGES.items()
        if gap in watershed.gaps
    ]
    if watershed.reaches_data_edge:
        notices.append(
            DelineateNotice(
                level="warning",
                code="reaches_data_edge",
                message=(
                    "Zlewnia dochodzi do krawędzi danych o terenie. Jeśli woda "
                    "dopływa także spoza niej, zlewnia jest w rzeczywistości większa, "
                    "a jej powierzchnia, długości i przepływ są zaniżone."
                ),
            )
        )
    land_cover = watershed.land_cover_stats
    covered = None if land_cover is None else land_cover.covered_percent
    if covered is not None and covered < LAND_COVER_NOTICE_PERCENT:
        share = f"{covered:g}".replace(".", ",")
        notices.append(
            DelineateNotice(
                level="warning",
                code="land_cover_incomplete",
                message=(
                    f"Pokrycie terenu jest znane tylko dla {share}% zlewni. CN i "
                    "udziały pokrycia opisują tę część, nie całą zlewnię."
                ),
            )
        )
    return notices


def watershed_notices(
    point_2180: Point, watershed: WatershedResponse
) -> list[DelineateNotice]:
    """Return the notices of a watershed delineated for a point.

    Parameters
    ----------
    point_2180 : Point
        The point of the request in EPSG:2180.
    watershed : WatershedResponse
        Its watershed.

    Returns
    -------
    list[DelineateNotice]
        Those of an outlet far from the point and of data that end in the watershed.
    """
    # Rounded as ``snap_distance_m`` of the response: the notice comes with a reported
    # distance above OUTLET_NOTICE_DISTANCE_M, never with one at it
    distance_m = round(_snap_distance_m(point_2180, watershed.outlet), 1)
    return [*_outlet_notices(distance_m), *_data_notices(watershed)]


def delineate_watershed(request: DelineateQuery, db: Session) -> Outcome:
    """Delineate the watershed of a point: the command ``watershed delineate``.

    Two modes:
    - **Precomputed** (threshold_m2 provided): uses pre-computed catchment graph
      and ST_Union boundary. Fast (~0.5-2s).
    - **Precise** (no threshold): BFS at the finest threshold + raster-based
      boundary via pyflwdir, precise to the exact click point, in a window of
      the rasters around the precomputed watershed (422 when it is too large).

    Parameters
    ----------
    request : DelineateQuery
        The point (WGS84), the threshold of the precomputed mode and whether the
        precise mode adds the hypsometric curve.
    db : Session
        Database session.

    Returns
    -------
    Outcome
        ``DelineateResponse``, the notices of the watershed (``watershed_notices``) and
        ``Cache-Control: public, max-age=3600``, ``no-store`` with a gap.
    """
    try:
        # ---- Shared: transform + graph ----
        point_2180 = transform_wgs84_to_pl1992(request.latitude, request.longitude)

        cg = _loaded_catchment_graph(db)

        # ---- Determine mode ----
        if request.threshold_m2 is not None:
            mode = "precomputed"
            # Precomputed mode always includes hypsometric curve
            # (needed for GUI — precomputed mode always includes hypsometric curve)
            result = _delineate_precomputed(
                request,
                point_2180,
                cg,
                db,
                True,
            )
        else:
            mode = "precise"
            result = _delineate_precise(
                request,
                point_2180,
                cg,
                db,
                request.include_hypsometric_curve,
            )

        watershed = result["watershed_response"]
        snap_distance_m = round(_snap_distance_m(point_2180, watershed.outlet), 1)
        lines = watershed_lines(watershed, get_settings().frontend_data_dir)
        document = DelineateResponse(
            mode=mode,
            watershed=watershed,
            stream=result.get("stream_info"),
            upstream_segment_indices=result.get("upstream_segment_indices"),
            display_threshold_m2=result.get("display_threshold_m2"),
            info_message=result.get("info_message"),
            snap_distance_m=snap_distance_m,
            handoff=_watershed_handoff(watershed, lines),
            attribution=list(lines.attribution),
            terms_notice=list(lines.terms_notice),
        )
        return Outcome(
            document,
            notices=watershed_notices(point_2180, watershed),
            # Asked again, an answer with a gap may be whole
            cache_control="no-store" if watershed.gaps else "public, max-age=3600",
        )

    except HydrografError:
        raise
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise InvalidRequestError(
            "invalid_parameters", reason="invalid_parameters", cause=str(e)
        ) from e
    except Exception as e:
        raise InternalError("delineation_failed", reason="delineation_failed") from e


def preview_watershed(request: DelineatePreviewRequest, db: Session) -> Outcome:
    """Sub-catchments the precomputed delineation will merge: ``watershed preview``.

    Same selection as ``watershed delineate`` in precomputed mode (threshold
    floor, sub-catchment at the point, BFS, cascade) without the merge and
    statistics: simplified polygons in BFS order from the outlet, each with
    its depth, for an animation. Precise mode has no preview: its raster boundary
    starts at the exact click point, not at a sub-catchment.

    Parameters
    ----------
    request : DelineatePreviewRequest
        Click point (WGS84) and the threshold of the precomputed mode.
    db : Session
        Database session.

    Returns
    -------
    Outcome
        ``DelineatePreviewResponse``: the merge threshold, the number of
        sub-catchments and their polygons by BFS depth.

    Raises
    ------
    NotFoundError
        ``not_found`` (404) when no catchment lies at the point.
    InvalidRequestError
        ``validation_error`` (400) for invalid parameters.
    StoreUnavailableError
        ``store_unavailable`` (503) when the catchment graph is not loaded.
    InternalError
        ``internal_error`` (500) on an unexpected failure.
    """
    try:
        point_2180 = transform_wgs84_to_pl1992(request.latitude, request.longitude)
        cg = _loaded_catchment_graph(db)
        selection = _select_precomputed(request.threshold_m2, point_2180, cg, db)
        segment_idxs, depths = cg.upstream_segments_by_depth(selection.outlet_idx)
        catchments = get_catchment_levels_feature_collection(
            segment_idxs[:_PREVIEW_MAX_CATCHMENTS],
            depths[:_PREVIEW_MAX_CATCHMENTS],
            selection.merge_threshold,
            _preview_tolerance_m(selection.area_km2),
            db,
        )
        lines = instance_lines(DRAINAGE, get_settings().frontend_data_dir)
        return Outcome(
            DelineatePreviewResponse(
                threshold_m2=selection.merge_threshold,
                segment_count=len(segment_idxs),
                catchments=catchments,
                attribution=list(lines.attribution),
                terms_notice=list(lines.terms_notice),
            )
        )

    except HydrografError:
        raise
    except ValueError as e:
        logger.error(f"Validation error: {e}")
        raise InvalidRequestError(
            "invalid_parameters", reason="invalid_parameters", cause=str(e)
        ) from e
    except Exception as e:
        raise InternalError(
            "delineation_preview_failed", reason="delineation_preview_failed"
        ) from e
