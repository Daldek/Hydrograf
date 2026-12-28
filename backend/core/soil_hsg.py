"""Soil hydrological group (HSG) queries."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from core.errors import CalculationError
from core.intersection import VALID_GEOM, intersect

logger = logging.getLogger(__name__)


def get_hsg_for_boundary(boundary_wkb_hex: str, db: Session) -> dict[str, Any] | None:
    """Get HSG statistics for a watershed boundary.

    Parameters
    ----------
    boundary_wkb_hex : str
        Watershed boundary as WKB hex string (EPSG:2180).
    db : Session
        Database session.

    Returns
    -------
    dict or None
        Categories and dominant_group, or None if no data.

    Raises
    ------
    CalculationError
        ``soils_failed``: a geometry that PostGIS cannot intersect, even repaired.
    """
    sql = """
        WITH watershed AS (
            SELECT ST_SetSRID(
                ST_GeomFromWKB(decode(:boundary_wkb, 'hex')),
                2180
            ) AS geom
        ),
        intersections AS (
            SELECT
                sh.hsg_group,
                ST_Area(ST_Intersection(sh.geom, w.geom)) AS intersection_area_m2
            FROM {soils} sh
            CROSS JOIN watershed w
            WHERE ST_Intersects(sh.geom, w.geom)
        ),
        grouped AS (
            SELECT
                hsg_group,
                SUM(intersection_area_m2) AS total_area_m2
            FROM intersections
            GROUP BY hsg_group
        )
        SELECT
            hsg_group,
            total_area_m2,
            total_area_m2 / NULLIF(SUM(total_area_m2) OVER (), 0) * 100 AS area_percent
        FROM grouped
        ORDER BY total_area_m2 DESC
    """
    repaired = f"""(
        SELECT t.hsg_group, {VALID_GEOM}
        FROM soil_hsg t JOIN watershed ON t.geom && watershed.geom
    )"""

    result = intersect(
        db,
        text(sql.format(soils="soil_hsg")),
        text(sql.format(soils=repaired)),
        {"boundary_wkb": boundary_wkb_hex},
        CalculationError("soils_failed", reason="soils_failed"),
    )

    if not result:
        return None

    categories = []
    for row in result:
        categories.append(
            {
                "group": row.hsg_group,
                "area_m2": float(row.total_area_m2),
                "area_percent": float(row.area_percent),
            }
        )

    return {
        "categories": categories,
        "dominant_group": categories[0]["group"],
    }
