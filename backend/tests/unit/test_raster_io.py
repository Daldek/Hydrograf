"""Tests for core.raster_io module."""

from pathlib import Path

import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin, rowcol

from core.raster_io import (
    cells_window,
    read_ascii_grid,
    read_raster,
    read_window,
    require_dem,
    require_heights,
    save_raster_geotiff,
)


def _write_dem(path, cells=((1.0, 2.0), (3.0, 4.0)), **profile):
    """A DEM of 1 m cells in PL-1992, with the given parts of its header changed."""
    data = np.array(cells, dtype=np.float32)
    unit, scale = profile.pop("unit", None), profile.pop("scale", 1.0)
    header = {
        "crs": "EPSG:2180",
        "transform": from_origin(500_000, 400_000, 1, 1),
        "nodata": -9999.0,
    } | profile
    with rasterio.open(
        path, "w", driver="GTiff", height=2, width=2, count=1, dtype="float32", **header
    ) as dst:
        dst.write(data, 1)
        dst.scales = (scale,)
        if unit:
            dst.units = (unit,)
    return path


# EPSG:2180 in the words of ArcGIS, as the .prj beside an .asc has them
_ESRI_CS92 = (
    'PROJCS["ETRS_1989_Poland_CS92",GEOGCS["GCS_ETRS_1989",DATUM["D_ETRS_1989",'
    'SPHEROID["GRS_1980",6378137.0,298.257222101]],PRIMEM["Greenwich",0.0],'
    'UNIT["Degree",0.0174532925199433]],PROJECTION["Transverse_Mercator"],'
    'PARAMETER["False_Easting",500000.0],PARAMETER["False_Northing",-5300000.0],'
    'PARAMETER["Central_Meridian",19.0],PARAMETER["Scale_Factor",0.9993],'
    'PARAMETER["Latitude_Of_Origin",0.0],UNIT["Meter",1.0]]'
)


class TestRequireDem:
    """A DEM that would be read as another terrain is refused."""

    @pytest.mark.parametrize(
        "header",
        [
            {},
            {"unit": "metre"},
            {"crs": None},
            # Heights of the national system, as GDAL writes it of a sheet of GUGiK
            {"crs": "EPSG:2180+9651"},
            {"crs": _ESRI_CS92},
        ],
    )
    def test_metres_of_pl_1992_are_taken(self, tmp_path, header):
        require_dem(_write_dem(tmp_path / "dem.tif", **header))

    @pytest.mark.parametrize(
        ("header", "message"),
        [
            ({"crs": "EPSG:2177"}, "reproject it first"),
            ({"crs": "EPSG:4326"}, "reproject it first"),
            # The name of PL-1992 with another false easting
            ({"crs": _ESRI_CS92.replace("500000.0", "400000.0")}, "reproject it first"),
            # PL-2000 without a CRS, as every .asc, and in a mosaic told another CRS
            (
                {"crs": None, "transform": from_origin(6_500_000, 5_800_000, 1, 1)},
                "does not lie in EPSG:2180",
            ),
            (
                {"transform": from_origin(6_500_000, 5_800_000, 1, 1)},
                "does not lie in EPSG:2180",
            ),
            ({"transform": from_origin(500_000, 400_000, 1, 2)}, "square"),
            ({"unit": "ft"}, "ft"),
            ({"unit": "cm"}, "cm"),
            ({"scale": 0.01}, "scale 0.01"),
        ],
    )
    def test_another_system_shape_or_unit_is_refused(self, tmp_path, header, message):
        path = _write_dem(tmp_path / "dem.tif", **header)

        with pytest.raises(ValueError, match=message):
            require_dem(path)


class TestRequireHeights:
    @pytest.mark.parametrize("undeclared", [-99999.0, -3.4e38, 25_000.0, np.nan])
    def test_a_value_that_is_no_height_is_refused(self, undeclared):
        dem = np.array([[170.0, undeclared], [-9999.0, 171.0]], dtype=np.float32)

        with pytest.raises(ValueError, match="does not declare as nodata"):
            require_heights(Path("dem.asc"), dem, dem != -9999.0)

    def test_heights_and_declared_nodata_are_taken(self):
        dem = np.array([[-1.8, 2499.0], [-9999.0, 171.0]], dtype=np.float32)

        require_heights(Path("dem.asc"), dem, dem != -9999.0)
        require_heights(Path("dem.asc"), dem, np.zeros((2, 2), dtype=bool))


@pytest.mark.parametrize("nodata", [np.nan, -9999.0, None])
def test_nan_cells_are_read_as_nodata(tmp_path, nodata):
    path = _write_dem(tmp_path / "dem.tif", ((np.nan, 2.0), (3.0, 4.0)), nodata=nodata)

    dem, metadata = read_raster(path)

    assert metadata["nodata_value"] == -9999.0
    np.testing.assert_array_equal(dem, [[-9999.0, 2.0], [3.0, 4.0]])


