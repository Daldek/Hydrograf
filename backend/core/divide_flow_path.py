"""Longest flow paths of a watershed: from its farthest cell and its boundary.

The watershed is the union of its sub-catchments: the cells of the label raster
of their threshold (``<stem>_10_subcatchments_<threshold>.tif``) whose label is
one of their ``segment_idx``. Its boundary cells are the cells of the watershed
with a 4-neighbour outside it (another label, no label or beyond the raster).
The longest flow path starts at the cell of the watershed farthest from the
outlet along the flow (``<stem>_04b_stream_distance.tif``), the divide flow
path at its farthest boundary cell. Both follow the D8 flow directions
(``<stem>_03_flowdir.tif``) to the first cell outside the watershed, where the
longest flow path of the outlet sub-catchment ends too. D8 paths coincide
downstream of their first common cell, so the line of the divide flow path
ends there, and there is none when both start at the same cell.

The length of a path is the flow distance of its first cell minus the flow
distance at the outlet of the watershed, the baseline of the longest flow path.
The pipeline took the ``max_flow_dist_m`` of every sub-catchment from the same
distance grid the raster stores (float32 in both), so the longest flow path has
the length of ``hydraulic_length_km`` and a boundary cell is never farther.

The line of a path joins the centres of its cells, as the lines of
``stream_network`` (``core.stream_extraction``), without the cells inside its
straight runs, so it lies on the streams where it follows them.

Given the filled DEM of the window, the longest flow path also gets the
equal-area slope of its longitudinal profile (Lutz's Jg, Hydrolog ADR-0053,
ADR-088): its cells from the end of the path up to its head, each at its flow
distance from that end and its elevation, the profile of the same D8 path whose
length ``flow_path_length_km`` is.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from dataclasses import dataclass

import numba
import numpy as np
import rasterio
from hydrolog import InvalidParameterError, equal_area_slope
from rasterio.transform import Affine
from rasterio.windows import Window, from_bounds
from rasterio.windows import transform as window_transform

from core.hydrology import D8_DIRECTIONS

logger = logging.getLogger(__name__)

# Cells added to a side of the reading window while the watershed reaches it.
_MIN_GROWTH_CELLS = 64


@dataclass(frozen=True)
class FlowPath:
    """A flow path from a cell of a watershed to its outlet.

    Attributes
    ----------
    length_km : float
        Flow distance from the first cell to the outlet [km].
    own_length_km : float
        Flow distance from the first cell to the last cell of the line [km];
        less than ``length_km`` when the line stops where it joins the
        longest flow path.
    coords_2180 : list[tuple[float, float]]
        Cell centres in EPSG:2180, from the first cell to the end of the line,
        where the flow direction changes (and both ends).
    """

    length_km: float
    own_length_km: float
    coords_2180: list[tuple[float, float]]


@dataclass(frozen=True)
class WatershedFlowPaths:
    """The longest flow path of a watershed and the one from its boundary.

    Attributes
    ----------
    longest : FlowPath | None
        From the cell of the watershed farthest from the outlet.
    divide : FlowPath | None
        From the boundary cell of the watershed farthest from the outlet to
        its first cell on the longest path; None when it is the longest path.
    divide_is_longest : bool
        The farthest boundary cell is the head of the longest path.
    equal_area_slope_m_per_m : float | None
        Equal-area slope of the profile of the longest flow path [m/m]
        (``profile_equal_area_slope``); None without the DEM, or where it cannot
        be measured.
    reaches_data_edge : bool | None
        The watershed meets the edge of the DEM's data elsewhere than at its outlet
        (``reaches_data_edge``), so land beyond it may drain in; None without the DEM.
    """

    longest: FlowPath | None
    divide: FlowPath | None
    divide_is_longest: bool = False
    equal_area_slope_m_per_m: float | None = None
    reaches_data_edge: bool | None = None


NO_FLOW_PATHS = WatershedFlowPaths(longest=None, divide=None)


def reaches_data_edge(
    member: np.ndarray, valid: np.ndarray, outlet: tuple[int, int]
) -> bool:
    """Say whether a watershed meets the edge of the data elsewhere than at its outlet.

    The edge is that of the area without data which reaches the frame of the arrays,
    and the frame itself: a hole that the data enclose, such as the drain point of an
    endorheic lake, is no edge. The stretch of the edge at the outlet does not count:
    there the water leaves the data.

    Parameters
    ----------
    member : np.ndarray
        Cells of the watershed (bool, 2-D).
    valid : np.ndarray
        Cells with data (bool), on the grid of ``member``; the arrays end where the
        raster does or a cell or more beyond the watershed.
    outlet : tuple[int, int]
        Row and column of the outlet of the watershed.

    Returns
    -------
    bool
        True when a stretch of the edge lies in the watershed away from the outlet.
    """
    # Without a cell on the frame that lacks data, the frame alone is the edge, and
    # no array of the window is needed (it can have 40 million cells)
    open_frame = not (
        valid[0].all() and valid[-1].all() and valid[:, 0].all() and valid[:, -1].all()
    )
    outside = np.zeros(valid.shape if open_frame else (0, 0), dtype=np.bool_)
    if open_frame:
        _spread_outside(valid, outside)
    edge = _edge_cells(member, outside)
    return _meets_away_from(edge, member.shape[1], outlet[0], outlet[1])


@numba.njit(cache=True)
def _spread_outside(valid: np.ndarray, outside: np.ndarray) -> None:
    """Mark in ``outside`` the cells without data that reach the frame (8-connected).

    Sweeps over the window, forwards and backwards in turn, until none adds a cell.
    """
    nrows, ncols = valid.shape
    forward, added = True, True
    while added:
        added = False
        for i in range(nrows * ncols):
            row, col = divmod(i if forward else nrows * ncols - 1 - i, ncols)
            if valid[row, col] or outside[row, col]:
                continue
            if _beside_outside(outside, row, col, nrows, ncols):
                outside[row, col] = added = True
        forward = not forward


@numba.njit(cache=True)
def _beside_outside(
    outside: np.ndarray, row: int, col: int, nrows: int, ncols: int
) -> bool:
    """Say whether a cell lies on the frame, or in or beside a cell of ``outside``."""
    if row == 0 or col == 0 or row == nrows - 1 or col == ncols - 1:
        return True
    if outside.size == 0:
        return False
    for r in range(row - 1, row + 2):
        for c in range(col - 1, col + 2):
            if outside[r, c]:
                return True
    return False


@numba.njit(cache=True)
def _edge_cells(member: np.ndarray, outside: np.ndarray) -> np.ndarray:
    """Return the flat indices of the cells of a watershed on the edge, ascending.

    ``outside`` is that of ``_spread_outside``, or empty when the frame is the edge.
    """
    nrows, ncols = member.shape
    cells = np.empty(0, dtype=np.int64)
    for fill in (False, True):  # counted, then written
        count = 0
        for row in range(nrows):
            for col in range(ncols):
                if member[row, col] and _beside_outside(
                    outside, row, col, nrows, ncols
                ):
                    if fill:
                        cells[count] = row * ncols + col
                    count += 1
        if not fill:
            cells = np.empty(count, dtype=np.int64)
    return cells


@numba.njit(cache=True)
def _meets_away_from(edge: np.ndarray, ncols: int, row: int, col: int) -> bool:
    """Say whether a stretch of the edge (8-connected) is not that of the outlet.

    ``edge`` holds the ascending flat indices of its cells; a stretch with a cell
    within two cells of the outlet (``row``, ``col``) is the outlet's.
    """
    reached = np.zeros(edge.size, dtype=np.bool_)
    queue = np.empty(edge.size, dtype=np.int64)
    end = 0
    for k in range(edge.size):
        if abs(edge[k] // ncols - row) <= 2 and abs(edge[k] % ncols - col) <= 2:
            reached[k] = True
            queue[end] = k
            end += 1
    at = 0
    while at < end:
        r, c = divmod(edge[queue[at]], ncols)
        at += 1
        for near_row in range(r - 1, r + 2):
            for near_col in range(max(c - 1, 0), min(c + 2, ncols)):
                cell = near_row * ncols + near_col
                near = np.searchsorted(edge, cell)
                if near < edge.size and edge[near] == cell and not reached[near]:
                    reached[near] = True
                    queue[end] = near
                    end += 1
    return end < edge.size


def trace_flow_path(
    start: tuple[int, int],
    member: np.ndarray,
    fdir: np.ndarray,
    flow_dist: np.ndarray,
) -> list[tuple[int, int]]:
    """Follow the D8 flow directions from ``start`` out of the watershed.

    The path ends at the first cell outside ``member``, at a pit or where the
    flow leaves the array. Pits are cells without a D8 direction and the cells
    with a flow distance of 0, the pits that the directions saved by earlier runs
    drain but pyflwdir's grid of the distances does not (as
    ``core.cell_parameters.d8_from_saved_flowdir``).

    Parameters
    ----------
    start : tuple[int, int]
        Row and column of the first cell.
    member : np.ndarray
        Cells of the watershed (bool, 2-D).
    fdir : np.ndarray
        D8 flow directions (1 = E ... 128 = NE, 0 = none).
    flow_dist : np.ndarray
        Flow distance to the outlet of the grid [m].

    Returns
    -------
    list[tuple[int, int]]
        Rows and columns of the path, ``start`` first.
    """
    nrows, ncols = member.shape
    row, col = start
    path = [(row, col)]
    for _ in range(member.size):
        offset = D8_DIRECTIONS.get(int(fdir[row, col]))
        if offset is None or flow_dist[row, col] == 0:
            break
        row, col = row + offset[0], col + offset[1]
        if not (0 <= row < nrows and 0 <= col < ncols):
            break
        path.append((row, col))
        if not member[row, col]:
            break
    return path


def _window(
    src: rasterio.DatasetReader,
    bounds: tuple[float, float, float, float],
) -> Window:
    """Window of whole cells covering ``bounds`` plus one cell, within the raster."""
    win = from_bounds(*bounds, transform=src.transform)
    col0 = int(np.floor(win.col_off)) - 1
    row0 = int(np.floor(win.row_off)) - 1
    col1 = int(np.ceil(win.col_off + win.width)) + 1
    row1 = int(np.ceil(win.row_off + win.height)) + 1
    return _clamped(src, row0, col0, row1, col1)


def _clamped(
    src: rasterio.DatasetReader, row0: int, col0: int, row1: int, col1: int
) -> Window:
    row0, col0 = max(row0, 0), max(col0, 0)
    row1, col1 = min(row1, src.height), min(col1, src.width)
    return Window(col0, row0, max(col1 - col0, 0), max(row1 - row0, 0))


def _read_members(
    src: rasterio.DatasetReader,
    labels: np.ndarray,
    bounds: tuple[float, float, float, float],
) -> tuple[Window, np.ndarray]:
    """Read the cells of ``labels``, growing the window until it holds them all.

    The watershed is D8-connected, so it lies inside the window once no
    side of it within the raster has a cell of the watershed.
    """
    win = _window(src, bounds)
    while True:
        member = np.isin(src.read(1, window=win), labels)
        row0, col0 = int(win.row_off), int(win.col_off)
        row1, col1 = row0 + int(win.height), col0 + int(win.width)
        grow = (
            max(_MIN_GROWTH_CELLS, int(win.height) // 2),
            max(_MIN_GROWTH_CELLS, int(win.width) // 2),
        )
        new = (
            row0 - grow[0] if row0 > 0 and member[0, :].any() else row0,
            col0 - grow[1] if col0 > 0 and member[:, 0].any() else col0,
            row1 + grow[0] if row1 < src.height and member[-1, :].any() else row1,
            col1 + grow[1] if col1 < src.width and member[:, -1].any() else col1,
        )
        if new == (row0, col0, row1, col1):
            return win, member
        win = _clamped(src, *new)


def path_coords(
    cells: Sequence[tuple[int, int]], transform: Affine
) -> list[tuple[float, float]]:
    """Centres of the cells of a path where its direction changes, and its ends.

    The dropped cells lie on the straight line between their neighbours, so
    the line is the one through all the centres (as ``stream_network``).

    Parameters
    ----------
    cells : Sequence[tuple[int, int]]
        Rows and columns of the path in the grid of ``transform``.
    transform : Affine
        Transform of the grid of ``cells`` (EPSG:2180).

    Returns
    -------
    list[tuple[float, float]]
        Coordinates in EPSG:2180, from the first cell to the last.
    """
    kept = list(cells[:1])
    for prev, cell, nxt in zip(cells, cells[1:], cells[2:], strict=False):
        step_in = (cell[0] - prev[0], cell[1] - prev[1])
        if step_in != (nxt[0] - cell[0], nxt[1] - cell[1]):
            kept.append(cell)
    kept.extend(cells[1:][-1:])
    coords = []
    for row, col in kept:
        x, y = transform @ (col + 0.5, row + 0.5)
        coords.append((float(x), float(y)))
    return coords


def _farthest_heads(
    member: np.ndarray, flow_dist: np.ndarray, nodata: float | None
) -> tuple[tuple[int, int] | None, tuple[int, int] | None]:
    """Cells of a watershed farthest from the outlet, overall and on its boundary.

    The candidates are the cells of ``member`` with a flow distance (not
    ``nodata``), and of them the cells with a 4-neighbour outside ``member`` or
    beyond the array; each cell is ``np.argmax`` of the flow distances with -inf
    at the other cells, in one pass and without a mask of the window.

    Returns
    -------
    tuple[tuple[int, int] | None, tuple[int, int] | None]
        Row and column of each, None without a candidate.
    """
    longest, divide = _farthest_flat(
        member,
        flow_dist,
        np.nan if nodata is None else np.result_type(flow_dist, nodata).type(nodata),
        nodata is not None,
    )
    ncols = member.shape[1]
    return (
        None if longest < 0 else (longest // ncols, longest % ncols),
        None if divide < 0 else (divide // ncols, divide % ncols),
    )


@numba.njit(cache=True)
def _farthest_flat(
    member: np.ndarray, flow_dist: np.ndarray, nodata: float, has_nodata: bool
) -> tuple[int, int]:
    """Flat indices of _farthest_heads, -1 without a candidate.

    Each is the ``np.argmax`` of its values (the flow distance at a candidate,
    -inf elsewhere): the first largest in the order of the flat indices, the first
    NaN before any number.
    """
    nrows, ncols = member.shape
    longest = divide = 0
    longest_value = divide_value = -np.inf
    any_start = any_boundary = False
    for row in range(nrows):
        for col in range(ncols):
            k = row * ncols + col
            start = member[row, col] and (
                not has_nodata or flow_dist[row, col] != nodata
            )
            boundary = start and (
                row == 0
                or row == nrows - 1
                or col == 0
                or col == ncols - 1
                or not member[row - 1, col]
                or not member[row + 1, col]
                or not member[row, col - 1]
                or not member[row, col + 1]
            )
            any_start |= start
            any_boundary |= boundary
            value = flow_dist[row, col] if start else -np.inf
            if k == 0 or (
                not np.isnan(longest_value)
                and (np.isnan(value) or value > longest_value)
            ):
                longest, longest_value = k, value
            value = flow_dist[row, col] if boundary else -np.inf
            if k == 0 or (
                not np.isnan(divide_value) and (np.isnan(value) or value > divide_value)
            ):
                divide, divide_value = k, value
    return (longest if any_start else -1), (divide if any_boundary else -1)


def _flow_path(
    cells: Sequence[tuple[int, int]],
    flow_dist: np.ndarray,
    baseline_m: float,
    transform: Affine,
    own_end_m: float | None = None,
) -> FlowPath | None:
    """Flow path of ``cells``; None when its head is not upstream of the outlet.

    ``own_end_m`` is the flow distance of the last cell when ``cells`` is only
    the part of a path from its head (the default: ``baseline_m``).
    """
    head_m = float(flow_dist[cells[0]])
    length_m = head_m - baseline_m
    if length_m <= 0:
        return None
    own_m = length_m if own_end_m is None else head_m - own_end_m
    return FlowPath(
        length_km=round(length_m / 1000.0, 4),
        own_length_km=round(own_m / 1000.0, 4),
        coords_2180=path_coords(cells, transform),
    )


def profile_equal_area_slope(
    cells: Sequence[tuple[int, int]],
    flow_dist: np.ndarray,
    flow_dist_nodata: float | None,
    dem: np.ndarray,
    dem_nodata: float | None,
) -> float | None:
    """Equal-area slope of the longitudinal profile of a D8 path (Lutz's Jg).

    The profile runs from the last cell of the path up to its head: each cell at
    its flow distance from the last one and at its elevation on the filled DEM,
    so it is the profile of the length of the path (``flow_path_length_km`` for
    the longest flow path). Hydrolog's ``equal_area_slope`` gives S = 2A/L², A the
    area of the profile above the elevation of its first point, by the trapezoid
    rule (KZGW 2017, annex 2, p. 97; Hydrolog ADR-0053). The last cell of a path
    lies outside the watershed: without an elevation or a flow distance (beyond
    the data) the profile starts at the cell above it.

    Parameters
    ----------
    cells : Sequence[tuple[int, int]]
        Rows and columns of the path, its head first (``trace_flow_path``).
    flow_dist : np.ndarray
        Flow distance to the outlet of the grid [m].
    flow_dist_nodata : float | None
        Nodata value of ``flow_dist``.
    dem : np.ndarray
        Filled DEM on the grid of ``flow_dist`` [m].
    dem_nodata : float | None
        Nodata value of ``dem``.

    Returns
    -------
    float | None
        The slope [m/m] to 6 decimals; None for a path of fewer than two cells
        with a value, a cell above the last one without an elevation or a flow
        distance, or a profile that does not rise above its first point on the
        whole (Hydrolog's precondition ``positive_area``, a slope of 0 to 6
        decimals included): never 0, which Hydrolog's watershed refuses.
    """
    rows, cols = np.asarray(cells, dtype=np.intp).reshape(-1, 2).T
    distance = flow_dist[rows, cols].astype(np.float64)[::-1]
    elevation = dem[rows, cols].astype(np.float64)[::-1]
    valid = np.isfinite(distance) & np.isfinite(elevation)
    if flow_dist_nodata is not None:
        valid &= distance != flow_dist_nodata
    if dem_nodata is not None:
        valid &= elevation != dem_nodata
    start = 0 if valid[0] else 1
    if len(valid) - start < 2 or not valid[start:].all():
        return None
    distance, elevation = distance[start:], elevation[start:]
    try:
        slope = round(equal_area_slope(distance - distance[0], elevation), 6)
    except InvalidParameterError:
        return None
    return slope if slope > 0 else None


def compute_flow_paths(
    segment_idxs: Sequence[int],
    bounds_2180: tuple[float, float, float, float],
    baseline_m: float,
    labels_path: str,
    flow_dist_path: str,
    flowdir_path: str,
    dem_path: str | None = None,
) -> WatershedFlowPaths:
    """Longest flow path of a watershed and the one from its boundary.

    Parameters
    ----------
    segment_idxs : Sequence[int]
        Labels of the sub-catchments of the watershed in ``labels_path``.
    bounds_2180 : tuple[float, float, float, float]
        Approximate extent of the watershed (minx, miny, maxx, maxy), EPSG:2180;
        the window grows until it covers all the cells of the watershed.
    baseline_m : float
        Flow distance at the outlet of the watershed [m], the baseline of its
        longest flow path.
    labels_path : str
        Label raster of the threshold of ``segment_idxs``.
    flow_dist_path : str
        Flow distance raster [m].
    flowdir_path : str
        Saved D8 flow directions of the pipeline (int16, 0 = none).
    dem_path : str | None
        Filled DEM of the pipeline (``dem_mosaic_02_filled``), for the equal-area
        slope of the longest flow path; without it, or off the grid of the
        labels, the slope is None.

    Returns
    -------
    WatershedFlowPaths
        A path is None when the watershed has no cell in ``labels_path`` or
        the first cell of the path is not upstream of the outlet. The divide
        path is also None when it starts at the head of the longest path
        (``divide_is_longest``); otherwise its line ends at its first cell on
        the longest path, downstream of which D8 paths coincide.
    """
    labels = np.asarray(segment_idxs, dtype=np.int64)
    if labels.size == 0 or np.isnan(baseline_m):
        return NO_FLOW_PATHS
    with (
        rasterio.open(labels_path) as labels_src,
        rasterio.open(flow_dist_path) as dist_src,
        rasterio.open(flowdir_path) as fdir_src,
    ):
        grid = (labels_src.shape, labels_src.transform)
        if (dist_src.shape, dist_src.transform) != grid or (
            fdir_src.shape,
            fdir_src.transform,
        ) != grid:
            logger.warning(
                "Flow paths: %s, %s and %s are not on one grid",
                labels_path,
                flow_dist_path,
                flowdir_path,
            )
            return NO_FLOW_PATHS
        win, member = _read_members(labels_src, labels, bounds_2180)
        if not member.any():
            return NO_FLOW_PATHS
        flow_dist = dist_src.read(1, window=win)
        fdir = fdir_src.read(1, window=win)
        nodata = dist_src.nodata
        transform = window_transform(win, labels_src.transform)
        dem, dem_nodata = _read_dem(dem_path, grid, win)
    return watershed_flow_paths(
        member, flow_dist, fdir, nodata, baseline_m, transform, dem, dem_nodata
    )


def _read_dem(
    dem_path: str | None, grid: tuple[tuple[int, int], Affine], win: Window
) -> tuple[np.ndarray | None, float | None]:
    """Read a window of the filled DEM; None without it or off ``grid``."""
    if dem_path is None:
        return None, None
    with rasterio.open(dem_path) as dem_src:
        if (dem_src.shape, dem_src.transform) != grid:
            logger.warning("Flow paths: %s is not on the grid of the labels", dem_path)
            return None, None
        return dem_src.read(1, window=win), dem_src.nodata


def watershed_flow_paths(
    member: np.ndarray,
    flow_dist: np.ndarray,
    fdir: np.ndarray,
    nodata: float | None,
    baseline_m: float,
    transform: Affine,
    dem: np.ndarray | None = None,
    dem_nodata: float | None = None,
) -> WatershedFlowPaths:
    """Longest flow path and the one from the boundary of the cells of a watershed.

    Parameters
    ----------
    member : np.ndarray
        Cells of the watershed (bool, 2-D), all upstream of its outlet.
    flow_dist : np.ndarray
        Flow distance to the outlet of the grid [m], on the grid of ``member``.
    fdir : np.ndarray
        Saved D8 flow directions of the pipeline (1 = E ... 128 = NE, 0 = none).
    nodata : float | None
        Nodata value of ``flow_dist``.
    baseline_m : float
        Flow distance at the outlet of the watershed [m].
    transform : Affine
        Transform of the grid of ``member`` (EPSG:2180).
    dem : np.ndarray | None
        Filled DEM on the grid of ``member`` [m]; with it the longest flow path
        gets the equal-area slope of its profile (``profile_equal_area_slope``).
    dem_nodata : float | None
        Nodata value of ``dem``.

    Returns
    -------
    WatershedFlowPaths
        As ``compute_flow_paths``.
    """
    longest_head, divide_head = _farthest_heads(member, flow_dist, nodata)
    if longest_head is None:
        return NO_FLOW_PATHS
    longest_cells = trace_flow_path(longest_head, member, fdir, flow_dist)
    longest = _flow_path(longest_cells, flow_dist, baseline_m, transform)
    slope = (
        profile_equal_area_slope(longest_cells, flow_dist, nodata, dem, dem_nodata)
        if dem is not None and longest is not None
        else None
    )
    at_edge = None
    if dem is not None:
        outlet = next(cell for cell in reversed(longest_cells) if member[cell])
        valid = (
            np.ones(dem.shape, dtype=bool) if dem_nodata is None else dem != dem_nodata
        )
        at_edge = reaches_data_edge(member, valid, outlet)
        del valid
    if divide_head is None:
        return WatershedFlowPaths(
            longest=longest,
            divide=None,
            equal_area_slope_m_per_m=slope,
            reaches_data_edge=at_edge,
        )
    if divide_head == longest_head:
        return WatershedFlowPaths(
            longest=longest,
            divide=None,
            divide_is_longest=longest is not None,
            equal_area_slope_m_per_m=slope,
            reaches_data_edge=at_edge,
        )
    divide_cells = trace_flow_path(divide_head, member, fdir, flow_dist)
    on_longest = set(longest_cells)
    meet = next((i for i, cell in enumerate(divide_cells) if cell in on_longest), None)
    if meet is None:
        divide = _flow_path(divide_cells, flow_dist, baseline_m, transform)
    else:
        divide = _flow_path(
            divide_cells[: meet + 1],
            flow_dist,
            baseline_m,
            transform,
            own_end_m=float(flow_dist[divide_cells[meet]]),
        )
    return WatershedFlowPaths(
        longest=longest,
        divide=divide,
        equal_area_slope_m_per_m=slope,
        reaches_data_edge=at_edge,
    )
