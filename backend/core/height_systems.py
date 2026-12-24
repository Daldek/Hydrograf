"""
The system of the heights: its key and the two parts of a raster's CRS (DAT-5.2).

A height is given with ``vertical_crs``, a key of Nogat's table of height systems. A
raster of heights may hold both systems in the file, as one compound CRS
(``EPSG:2180+9651``), which has no EPSG code of its own: what compares or writes the
horizontal system takes ``horizontal_crs`` of it.
"""

import re
from typing import TYPE_CHECKING, Any, Final

from pyproj import CRS

if TYPE_CHECKING:
    from rasterio.crs import CRS as RasterCRS

# PL-EVRF2007-NH, the system of every NMT Hydrograf downloads or takes from a set
NMT_VERTICAL_CRS: Final = "EPSG:9651"

# The end of a segment of the Kartograf store, nmt/pl_1992_5m_evrf2007, by its key
_SEGMENTS: Final = {"evrf2007": NMT_VERTICAL_CRS, "kron86": "EPSG:9650"}
_SEGMENT_END = re.compile(r"_\d+(?:\.\d+)?m_([a-z0-9]+)$")


def horizontal_crs(crs: "RasterCRS") -> "RasterCRS":
    """Return the horizontal part of a raster's CRS, ``crs`` itself without another."""
    from rasterio.crs import CRS as RasterCRS

    if crs.to_epsg() is not None:
        return crs
    system = CRS.from_user_input(crs)
    if not system.is_compound:
        return crs
    part = system.sub_crs_list[0]
    code = part.to_epsg()
    return RasterCRS.from_epsg(code) if code else RasterCRS.from_wkt(part.to_wkt())


def vertical_crs(crs: Any) -> str | None:
    """Return the key of the heights of a compound CRS, None for any other."""
    if crs is None:
        return None
    system = CRS.from_user_input(crs)
    if not system.is_compound:
        return None
    code = system.sub_crs_list[1].to_epsg()
    return f"EPSG:{code}" if code else None


def segment_vertical_crs(segment: str | None) -> str | None:
    """Return the key of the heights of a segment of the Kartograf store, if known."""
    match = _SEGMENT_END.search(segment or "")
    return _SEGMENTS.get(match[1]) if match else None
