"""The soil groups of an area: a gap takes the nearest group and says so (ADR-097)."""

import numpy as np
import pytest
import rasterio
import shapely
from rasterio.transform import from_origin

from utils.soil_groups import soil_polygons

X0, Y0 = 500_000.0, 500_000.0
BOX = (X0, Y0, X0 + 1000, Y0 + 250)


def _raster(path, codes):
    data = np.array([codes], dtype=np.uint8)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        width=len(codes),
        height=1,
        count=1,
        dtype="uint8",
        crs="EPSG:2180",
        transform=from_origin(X0, Y0 + 250, 250, 250),
    ) as dst:
        dst.write(data, 1)
    return path


def test_a_gap_takes_the_nearest_group_as_a_polygon_of_its_own(tmp_path):
    """Cells A, no data, no data, D: the gap is one cell of A and one of D, assumed."""
    pieces = soil_polygons(_raster(tmp_path / "hsg.tif", [1, 0, 0, 4]), BOX)

    assert sorted((p.group, p.assumed, p.geom.bounds[0] - X0) for p in pieces) == [
        ("A", False, 0.0),
        ("A", True, 250.0),
        ("D", False, 750.0),
        ("D", True, 500.0),
    ]
    assert shapely.union_all([p.geom for p in pieces]).area == pytest.approx(250_000)


@pytest.mark.parametrize(("default", "expected"), [(None, []), ("C", [("C", True)])])
def test_an_area_without_soil_data_has_only_the_group_of_the_operator(
    tmp_path, default, expected
):
    pieces = soil_polygons(_raster(tmp_path / "hsg.tif", [0, 0, 0, 0]), BOX, default)

    assert [(p.group, p.assumed) for p in pieces] == expected
    assert sum(p.geom.area for p in pieces) == 250_000 * len(expected)
