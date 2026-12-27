"""
Raster I/O utilities for reading and writing DEM files.

Supports ASCII GRID (.asc), VRT mosaics (.vrt), and GeoTIFF (.tif) formats.
All outputs use PL-1992 (EPSG:2180) CRS. ``read_raster`` reads a whole raster
(the preprocessing); ``read_window`` reads only a window of whole cells, such as
``cells_window`` around a query (the API).
"""

import logging
import math
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import Any

import numpy as np
import rasterio
from pyproj import CRS
from rasterio.transform import Affine
from rasterio.windows import Window, from_bounds

from core.height_systems import heights_crs, vertical_crs

logger = logging.getLogger(__name__)

# Tag of the rasters computed here: the id of their schema (Nogat DAT-6.4; the form is
# in scripts/README.md, "Files that are not JSON")
RASTER_TAGS = {"hydrograf_schema": "hydrograf-raster/1"}
# Rows and columns of the tiles of the GeoTIFFs that GeoTiffWriter writes
_TILE_CELLS = 256
# Where a DEM without a CRS can lie to be taken for PL-1992 (west, south, east, north):
# Poland and its surroundings [m]. PL-2000 and UTM have a coordinate above a million
_PL1992_EXTENT_M = (100_000.0, 50_000.0, 950_000.0, 950_000.0)
# How sure PROJ must be [%] that a CRS is EPSG:2180: 60 is the same system in the words
# of a .prj file (GDAL, ArcGIS) or of PROJ, 25 its name with other parameters
_CRS_CONFIDENCE = 50
# The unit of the heights, as rasters name it; a raster mostly names none
_METRES = frozenset({"", "m", "metre", "metres", "meter", "meters"})
# The heights a DEM can hold [m]: beyond them lies a cell without data that the raster
# does not declare, or a height in centimetres
_HEIGHTS_M = (-500.0, 9000.0)


def require_dem(path: Path) -> None:
    """Refuse a DEM that the pipeline would read as another terrain than it is.

    The pipeline takes the cells for squares of EPSG:2180 with heights in metres and
    writes its rasters so. Only the header of the raster is read.

    Parameters
    ----------
    path : Path
        The DEM (.asc, .vrt, .tif).

    Raises
    ------
    ValueError
        When it is in another horizontal CRS, or without a CRS outside the extent of
        PL-1992; when its coordinates are beyond those of PL-1992, whatever CRS it
        declares; when its cells are not square and north-up; or when its band
        declares another unit than the metre, a scale or an offset.
    """
    with rasterio.open(path) as src:
        # A mosaic declares the CRS it was told, over sheets of PL-2000 too
        if max(src.bounds.right, src.bounds.top) > 1_000_000:
            raise ValueError(
                f"{path} does not lie in EPSG:2180 (PL-1992): its corner is "
                f"({src.bounds.left:g}, {src.bounds.bottom:g})"
            )
        if src.crs is not None:
            crs = CRS.from_user_input(src.crs)
            horizontal = crs.sub_crs_list[0] if crs.is_compound else crs
            if horizontal.to_epsg(min_confidence=_CRS_CONFIDENCE) != 2180:
                raise ValueError(
                    f"{path} is in {horizontal.name}, the pipeline takes a DEM in "
                    "EPSG:2180 (PL-1992): reproject it first (gdalwarp -t_srs "
                    "EPSG:2180)"
                )
        else:
            west, south, east, north = _PL1992_EXTENT_M
            bounds = src.bounds
            if not (
                west <= bounds.left < bounds.right <= east
                and south <= bounds.bottom < bounds.top <= north
            ):
                raise ValueError(
                    f"{path} declares no CRS and does not lie in EPSG:2180 (PL-1992): "
                    f"its corner is ({bounds.left:g}, {bounds.bottom:g})"
                )
        t = src.transform
        if t.b or t.d or not math.isclose(t.a, -t.e, rel_tol=1e-6):
            raise ValueError(
                f"{path} has cells of {t.a:g} x {abs(t.e):g}: the pipeline takes "
                "square north-up cells"
            )
        unit = (src.units[0] or "").strip().lower()
        if unit not in _METRES or src.scales[0] != 1.0 or src.offsets[0] != 0.0:
            raise ValueError(
                f"{path} holds heights in {unit or 'metres'} with the scale "
                f"{src.scales[0]:g} and the offset {src.offsets[0]:g}: the pipeline "
                "takes metres as they are stored"
            )


