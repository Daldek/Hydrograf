#!/usr/bin/env python3
r"""
Delineate the watershed of a point on a DEM file, without a database.

One run from the terrain to the outline and to the watershed file that Hydrolog reads:
the DEM goes through the pipeline of ``process_dem`` in a temporary directory, the point
moves to the cell of the largest flow accumulation within ``--snap-distance-m``, and the
cells that drain there are measured with the code of the panel „Zlewnia”
(``core.cell_parameters``). ``--output-dir`` gets:

- ``hydrograf_watershed.gpkg``: the outline (layer ``outline``) and the outlet
  (layer ``outlet``) in EPSG:2180;
- ``hydrograf_watershed.json``: Hydrolog's ``WatershedParameters``, the
  ``--watershed-file`` of its commands, with the provider lines of the DEM;
- ``ATTRIBUTION.txt``: the same lines, when the directory of the DEM has the file.

There is no CN: it needs the land cover and the soils, which a full run keeps in the
database.

Usage
-----
    cd backend
    python -m scripts.delineate_dem --input-file nmt.asc \
        --latitude 50.89 --longitude 21.03 --output-dir watershed
"""

import json
import logging
import math
import tempfile
from argparse import Namespace
from collections.abc import Sequence
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pyflwdir
from rasterio.features import shapes
from scipy.ndimage import binary_erosion
from shapely.geometry import LineString, Point, shape
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from core.cell_parameters import (
    CellWindow,
    d8_from_saved_flowdir,
    flow_path_parameters,
    main_channel,
    read_cell_window,
    terrain,
)
from core.constants import CRS_PL1992, DEFAULT_THRESHOLD_M2, M_PER_KM
from core.divide_flow_path import path_coords
from core.handoff import watershed_name, watershed_parameters
from scripts._cli import (
    Parser,
    Remark,
    Result,
    files_result,
    refused,
    require_path,
    run,
    tr,
)
from scripts.analyze_watershed import read_attribution_file, write_attribution_file
from scripts.export_catchment_parameters import open_rasters
from scripts.process_dem import process_dem
from utils.geometry import transform_pl1992_to_wgs84, transform_wgs84_to_pl1992

logger = logging.getLogger(__name__)

OUTLINE = "hydrograf_watershed.gpkg"
PARAMETERS = "hydrograf_watershed.json"


@dataclass(frozen=True)
class Delineation:
    """The watershed of a point.

    Attributes
    ----------
    outline : BaseGeometry
        Its cells as a polygon in EPSG:2180.
    outlet : Point
        Centre of its outlet cell in EPSG:2180.
    moved_m : float
        Distance from the point given to the outlet [m].
    morphometry : dict[str, Any]
        Its measures in the fields of ``MorphometricParameters``.
    cut : bool
        Whether it reaches the end of the DEM, so that a part may lie beyond.
    """

    outline: BaseGeometry
    outlet: Point
    moved_m: float
    morphometry: dict[str, Any]
    cut: bool


def delineate(
    dem: Path, point: Point, *, snap_m: float, cell_m: float, threshold_m2: int
) -> Delineation:
    """Return the watershed of a point on a DEM file.

    Parameters
    ----------
    dem : Path
        The DEM, a raster of ``process_dem`` in EPSG:2180.
    point : Point
        The point in EPSG:2180.
    snap_m : float
        Radius within which the outlet is the cell of the largest accumulation [m].
    cell_m : float
        Cell of the flow directions; a finer DEM is averaged onto it [m].
    threshold_m2 : int
        Catchment area from which a cell is a stream [m²].

    Raises
    ------
    ValueError
        When the DEM is not in EPSG:2180 or has no data around the point.
    """
    with tempfile.TemporaryDirectory(prefix="hydrograf-") as name:
        process_dem(
            dem,
            dry_run=True,
            save_intermediates=True,
            output_dir=Path(name),
            thresholds=[threshold_m2],
            hydro_resolution_m=cell_m,
        )
        with open_rasters(Path(name), threshold_m2, dem.stem) as rasters:
            cells = read_cell_window(rasters, tuple(rasters.filled_dem.bounds))
            side_m = rasters.cellsize_m
            threshold_cells = rasters.threshold_cells
    outlet = _outlet(cells, point, snap_m)
    d8 = d8_from_saved_flowdir(cells.fdir, cells.flow_dist, cells.valid)
    d8[outlet] = 0
    flow = pyflwdir.from_array(d8, ftype="d8", transform=cells.transform, latlon=False)
    member = flow.basins(idxs=np.array([np.ravel_multi_index(outlet, d8.shape)])) > 0
    cells = replace(cells, member=member)
    at = Point(cells.transform @ (outlet[1] + 0.5, outlet[0] + 0.5))
    outline = unary_union(
        [
            shape(geometry)
            for geometry, _ in shapes(
                member.astype(np.uint8), mask=member, transform=cells.transform
            )
        ]
    )
    return Delineation(
        outline=outline,
        outlet=at,
        moved_m=round(at.distance(point), 1),
        morphometry=_measures(cells, d8, outlet, outline, side_m, threshold_cells),
        cut=bool((member & ~binary_erosion(cells.valid)).any()),
    )


