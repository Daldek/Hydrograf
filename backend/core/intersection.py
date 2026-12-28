"""The land cover and the soils of a watershed, also where a geometry is not valid.

PostGIS refuses to intersect an invalid polygon („side location conflict”). The outline
of a watershed can become one when it is simplified (a hole leaves its shell), and so
can a polygon of the data. Each is repaired here; what still fails is an error, never a
watershed without data.
"""

import logging
from collections.abc import Mapping, Sequence
from typing import Any, Final

import shapely
from shapely.geometry import MultiPolygon, Polygon
from sqlalchemy import TextClause
from sqlalchemy.exc import InternalError as GeometryRefused
from sqlalchemy.orm import Session

from core.errors import CalculationError

logger = logging.getLogger(__name__)

# The geometry of a row, made valid; its table is ``t``
VALID_GEOM: Final = """
    CASE WHEN ST_IsValid(t.geom) THEN t.geom ELSE ST_CollectionExtract(
        ST_MakeValid(t.geom, 'method=structure keepcollapsed=false'), 3
    ) END AS geom
"""


def valid_outline(
    outline: Polygon | MultiPolygon, simplify_m: float | None = None
) -> Polygon | MultiPolygon:
    """Return the outline of a watershed, simplified on request, as valid polygons.

    Parameters
    ----------
    outline : Polygon or MultiPolygon
        The outline (EPSG:2180).
    simplify_m : float or None, optional
        The tolerance of the simplification [m]; None for none.
    """
    if simplify_m is not None:
        outline = outline.simplify(simplify_m)
    if outline.is_valid:
        return outline
    # A hole that left its shell is no land: ``structure`` subtracts it
    return shapely.make_valid(outline, method="structure", keep_collapsed=False)


def intersect(
    db: Session,
    query: TextClause,
    repairing: TextClause,
    options: Mapping[str, Any],
    failure: CalculationError,
) -> Sequence[Any]:
    """Return the rows of an intersection with a watershed.

    Parameters
    ----------
    db : Session
        Database session; a query that fails leaves its transaction as it was.
    query, repairing : TextClause
        The intersection with the rows as they are, and with each row made valid, which
        is run when the first is refused.
    options : Mapping[str, Any]
        The parameters of both.
    failure : CalculationError
        Raised when the geometries cannot be intersected even when repaired.

    Raises
    ------
    CalculationError
        ``failure``.
    sqlalchemy.exc.OperationalError
        The database had no time or is gone.
    """
    try:
        with db.begin_nested():
            return db.execute(query, options).fetchall()
    except GeometryRefused as error:
        logger.warning("An invalid geometry is repaired: %s", error.orig)
    try:
        with db.begin_nested():
            return db.execute(repairing, options).fetchall()
    except GeometryRefused as error:
        raise failure from error