class TestReadAsciiGrid:
    """Tests for read_ascii_grid function."""

    def _write_asc(self, path: Path, content: str):
        path.write_text(content)

    def test_reads_valid_asc(self, tmp_path):
        asc_file = tmp_path / "test.asc"
        self._write_asc(
            asc_file,
            "ncols 3\nnrows 2\nxllcorner 500000\nyllcorner 500000\n"
            "cellsize 1.0\nNODATA_value -9999\n"
            "1 2 3\n4 5 6\n",
        )
        dem, meta = read_ascii_grid(asc_file)
        assert dem.shape == (2, 3)
        assert meta["ncols"] == 3
        assert meta["nrows"] == 2
        assert meta["cellsize"] == 1.0
        assert meta["nodata_value"] == -9999.0
        assert dem[0, 0] == pytest.approx(1.0)
        assert dem[1, 2] == pytest.approx(6.0)

    def test_nodata_handling(self, tmp_path):
        asc_file = tmp_path / "test.asc"
        self._write_asc(
            asc_file,
            "ncols 2\nnrows 2\nxllcorner 0\nyllcorner 0\n"
            "cellsize 10\nNODATA_value -9999\n"
            "1 -9999\n3 4\n",
        )
        dem, meta = read_ascii_grid(asc_file)
        assert dem[0, 1] == pytest.approx(-9999.0)

    def test_a_header_without_nodata_and_a_grid_of_one_row(self, tmp_path):
        """NODATA_value may lack: the first row of heights was read as the header."""
        asc_file = tmp_path / "test.asc"
        header = "ncols 3\nnrows {}\nxllcorner 0\nyllcorner 0\ncellsize 10\n"

        self._write_asc(asc_file, header.format(2) + "1 2 3\n4 5 6\n")
        dem, meta = read_ascii_grid(asc_file)
        assert dem.tolist() == [[1, 2, 3], [4, 5, 6]]
        assert meta["nodata_value"] == -9999.0

        self._write_asc(asc_file, header.format(1) + "1 2 3\n")
        assert read_ascii_grid(asc_file)[0].tolist() == [[1, 2, 3]]

    def test_file_not_found(self):
        with pytest.raises(FileNotFoundError):
            read_ascii_grid(Path("/nonexistent/file.asc"))


class TestSaveRasterGeotiff:
    """Tests for save_raster_geotiff function."""

    def test_saves_and_is_valid(self, tmp_path):
        import rasterio

        dem = np.array([[1.0, 2.0], [3.0, 4.0]], dtype=np.float32)
        metadata = {
            "xllcorner": 500000.0,
            "yllcorner": 500000.0,
            "cellsize": 1.0,
            "ncols": 2,
            "nrows": 2,
            "nodata_value": -9999.0,
        }
        out_path = tmp_path / "test.tif"
        save_raster_geotiff(
            dem,
            metadata,
            out_path,
            nodata=-9999,
            dtype="float32",
        )
        assert out_path.exists()

        with rasterio.open(out_path) as src:
            assert src.tags()["hydrograf_schema"] == "hydrograf-raster/1"
            data = src.read(1)
            assert data.shape == (2, 2)
            assert src.crs.to_epsg() == 2180


# A 6 x 16 grid of 10 m cells whose values tell their place: 100 * row + col
X0, Y_TOP, CELL, NODATA = 500000.0, 600000.0, 10.0, -9999.0
GRID = (100.0 * np.arange(6)[:, None] + np.arange(16)[None, :]).astype(np.float32)


def _write_tif(path, values, west=X0, nodata=NODATA):
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=values.shape[0],
        width=values.shape[1],
        count=1,
        dtype="float32",
        crs="EPSG:2180",
        transform=from_origin(west, Y_TOP, CELL, CELL),
        nodata=nodata,
    ) as dst:
        dst.write(values, 1)
    return path


def _write_vrt(path, tiles):
    """VRT mosaic of GRID from GeoTIFF tiles given as (file name, first column)."""
    rows, cols = GRID.shape
    sources = []
    for i, (name, col) in enumerate(tiles):
        width = (tiles[i + 1][1] if i + 1 < len(tiles) else cols) - col
        sources.append(
            "<SimpleSource>"
            f'<SourceFilename relativeToVRT="1">{name}</SourceFilename>'
            "<SourceBand>1</SourceBand>"
            f'<SrcRect xOff="0" yOff="0" xSize="{width}" ySize="{rows}"/>'
            f'<DstRect xOff="{col}" yOff="0" xSize="{width}" ySize="{rows}"/>'
            "</SimpleSource>"
        )
    path.write_text(
        f'<VRTDataset rasterXSize="{cols}" rasterYSize="{rows}">'
        f"<GeoTransform>{X0}, {CELL}, 0.0, {Y_TOP}, 0.0, {-CELL}</GeoTransform>"
        '<VRTRasterBand dataType="Float32" band="1">'
        f"<NoDataValue>{NODATA}</NoDataValue>{''.join(sources)}"
        "</VRTRasterBand></VRTDataset>"
    )
    return path


