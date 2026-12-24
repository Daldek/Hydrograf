"""
The command ``terrain profile`` (ADR-091).

Extracts elevation profile along a GeoJSON LineString
by sampling the DEM raster file via rasterio.
"""

import logging
import math

import rasterio
from pyproj import Transformer
from shapely.geometry import LineString
from sqlalchemy.orm import Session

from api.envelope import Outcome
from core.attribution import ELEVATION, instance_lines
from core.config import get_settings
from core.data_sources import instance_vertical_crs
from core.errors import (
    HydrografError,
    InternalError,
    InvalidRequestError,
    NoDataError,
    StoreUnavailableError,
)
from models.schemas import (
    TerrainProfileRequest,
    TerrainProfileResponse,
)

logger = logging.getLogger(__name__)

# Reusable CRS transformer (WGS84 lon,lat -> PL-1992 x,y)
_transformer_4326_to_2180 = Transformer.from_crs(
    "EPSG:4326", "EPSG:2180", always_xy=True
)


def terrain_profile(request: TerrainProfileRequest, db: Session) -> Outcome:
    """
    Extract terrain elevation profile along a line: ``terrain profile``.

    Samples N equally spaced points along the input LineString and
    reads elevation values directly from the DEM raster file. A sample where
    the DEM has no data is a gap: ``dem_gaps`` marks it and ``elevations_m``
    holds null there (Nogat DAT-6.3).

    Parameters
    ----------
    request : TerrainProfileRequest
        GeoJSON LineString geometry and number of samples
    db : Session
        Database session (unused: the profile reads the rasters).

    Returns
    -------
    Outcome
        ``TerrainProfileResponse``: distances, elevations and gaps along the
        profile; ``Cache-Control: public, max-age=3600``.

    Raises
    ------
    InvalidRequestError
        ``validation_error`` (400) for a geometry other than a LineString of at
        least two points
    NoDataError
        ``no_data`` (404, ``no_elevation_data``) when the DEM has no data at any
        sample of the line
    StoreUnavailableError
        ``store_unavailable`` (503) when there is no DEM raster
    InternalError
        ``internal_error`` (500) on an unexpected failure
    """
    try:
        geom = request.geometry
        if geom.get("type") != "LineString":
            raise InvalidRequestError(
                "profile_geometry_type",
                reason="invalid_geometry_type",
                geometry_type=geom.get("type"),
            )

        coords = geom.get("coordinates", [])
        if len(coords) < 2:
            raise InvalidRequestError(
                "profile_too_few_coordinates",
                reason="too_few_coordinates",
                coordinates=len(coords),
            )

        n_samples = request.n_samples

        # Transform GeoJSON coords (lon, lat) to PL-1992 (x, y)
        coords_2180 = [_transformer_4326_to_2180.transform(c[0], c[1]) for c in coords]
        line = LineString(coords_2180)
        total_length_m = line.length

        # Generate sample points along the line
        sample_points = []
        distances = []
        for i in range(n_samples):
            frac = i / max(n_samples - 1, 1)
            point = line.interpolate(frac, normalized=True)
            sample_points.append((point.x, point.y))
            distances.append(frac * total_length_m)

        # Read elevations from DEM file
        settings = get_settings()
        dem_path = settings.resolve_dem_path()

        if dem_path is None:
            logger.error("No DEM raster found in %s", settings.dem_dir)
            raise StoreUnavailableError("dem_unavailable", reason="dem_unavailable")

        elevations: list[float | None] = []
        dem_gaps: list[bool] = []
        with rasterio.open(dem_path) as dataset:
            for val in dataset.sample(sample_points):
                elev = float(val[0])
                gap = dataset.nodata is not None and math.isclose(
                    elev, float(dataset.nodata), rel_tol=1e-6
                )
                elevations.append(None if gap else elev)
                dem_gaps.append(gap)

        if not elevations or all(dem_gaps):
            raise NoDataError("no_elevation_data", reason="no_elevation_data")

        # G of the NMT of the elevations (DEV §20)
        lines = instance_lines(ELEVATION, settings.frontend_data_dir)

        return Outcome(
            TerrainProfileResponse(
                distances_m=distances,
                elevations_m=elevations,
                vertical_crs=instance_vertical_crs(settings.frontend_data_dir),
                dem_gaps=dem_gaps,
                total_length_m=total_length_m,
                attribution=list(lines.attribution),
                terms_notice=list(lines.terms_notice),
            ),
            cache_control="public, max-age=3600",
        )

    except HydrografError:
        raise
    except Exception as e:
        logger.error(f"Error extracting terrain profile: {e}", exc_info=True)
        raise InternalError("profile_failed", reason="profile_failed") from e