def require_heights(path: Path, dem: np.ndarray, valid: np.ndarray) -> None:
    """Refuse a DEM whose cells with data hold no heights in metres.

    Parameters
    ----------
    path : Path
        The DEM, for the message.
    dem : np.ndarray
        Its cells.
    valid : np.ndarray
        The cells that differ from its nodata value (bool).

    Raises
    ------
    ValueError
        When a cell with data is NaN or lies outside ``_HEIGHTS_M``: the raster does
        not declare its nodata value, or its heights are not metres.
    """
    lowest = float(np.min(dem, where=valid, initial=np.inf))
    highest = float(np.max(dem, where=valid, initial=-np.inf))
    if lowest > highest:
        return  # no cell with data
    # NaN is within nothing
    if not (_HEIGHTS_M[0] <= lowest and highest <= _HEIGHTS_M[1]):
        raise ValueError(
            f"{path} has heights from {lowest:g} to {highest:g}: a cell without data "
            "whose value the raster does not declare as nodata, or no metres"
        )


class GeoTiffWriter:
    """A GeoTIFF in PL-1992 (EPSG:2180), LZW, written whole or strip by strip.

    The file is tiled (256 x 256 cells), so a windowed reader decodes only the
    tiles its window touches, not rows across the whole width. Strips of a
    multiple of 256 rows write every tile once. A strip that ends inside a row of
    tiles leaves them for the next strip to complete; a tile that GDAL's block
    cache cannot keep until then is written again at the end of the file, which
    grows (strips of 7 rows of a 2000 x 2000 raster with a cache of 1 MB: 19 times
    the size).

    Uses the original transform from the input raster if ``metadata`` has it, for a
    perfect alignment with the source DEM; else one from its corner and cell size.

    Parameters
    ----------
    output_path : Path
        Output GeoTIFF path.
    metadata : dict
        Grid metadata with transform (preferred) or xllcorner, yllcorner, cellsize.
    shape : tuple[int, ...]
        Rows and columns of the raster.
    nodata : float
        NoData value.
    dtype : str
        Data type of the file ('float32', 'float64', 'int32', 'int16', 'uint8';
        another name gives float32).
    heights : bool
        True for a raster of heights: it also names the system of the heights
        (``EPSG:2180+9651``) when the ``crs`` of ``metadata`` does.
    """

    def __init__(
        self,
        output_path: Path,
        metadata: dict[str, Any],
        shape: tuple[int, ...],
        nodata: float = -9999.0,
        dtype: str = "float32",
        heights: bool = False,
    ) -> None:
        import rasterio
        from rasterio.transform import from_bounds

        nrows, ncols = shape
        if "transform" in metadata:
            transform = metadata["transform"]
        else:
            # From the corner and the cell size (may be inexact)
            cellsize = metadata["cellsize"]
            xll = metadata["xllcorner"]
            yll = metadata["yllcorner"]
            transform = from_bounds(
                xll, yll, xll + ncols * cellsize, yll + nrows * cellsize, ncols, nrows
            )
        dtype_map = {
            "float32": (np.float32, rasterio.float32),
            "float64": (np.float64, rasterio.float64),
            "int32": (np.int32, rasterio.int32),
            "int16": (np.int16, rasterio.int16),
            "uint8": (np.uint8, rasterio.uint8),
        }
        self._np_dtype, rio_dtype = dtype_map.get(dtype, (np.float32, rasterio.float32))
        self._ncols = ncols
        self.path = output_path
        self._dataset = rasterio.open(
            output_path,
            "w",
            driver="GTiff",
            height=nrows,
            width=ncols,
            count=1,
            dtype=rio_dtype,
            crs=heights_crs(vertical_crs(metadata.get("crs")) if heights else None),
            transform=transform,
            nodata=nodata,
            compress="lzw",
            tiled=True,
            blockxsize=_TILE_CELLS,
            blockysize=_TILE_CELLS,
        )
        self._dataset.update_tags(**RASTER_TAGS)

    def write_rows(self, row_start: int, data: np.ndarray) -> None:
        """Write ``data`` (2-D) into the rows from ``row_start`` on.

        The data is cast to the type of the file, without a copy when it has it.
        """
        from rasterio.windows import Window

        self._dataset.write(
            data.astype(self._np_dtype, copy=False),
            1,
            window=Window(0, row_start, self._ncols, data.shape[0]),
        )

    def __enter__(self) -> "GeoTiffWriter":
        """Return the writer."""
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """Close the file, and log it when the writing did not fail."""
        self._dataset.close()
        if exc_type is None:
            size_kb = self.path.stat().st_size / 1024
            logger.info("Saved: %s (%.1f KB)", self.path, size_kb)