def _on_grid(window):
    """GRID under the centre of each cell of the window, NODATA off it."""
    expected = np.full(window.data.shape, NODATA, dtype=np.float32)
    for r, c in np.ndindex(window.data.shape):
        x, y = window.transform @ (c + 0.5, r + 0.5)
        row, col = int((Y_TOP - y) // CELL), int((x - X0) // CELL)
        if 0 <= row < GRID.shape[0] and 0 <= col < GRID.shape[1]:
            expected[r, c] = GRID[row, col]
    return expected


def _centre(row, col):
    return X0 + (col + 0.5) * CELL, Y_TOP - (row + 0.5) * CELL


def _read(path, bounds, margin_m=0.0):
    """The cells_window around ``bounds``, read from the raster at ``path``."""
    with rasterio.open(path) as src:
        return read_window(src, cells_window(src.transform, bounds, margin_m))


class TestReadWindow:
    """Tests for cells_window and read_window (the reads of the API at query time)."""

    @pytest.fixture(params=["GeoTIFF", "VRT of two tiles"])
    def raster(self, request, tmp_path):
        """GRID as one GeoTIFF or as a VRT of a west and an east tile."""
        if request.param == "GeoTIFF":
            return _write_tif(tmp_path / "dem.tif", GRID)
        _write_tif(tmp_path / "west.tif", GRID[:, :7].copy())
        _write_tif(tmp_path / "east.tif", GRID[:, 7:].copy(), west=X0 + 7 * CELL)
        return _write_vrt(tmp_path / "dem.vrt", [("west.tif", 0), ("east.tif", 7)])

    def test_window_inside_holds_the_cells_of_the_bounds_and_one_more(self, raster):
        """From the centre of cell (2, 3) to the centre of cell (3, 9)."""
        (x0, y1), (x1, y0) = _centre(2, 3), _centre(3, 9)

        window = _read(raster, (x0, y0, x1, y1))

        assert np.array_equal(window.data, GRID[1:5, 2:11])
        assert window.transform @ (0, 0) == (X0 + 2 * CELL, Y_TOP - CELL)
        assert window.nodata == NODATA

    def test_window_crossing_the_edge_is_filled_with_nodata(self, raster):
        """Around the south-east corner: 3 x 3 cells on the raster."""
        (x0, y1), (x1, y0) = _centre(4, 14), _centre(7, 17)

        window = _read(raster, (x0, y0, x1, y1))

        assert window.data.shape == (6, 6)
        assert np.array_equal(window.data, _on_grid(window))
        assert np.array_equal(window.data[:3, :3], GRID[3:, 13:])
        assert (window.data != NODATA).sum() == 9

    def test_window_off_the_raster_is_all_nodata(self, raster):
        x, y = _centre(-20, 40)

        window = _read(raster, (x, y, x + 2 * CELL, y + CELL))

        assert window.data.shape == (4, 5)
        assert np.all(window.data == NODATA)
        assert window.transform @ (0, 0) == (X0 + 39 * CELL, Y_TOP + 22 * CELL)

    def test_margin_widens_the_window(self, raster):
        x, y = _centre(2, 3)

        window = _read(raster, (x, y, x, y), margin_m=2 * CELL)

        assert window.data.shape == (7, 7)
        assert window.transform @ (0, 0) == (X0, Y_TOP + CELL)
        assert np.array_equal(window.data, _on_grid(window))

    def test_points_on_the_edges_of_the_bounds_lie_in_the_window(self, raster):
        """Bounds on cell edges: a point on the east or south edge is in the
        next cell, which the window holds too."""
        bounds = (X0 + 2 * CELL, Y_TOP - 5 * CELL, X0 + 6 * CELL, Y_TOP - CELL)
        xs = [bounds[0], bounds[2], bounds[0], bounds[2]]
        ys = [bounds[1], bounds[1], bounds[3], bounds[3]]

        window = _read(raster, bounds)

        rows, cols = rowcol(window.transform, xs, ys)
        assert np.all((rows >= 0) & (rows < window.data.shape[0]))
        assert np.all((cols >= 0) & (cols < window.data.shape[1]))
        grid_rows, grid_cols = rowcol(from_origin(X0, Y_TOP, CELL, CELL), xs, ys)
        assert np.array_equal(window.data[rows, cols], GRID[grid_rows, grid_cols])

    def test_raster_without_nodata_is_filled_with_zero(self, tmp_path):
        path = _write_tif(tmp_path / "slope.tif", GRID, nodata=None)
        x, y = _centre(0, 0)

        window = _read(path, (x, y, x, y))

        assert window.nodata is None
        assert np.array_equal(window.data[0], [0.0, 0.0, 0.0])
        assert np.array_equal(window.data[1:, 1:], GRID[:2, :2])