def _outlet(cells: CellWindow, point: Point, snap_m: float) -> tuple[int, int]:
    """Return the cell of the largest accumulation within ``snap_m`` of the point."""
    rows, cols = np.indices(cells.valid.shape)
    x, y = cells.transform @ (cols + 0.5, rows + 0.5)
    # With a radius below a cell the cell of the point itself is the outlet
    radius_m = max(snap_m, cells.transform.a * math.sqrt(0.5))
    near = cells.valid & (np.hypot(x - point.x, y - point.y) <= radius_m)
    if not near.any():
        raise ValueError("the DEM has no data around the point")
    row, col = np.unravel_index(np.argmax(np.where(near, cells.acc, -1)), near.shape)
    return int(row), int(col)


def _measures(
    cells: CellWindow,
    d8: np.ndarray,
    outlet: tuple[int, int],
    outline: BaseGeometry,
    side_m: float,
    threshold_cells: int,
) -> dict[str, Any]:
    """Return the morphometry of the member cells, as the panel measures it."""
    measures, _ = terrain(cells, side_m)
    flow, _ = flow_path_parameters(cells, d8, outlet, threshold_cells)
    channel: dict[str, Any] = {}
    path = main_channel(cells, outlet, cells.valid & (cells.acc >= threshold_cells))
    if len(path) > 1:
        line = LineString(path_coords(path, cells.transform))
        drop_m = float(cells.dem[path[-1]]) - float(cells.dem[outlet])
        channel = {
            "channel_length_km": round(line.length / M_PER_KM, 4),
            "channel_slope_m_per_m": round(drop_m / line.length, 6) or None,
            "length_to_centroid_km": round(
                line.project(outline.centroid) / M_PER_KM, 4
            ),
        }
    return {
        **measures,
        "perimeter_km": round(outline.length / M_PER_KM, 4),
        "length_km": flow["flow_path_length_km"],
        **channel,
        **flow,
    }