def save_raster_geotiff(
    data: np.ndarray,
    metadata: dict[str, Any],
    output_path: Path,
    nodata: float = -9999.0,
    dtype: str = "float32",
    heights: bool = False,
) -> None:
    """
    Save numpy array as GeoTIFF with PL-1992 (EPSG:2180) CRS (GeoTiffWriter).

    Uses the original transform from input raster if available to ensure
    perfect alignment with source DEM.

    Parameters
    ----------
    data : np.ndarray
        Raster data array
    metadata : dict
        Grid metadata with transform (preferred) or xllcorner, yllcorner, cellsize
    output_path : Path
        Output GeoTIFF path
    nodata : float
        NoData value
    dtype : str
        Output data type ('float32', 'float64', 'int32', 'int16', 'uint8')
    heights : bool
        True for a raster of heights, as in GeoTiffWriter
    """
    with GeoTiffWriter(
        output_path, metadata, data.shape, nodata=nodata, dtype=dtype, heights=heights
    ) as writer:
        writer.write_rows(0, data)


def read_raster(filepath: Path) -> tuple[np.ndarray, dict[str, Any]]:
    """
    Read raster file (ASC, VRT, or GeoTIFF) using rasterio.

    This is the preferred method as it handles all formats uniformly
    and works with VRT mosaics for multi-tile processing.

    Parameters
    ----------
    filepath : Path
        Path to raster file (.asc, .vrt, .tif)

    Returns
    -------
    tuple
        (data array, metadata dict with ncols, nrows, xllcorner,
        yllcorner, cellsize, nodata)

    Raises
    ------
    FileNotFoundError
        If file does not exist
    """
    import rasterio

    if not filepath.exists():
        raise FileNotFoundError(f"Raster file not found: {filepath}")

    logger.info(f"Reading raster: {filepath}")

    with rasterio.open(filepath) as src:
        data = src.read(1)

        # Build metadata compatible with ASCII grid format
        metadata = {
            "ncols": src.width,
            "nrows": src.height,
            "xllcorner": src.bounds.left,
            "yllcorner": src.bounds.bottom,
            "cellsize": abs(src.transform.a),  # Pixel width
            "nodata_value": src.nodata if src.nodata is not None else -9999.0,
            # Additional info
            "crs": str(src.crs),
            "bounds": src.bounds,
            "transform": src.transform,
        }

    # NaN equals nothing, itself included: a cell without data has a number here
    if np.issubdtype(data.dtype, np.floating) and np.isnan(np.min(data)):
        if math.isnan(metadata["nodata_value"]):
            metadata["nodata_value"] = -9999.0
        np.nan_to_num(
            data,
            copy=False,
            nan=metadata["nodata_value"],
            posinf=np.inf,
            neginf=-np.inf,
        )

    logger.info(f"Read raster: {metadata['nrows']}x{metadata['ncols']} cells")
    logger.info(f"Origin: ({metadata['xllcorner']:.1f}, {metadata['yllcorner']:.1f})")
    logger.info(f"Cell size: {metadata['cellsize']} m")
    logger.info(f"Total cells: {metadata['nrows'] * metadata['ncols']:,}")

    return data, metadata


@dataclass(frozen=True, eq=False)
class RasterWindow:
    """Cells of the first band of a raster in a window, with their grid.

    Attributes
    ----------
    data : np.ndarray
        Values of the window in the dtype of the raster; the cells beyond the
        raster hold ``nodata`` (0 for a raster without one)
    transform : Affine
        Transform of ``data``: ``transform @ (col, row)`` is the upper left
        corner of the cell ``data[row, col]``
    nodata : float | None
        Nodata value of the raster
    """

    data: np.ndarray
    transform: Affine
    nodata: float | None


def cells_window(
    transform: Affine,
    bounds: tuple[float, float, float, float],
    margin_m: float = 0.0,
) -> Window:
    """Window of the whole cells of a grid around a bounding box.

    The window holds the whole cells covering ``bounds`` widened by
    ``margin_m``, plus one cell on every side, so a point on the edge of
    ``bounds`` lies inside it whatever the rounding. It may reach beyond the
    raster.

    Parameters
    ----------
    transform : Affine
        Transform of the raster
    bounds : tuple[float, float, float, float]
        (minx, miny, maxx, maxy) in the CRS of the raster
    margin_m : float
        Margin around ``bounds`` in the units of the CRS (metres in EPSG:2180)

    Returns
    -------
    Window
        Rows and columns of the raster; negative or past its size beyond it
    """
    minx, miny, maxx, maxy = bounds
    span = from_bounds(
        minx - margin_m,
        miny - margin_m,
        maxx + margin_m,
        maxy + margin_m,
        transform=transform,
    )
    row0 = math.floor(span.row_off) - 1
    col0 = math.floor(span.col_off) - 1
    row1 = math.ceil(span.row_off + span.height) + 1
    col1 = math.ceil(span.col_off + span.width) + 1
    return Window(col0, row0, col1 - col0, row1 - row0)


