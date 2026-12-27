"""scripts.delineate_dem gives the watershed of a point from a DEM file alone.

The DEM is a valley 800 m wide that falls to the south from a divide, with a ridge on
each side. The flow directions go to the lowest neighbour, aslant to the axis: the
watershed of a point on the axis is the rectangle above it without two corners.
"""

import json
from functools import partial
from pathlib import Path

import geopandas as gpd
import numpy as np
import pyogrio
import pytest
import rasterio
from hydrolog import WatershedParameters
from rasterio.transform import from_origin
from shapely.geometry import Point

from scripts.delineate_dem import delineate, main
from utils.geometry import transform_pl1992_to_wgs84

X0, Y0 = 640_000.0, 336_000.0  # south-west corner
CELLS, CELL_M = 121, 10.0
AXIS_X, DIVIDE_Y = X0 + 605.0, Y0 + 1000.0
HALF_WIDTH_M = 400.0
LINE = "Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, NMT"


@pytest.fixture(scope="module")
def dem(tmp_path_factory: pytest.TempPathFactory) -> Path:
    rows, cols = np.mgrid[0:CELLS, 0:CELLS]
    x = X0 + (cols + 0.5) * CELL_M
    y = Y0 + (CELLS - rows - 0.5) * CELL_M
    across = HALF_WIDTH_M - np.abs(np.abs(x - AXIS_X) - HALF_WIDTH_M)
    along = (DIVIDE_Y - Y0) - np.abs(y - DIVIDE_Y)
    path = tmp_path_factory.mktemp("dem") / "sheet.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=CELLS,
        height=CELLS,
        count=1,
        dtype="float32",
        crs="EPSG:2180",
        nodata=-9999.0,
        transform=from_origin(X0, Y0 + CELLS * CELL_M, CELL_M, CELL_M),
    ) as target:
        target.write((100 + 0.05 * across + 0.02 * along).astype("float32"), 1)
    (path.parent / "ATTRIBUTION.txt").write_text(f"{LINE}\n", encoding="utf-8")
    return path


def test_the_outline_and_the_file_of_hydrolog_hold_the_valley_above_the_point(
    dem: Path, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # 30 m beside the axis: the outlet is looked for in the valley's bottom
    lon, lat = transform_pl1992_to_wgs84(AXIS_X + 30, Y0 + 405)
    place = ("--latitude", str(lat), "--longitude", str(lon))
    main(["--input-file", str(dem), *place, "-o", str(tmp_path),
          "--threshold-m2", "50000", "--hydro-resolution-m", "10",
          "--json"])  # fmt: skip

    document = json.loads(capsys.readouterr().out)
    outline = gpd.read_file(tmp_path / "hydrograf_watershed.gpkg", layer="outline")
    watershed = WatershedParameters.from_json(
        (tmp_path / "hydrograf_watershed.json").read_text(encoding="utf-8")
    )
    length_m = DIVIDE_Y - (Y0 + 360)  # the outlet, 45 m below the point
    expected_km2 = (2 * HALF_WIDTH_M * length_m - HALF_WIDTH_M**2) / 1e6
    assert watershed.area_km2 == pytest.approx(expected_km2, rel=0.01)
    assert outline.crs.to_epsg() == 2180
    info = pyogrio.read_info(tmp_path / "hydrograf_watershed.gpkg", layer="outlet")
    assert info["dataset_metadata"] == {
        "hydrograf_schema": "hydrograf-watershed-outline/1"
    }
    assert outline.area.sum() / 1e6 == pytest.approx(watershed.area_km2, abs=1e-4)
    assert document["result"]["outlet_moved_m"] <= 50.0
    assert document["notices"] == []
    written = json.loads((tmp_path / "hydrograf_watershed.json").read_text("utf-8"))
    assert written["attribution"] == [LINE]


def test_a_watershed_at_the_end_of_the_dem_says_so(dem: Path, tmp_path: Path) -> None:
    """The slope beyond the divide falls to the north edge; its sides are cut."""
    cut = tmp_path / "cut.tif"
    with rasterio.open(dem) as source:
        data, profile = source.read(1), source.profile
    data[:40] = -9999.0  # the upper part of the valley is not on this sheet
    with rasterio.open(cut, "w", **profile) as target:
        target.write(data, 1)
    watershed = partial(
        delineate,
        point=Point(AXIS_X, Y0 + 405),
        snap_m=20.0,
        cell_m=10.0,
        threshold_m2=50_000,
    )

    assert watershed(cut).cut
    assert not watershed(dem).cut


def test_a_point_outside_the_dem_is_refused(dem: Path) -> None:
    with pytest.raises(ValueError, match="no data around the point"):
        delineate(
            dem, Point(X0 - 200, Y0 + 405), snap_m=50, cell_m=10, threshold_m2=50_000
        )