def write(found: Delineation, dem: Path, output_dir: Path) -> list[Path]:
    """Write the outline, the parameters and the provider lines of a watershed."""
    lines = read_attribution_file(dem.parent)
    longitude, latitude = transform_pl1992_to_wgs84(found.outlet.x, found.outlet.y)
    parameters = {
        **watershed_parameters(found.morphometry, watershed_name(latitude, longitude)),
        "source": "Hydrograf",
        "crs": CRS_PL1992,
    }
    if lines.attribution:
        parameters["attribution"] = list(lines.attribution)
    if lines.terms_notice:
        parameters["terms_notice"] = list(lines.terms_notice)
    output_dir.mkdir(parents=True, exist_ok=True)
    outline, table = output_dir / OUTLINE, output_dir / PARAMETERS
    outline.unlink(missing_ok=True)
    for layer, geometry in (("outline", found.outline), ("outlet", found.outlet)):
        gpd.GeoDataFrame(
            {"area_km2": [found.morphometry["area_km2"]]},
            geometry=[geometry],
            crs=CRS_PL1992,
        ).to_file(
            outline,
            layer=layer,
            driver="GPKG",
            dataset_metadata={"hydrograf_schema": "hydrograf-watershed-outline/1"},
        )
    table.write_text(
        json.dumps(parameters, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    cited = write_attribution_file(output_dir, lines)
    return [outline, table, *([cited] if cited else [])]


def build_parser() -> Parser:
    """Declare the options."""
    parser = Parser(
        "delineate_dem",
        tr(
            "Wyznacza zlewnię punktu na pliku NMT, bez bazy danych: jej granicę "
            "(GeoPackage) i parametry dla Hydrologa (JSON).",
            "Delineates the watershed of a point on a DEM file, without a database: "
            "its outline (GeoPackage) and its parameters for Hydrolog (JSON).",
        ),
        examples=(
            "--input-file nmt.asc --latitude 50.89 --longitude 21.03 "
            "--output-dir watershed",
        ),
    )
    parser.option(
        "--input-file",
        tr("raster NMT w EPSG:2180", "raster of the DEM in EPSG:2180"),
        kind=Path,
        required=True,
    )
    parser.option(
        "--latitude",
        tr("szerokość geograficzna (WGS84)", "latitude (WGS84)"),
        kind=float,
        required=True,
        unit="deg",
    )
    parser.option(
        "--longitude",
        tr("długość geograficzna (WGS84)", "longitude (WGS84)"),
        kind=float,
        required=True,
        unit="deg",
    )
    parser.option(
        "--output-dir",
        tr("katalog wyników", "directory of the results"),
        short="-o",
        kind=Path,
        required=True,
    )
    parser.option(
        "--snap-distance-m",
        tr(
            "promień, w którym punkt przechodzi na komórkę największej akumulacji",
            "radius within which the point moves to the cell of the largest "
            "accumulation",
        ),
        kind=float,
        default=50.0,
        unit="m",
    )
    parser.option(
        "--hydro-resolution-m",
        tr("komórka kierunków spływu", "cell of the flow directions"),
        kind=float,
        default=5.0,
        unit="m",
    )
    parser.option(
        "--threshold-m2",
        tr(
            "powierzchnia zlewni, od której zaczyna się ciek",
            "catchment area at which a stream begins",
        ),
        kind=int,
        default=DEFAULT_THRESHOLD_M2,
        unit="m2",
    )
    return parser


def _run(args: Namespace) -> Result:
    require_path("--input-file", args.input_file)
    if args.check:
        return files_result(
            [args.output_dir / OUTLINE, args.output_dir / PARAMETERS], check=True
        )
    try:
        found = delineate(
            args.input_file,
            transform_wgs84_to_pl1992(args.latitude, args.longitude),
            snap_m=args.snap_distance_m,
            cell_m=args.hydro_resolution_m,
            threshold_m2=args.threshold_m2,
        )
    except ValueError as exc:
        raise refused(exc, "--input-file") from exc
    files = write(found, args.input_file, args.output_dir)
    longitude, latitude = transform_pl1992_to_wgs84(found.outlet.x, found.outlet.y)
    area = found.morphometry["area_km2"]
    listed = ", ".join(str(path) for path in files)
    return Result(
        {
            "files": [str(path) for path in files],
            "outlet": {"latitude": latitude, "longitude": longitude},
            "outlet_moved_m": found.moved_m,
            "reaches_the_end_of_the_dem": found.cut,
            "morphometry": found.morphometry,
        },
        tr(
            f"Zlewnia {area} km², ujście {found.moved_m} m od punktu. "
            f"Zapisano: {listed}",
            f"Watershed of {area} km², its outlet {found.moved_m} m from the point. "
            f"Written: {listed}",
        ),
        remarks=(
            [
                Remark(
                    "dem_ends_in_watershed",
                    "Zlewnia sięga krawędzi danych NMT, więc jej część może leżeć "
                    "dalej: pobierz sąsiedni arkusz i powtórz.",
                    "The watershed reaches the end of the DEM's data, so a part of it "
                    "may lie beyond: download the next sheet and repeat.",
                )
            ]
            if found.cut
            else []
        ),
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Run the script."""
    run(build_parser, _run, argv)


if __name__ == "__main__":
    main()