def read_window(src: rasterio.DatasetReader, window: Window) -> RasterWindow:
    """Read the first band of an open raster in a window of whole cells.

    Only the part of the raster in the window is read (of a VRT mosaic, only
    the tiles it touches). The window may reach beyond the raster: those cells
    are filled with the nodata value. The whole window is allocated, so the
    caller keeps it small.

    Parameters
    ----------
    src : rasterio.DatasetReader
        Open raster
    window : Window
        Whole rows and columns of the raster, e.g. from ``cells_window``

    Returns
    -------
    RasterWindow
        The values of the window, its transform and the nodata of the raster
    """
    row0, col0 = int(window.row_off), int(window.col_off)
    height, width = int(window.height), int(window.width)
    fill = src.nodata if src.nodata is not None else 0
    data = np.full((height, width), fill, dtype=src.dtypes[0])
    # The rows and columns of the window on the raster, read in place
    top, bottom = max(row0, 0), min(row0 + height, src.height)
    left, right = max(col0, 0), min(col0 + width, src.width)
    if top < bottom and left < right:
        part = data[top - row0 : bottom - row0, left - col0 : right - col0]
        src.read(1, window=Window(left, top, right - left, bottom - top), out=part)
    return RasterWindow(
        data=data, transform=src.window_transform(window), nodata=src.nodata
    )


def downsample_raster(input_path: Path, output_path: Path, target_res_m: float) -> Path:
    """
    Downsample raster to target resolution using GDAL (bilinear).

    Used to reduce memory for pyflwdir on large rasters.
    Returns output_path.
    """
    import subprocess

    logger.info(f"Downsampling {input_path.name}: target {target_res_m}m resolution")

    cmd = [
        "gdalwarp",
        "-tr",
        str(target_res_m),
        str(target_res_m),
        "-r",
        "bilinear",
        "-of",
        "GTiff",
        "-co",
        "COMPRESS=DEFLATE",
        "-overwrite",
        str(input_path),
        str(output_path),
    ]

    subprocess.run(cmd, capture_output=True, text=True, check=True)

    logger.info(f"Downsampled to: {output_path}")
    return output_path


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def read_ascii_grid(filepath: Path) -> tuple[np.ndarray, dict[str, Any]]:
    """
    Read ARC/INFO ASCII GRID file.

    Supports both corner (xllcorner/yllcorner) and center (xllcenter/yllcenter)
    coordinate formats. Center coordinates are converted to corner.

    Note: For VRT mosaics or GeoTIFF files, use read_raster() instead.

    Parameters
    ----------
    filepath : Path
        Path to .asc file

    Returns
    -------
    tuple
        (data array, metadata dict with ncols, nrows, xllcorner,
        yllcorner, cellsize, nodata)

    Raises
    ------
    FileNotFoundError
        If file does not exist
    ValueError
        If file format is invalid
    """
    if not filepath.exists():
        raise FileNotFoundError(f"DEM file not found: {filepath}")

    metadata: dict[str, float] = {}
    header_lines = 0

    with open(filepath) as f:
        # The header ends where the first row of numbers begins: NODATA_value may lack
        for line in f:
            key, *values = line.split() or [""]
            if _is_number(key):
                break
            header_lines += 1
            key = key.lower()
            if key in ("ncols", "nrows"):
                metadata[key] = int(values[0])
            elif key in (
                "xllcorner",
                "yllcorner",
                "xllcenter",
                "yllcenter",
                "cellsize",
                "nodata_value",
            ):
                metadata[key] = float(values[0])

    # Handle center vs corner coordinates
    # If center is provided, convert to corner
    if "xllcenter" in metadata and "xllcorner" not in metadata:
        metadata["xllcorner"] = metadata["xllcenter"] - metadata.get("cellsize", 0) / 2
        logger.info("Converted xllcenter to xllcorner")
    if "yllcenter" in metadata and "yllcorner" not in metadata:
        metadata["yllcorner"] = metadata["yllcenter"] - metadata.get("cellsize", 0) / 2
        logger.info("Converted yllcenter to yllcorner")

    # Validate required fields
    required = ["ncols", "nrows", "xllcorner", "yllcorner", "cellsize"]
    for field in required:
        if field not in metadata:
            raise ValueError(f"Missing required header field: {field}")

    # Set default nodata if not present
    if "nodata_value" not in metadata:
        metadata["nodata_value"] = -9999.0

    # Read data
    data = np.loadtxt(filepath, skiprows=header_lines, ndmin=2)

    if data.shape != (metadata["nrows"], metadata["ncols"]):
        raise ValueError(
            f"Data shape {data.shape} doesn't match header "
            f"({metadata['nrows']}, {metadata['ncols']})"
        )

    logger.info(f"Read DEM: {metadata['nrows']}x{metadata['ncols']} cells")
    logger.info(f"Origin: ({metadata['xllcorner']:.1f}, {metadata['yllcorner']:.1f})")
    logger.info(f"Cell size: {metadata['cellsize']} m")

    return data, metadata
