"""
Land cover of a watershed and its curve number (CN) for the SCS-CN method.

The CN of a watershed is the area-weighted mean of the CN of its hydrologic
soil-cover complexes (USDA-NRCS NEH 630, chapters 9 and 10; ADR-075): the pieces where
a land cover row of ``land_cover`` lies on a soil group of ``soil_hsg``, intersected in
PostGIS. The CN of a complex is the one of Hydrolog's table of the BDOT10k classes for
its soil group (``core/cn_tables.py``, ADR-097).
"""

import logging
from collections.abc import Iterable
from pathlib import Path
from typing import Any, Final, NamedTuple

from hydrolog import calculate_weighted_cn
from shapely.geometry import MultiPolygon, Polygon
from sqlalchemy import text
from sqlalchemy.orm import Session

from core.cn_tables import BDOT10K_CLASS, HSG_GROUPS, complex_cn
from core.errors import CalculationError, NoDataError
from core.intersection import VALID_GEOM, intersect, valid_outline

logger = logging.getLogger(__name__)

# Valid land cover categories (from database constraint)
VALID_CATEGORIES = frozenset(
    [
        "las",
        "łąka",
        "grunt_orny",
        "zabudowa_mieszkaniowa",
        "zabudowa_przemysłowa",
        "droga",
        "woda",
        "inny",
    ]
)

# The land cover of Lutz's estimation of Nash's n and K (KZGW 2017, eq. 6.17): W is the
# share of forest, U the share of urbanised land ("udział terenów zurbanizowanych";
# Lutz 1984: "Bebauungsanteil"). Urbanised land is the built-up and the transport land
# (BDOT10k PTZB, and PTKM with PTPL as `droga`), as the land register counts it (its
# "grunty zabudowane i zurbanizowane" include roads and railways: Dz.U. 2021 poz. 1390,
# § 9 ust. 3) and as KZGW names the impervious surfaces of an urbanised catchment
# (roads, pavements, car parks and buildings); `inny` (unused land, undeveloped land,
# dumps) is not.
FOREST_CATEGORIES: Final = frozenset({"las"})
URBAN_CATEGORIES: Final = frozenset(
    {"zabudowa_mieszkaniowa", "zabudowa_przemysłowa", "droga"}
)


class ComplexRow(NamedTuple):
    """A row of ``summarize_complexes``: a land cover, or its part on a soil group.

    ``hsg_group`` None is the whole area of the land cover of that category, source and
    imperviousness in the watershed. ``hsg_assumed`` tells whether the soil group was
    taken from the nearest soil with data (or given by the operator): None when the
    database does not record it.
    """

    category: str
    bdot_class: str | None
    imperviousness: float | None
    hsg_group: str | None
    hsg_assumed: bool | None
    area_m2: float


# The land cover of a watershed, once whole (hsg_group NULL) and once in its pieces on
# each soil group. The watershed and the soil polygons clipped to it are subdivided
# first, so each land cover polygon is cut by pieces of at most 256 vertices instead
# of the whole boundary (the 500 km² of the Wełna: 7.7 s instead of 10.1 s), and the
# pieces come from the index of land_cover.
_COMPLEXES = """
    WITH watershed AS (
        SELECT ST_SetSRID(ST_GeomFromWKB(decode(:boundary_wkb, 'hex')), 2180) AS geom
    ),
    watershed_parts AS (
        SELECT ST_Subdivide(geom, 256) AS geom FROM watershed
    ),
    soils AS (
        SELECT
            sh.hsg_group,
            sh.assumed,
            ST_Subdivide(
                ST_CollectionExtract(ST_Intersection(sh.geom, w.geom), 3), 256
            ) AS geom
        FROM {soils} sh
        CROSS JOIN watershed w
        WHERE ST_Intersects(sh.geom, w.geom)
    )
    SELECT
        lc.category,
        lc.bdot_class,
        lc.imperviousness,
        NULL::varchar AS hsg_group,
        NULL::boolean AS hsg_assumed,
        SUM(ST_Area(ST_Intersection(lc.geom, w.geom))) AS area_m2
    FROM watershed_parts w
    JOIN {land_cover} lc ON ST_Intersects(lc.geom, w.geom)
    GROUP BY lc.category, lc.bdot_class, lc.imperviousness
    UNION ALL
    SELECT
        lc.category,
        lc.bdot_class,
        lc.imperviousness,
        s.hsg_group,
        s.assumed AS hsg_assumed,
        SUM(ST_Area(ST_Intersection(lc.geom, s.geom))) AS area_m2
    FROM soils s
    JOIN {land_cover} lc ON ST_Intersects(lc.geom, s.geom)
    GROUP BY lc.category, lc.bdot_class, lc.imperviousness, s.hsg_group, s.assumed
"""
_COMPLEXES_SQL = text(_COMPLEXES.format(land_cover="land_cover", soils="soil_hsg"))
# The same with every polygon of the data made valid first
_REPAIRING_SQL = text(
    _COMPLEXES.format(
        land_cover=f"""(
            SELECT t.category, t.bdot_class, t.imperviousness, {VALID_GEOM}
            FROM land_cover t JOIN watershed ON t.geom && watershed.geom
        )""",
        soils=f"""(
            SELECT t.hsg_group, t.assumed, {VALID_GEOM}
            FROM soil_hsg t JOIN watershed ON t.geom && watershed.geom
        )""",
    )
)


def get_land_cover_for_boundary(
    boundary: Polygon | MultiPolygon,
    db: Session,
) -> dict[str, Any] | None:
    """
    Land cover of a watershed with the CN of its soil-cover complexes.

    Parameters
    ----------
    boundary : Polygon | MultiPolygon
        Watershed boundary in EPSG:2180.
    db : Session
        Database session.

    Returns
    -------
    dict | None
        ``summarize_complexes`` of the land cover in the boundary: ``categories``,
        ``total_area_m2``, ``weighted_cn``, ``weighted_imperviousness``,
        ``forest_percent``, ``urban_percent``, ``hsg_assumed_percent`` and
        ``complexes``, with ``covered_percent`` (``with_coverage``); None for a
        watershed without land cover.

    Raises
    ------
    CalculationError
        ``land_cover_failed``: a geometry that PostGIS cannot intersect, even repaired.
    sqlalchemy.exc.OperationalError
        The database had no time or is gone: a watershed without its land cover would
        look like one of an area without data.
    """
    boundary = valid_outline(boundary)
    rows = intersect(
        db,
        _COMPLEXES_SQL,
        _REPAIRING_SQL,
        {"boundary_wkb": boundary.wkb_hex},
        CalculationError("land_cover_failed", reason="land_cover_failed"),
    )
    return with_coverage(summarize_complexes(rows), boundary.area)


def with_coverage(
    land_cover: dict[str, Any] | None, area_m2: float
) -> dict[str, Any] | None:
    """Add to the land cover of a watershed the share of its area that it covers.

    The CN and the shares of the land cover are those of the part that has one: BDOT10k
    ends at the border of Poland and at the counties that were loaded.

    Parameters
    ----------
    land_cover : dict or None
        ``summarize_complexes`` of the watershed.
    area_m2 : float
        Area of the watershed [m2], > 0.

    Returns
    -------
    dict or None
        The same with ``covered_percent`` [%], to 0.1 and at most 100.
    """
    if land_cover is not None:
        share = land_cover["total_area_m2"] / area_m2 * 100
        land_cover["covered_percent"] = min(round(share, 1), 100.0)
    return land_cover


def summarize_complexes(rows: Iterable[Any]) -> dict[str, Any] | None:
    """
    Summarize the land cover of a watershed and its weighted CN from its pieces.

    Each row has the fields of ``ComplexRow``. The CN of the watershed and of each
    category is the area-weighted mean of the CN of the complexes (NEH 630, chapter 10,
    the weighted CN; Hydrolog's ``calculate_weighted_cn``).

    Nothing is assumed for what is not known (ADR-097). A gap of the soil data has the
    nearest soil group in ``soil_hsg`` already, marked as assumed; a sliver of the land
    cover outside ``soil_hsg`` takes the soil groups of the land cover of the watershed
    that lies on it, in their shares, and counts as assumed too. Without any soil group
    there is no CN, and neither for a land cover whose source is no class of BDOT10k.

    Parameters
    ----------
    rows : Iterable
        Rows of the land cover query, or of ``core.cn_calculator``.

    Returns
    -------
    dict | None
        - categories: one entry per category, largest first: ``category``,
          ``area_m2``, ``area_percent`` and ``cn_value`` (its weighted CN, to 0.1; None
          when it cannot be determined)
        - total_area_m2: area of the land cover [m2]
        - weighted_cn: CN of the watershed for AMC II, to 0.1; None when that of a
          part cannot be determined
        - weighted_imperviousness: area-weighted imperviousness (0-1), to 0.001
        - forest_percent, urban_percent: Lutz's W and U [%] (``FOREST_CATEGORIES``,
          ``URBAN_CATEGORIES``), to 0.1
        - hsg_assumed_percent: share of the land cover whose soil group was assumed [%],
          to 0.1; None without soil groups and where the database does not record it
        - complexes: the soil-cover complexes of the watershed as (CN, area [m2]),
          one pair per CN, by ascending CN; their weighted mean is ``weighted_cn``;
          empty without it

        None when the land cover has no area.
    """
    totals: dict[tuple[str, str | None, float | None], float] = {}
    parts: dict[tuple[str, str | None, float | None], dict[str, float]] = {}
    assumed_parts: dict[tuple[str, str | None, float | None], float] = {}
    assumed_recorded = True
    for row in rows:
        key = (row.category, row.bdot_class, row.imperviousness)
        area_m2 = float(row.area_m2 or 0.0)
        if row.hsg_group is None:
            totals[key] = totals.get(key, 0.0) + area_m2
        elif area_m2 > 0:
            groups = parts.setdefault(key, {})
            groups[row.hsg_group] = groups.get(row.hsg_group, 0.0) + area_m2
            if row.hsg_assumed is None:
                assumed_recorded = False
            elif row.hsg_assumed:
                assumed_parts[key] = assumed_parts.get(key, 0.0) + area_m2

    totals = {key: area for key, area in totals.items() if area > 0}
    total_area = sum(totals.values())
    if total_area <= 0:
        return None

    unknown = sorted({str(key[1]) for key in totals if key[1] not in BDOT10K_CLASS})
    if unknown:
        logger.error(
            "Land cover sources that are no class of BDOT10k, so without a CN: %s; "
            "import the land cover again (bootstrap step 4)",
            ", ".join(unknown),
        )

    on_soil = {
        group: sum(groups.get(group, 0.0) for groups in parts.values())
        for group in HSG_GROUPS
    }
    known_area = sum(on_soil.values())
    soil_shares = {g: a / known_area for g, a in on_soil.items() if a > 0}

    category_area: dict[str, float] = {}
    pairs: dict[str, list[tuple[int, float]]] = {}
    without_cn: set[str] = set()
    assumed_area = 0.0
    for key, area in totals.items():
        category, bdot_class, _ = key
        category_area[category] = category_area.get(category, 0.0) + area
        groups = dict(parts.get(key, {}))
        known = sum(groups.values())
        assumed = assumed_parts.get(key, 0.0)
        if known > area:
            # Overlapping soil polygons: the pieces cannot exceed the land cover
            groups = {g: a * area / known for g, a in groups.items()}
            assumed *= area / known
            known = area
        missing = area - known
        assumed_area += assumed + missing
        for group, share in soil_shares.items():
            groups[group] = groups.get(group, 0.0) + missing * share
        cat_pairs = pairs.setdefault(category, [])
        for group, group_area in groups.items():
            cn = complex_cn(bdot_class, group)
            if cn is not None and group_area > 0:
                cat_pairs.append((cn, group_area))
        if not groups or bdot_class not in BDOT10K_CLASS:
            without_cn.add(category)

    categories = [
        {
            "category": category,
            "area_m2": round(area, 1),
            "area_percent": round(area / total_area * 100, 1),
            "cn_value": (
                None
                if category in without_cn
                else round(calculate_weighted_cn(pairs[category]), 1)
            ),
        }
        for category, area in sorted(
            category_area.items(), key=lambda item: (-item[1], item[0])
        )
    ]
    all_pairs = (
        []
        if without_cn
        else [pair for cat_pairs in pairs.values() for pair in cat_pairs]
    )
    area_by_cn: dict[int, float] = {}
    for cn, area in all_pairs:
        area_by_cn[cn] = area_by_cn.get(cn, 0.0) + area
    imperviousness = (
        sum((key[2] or 0.0) * area for key, area in totals.items()) / total_area
    )

    return {
        "categories": categories,
        "total_area_m2": round(total_area, 1),
        "weighted_cn": round(calculate_weighted_cn(all_pairs), 1)
        if all_pairs
        else None,
        "weighted_imperviousness": round(imperviousness, 3),
        "forest_percent": _share_percent(category_area, FOREST_CATEGORIES, total_area),
        "urban_percent": _share_percent(category_area, URBAN_CATEGORIES, total_area),
        "hsg_assumed_percent": (
            round(assumed_area / total_area * 100, 1)
            if soil_shares and assumed_recorded
            else None
        ),
        "complexes": sorted(area_by_cn.items()),
    }


def _share_percent(
    category_area: dict[str, float], categories: frozenset[str], total_area_m2: float
) -> float:
    """Return the share of the categories in the land cover of a watershed.

    Parameters
    ----------
    category_area : dict[str, float]
        Area of each category [m2].
    categories : frozenset[str]
        The categories counted.
    total_area_m2 : float
        Area of all the land cover [m2], > 0.

    Returns
    -------
    float
        The share [%], rounded to 0.1 like the shares of the categories.
    """
    area_m2 = sum(area for cat, area in category_area.items() if cat in categories)
    return round(area_m2 / total_area_m2 * 100, 1)


def determine_cn(
    boundary: Polygon | MultiPolygon,
    db: Session,
    config_cn: float | None = None,
    use_kartograf: bool = True,
    cache_dir: Path | None = None,
    teryt: str | None = None,
) -> tuple[float, str, dict[str, Any] | None]:
    """
    Okresl wartosc CN wedlug hierarchii zrodel.

    Hierarchia:
    1. Jawnie podana wartosc w konfiguracji (config_cn)
    2. Z tabel land_cover i soil_hsg w bazie danych (``get_land_cover_for_boundary``)
    3. Z Kartografa ta sama regula (``core.cn_calculator``) - jesli use_kartograf=True

    Bez danych nie ma wartosci domyslnej (ADR-097).

    Parameters
    ----------
    boundary : Polygon | MultiPolygon
        Granica zlewni w EPSG:2180
    db : Session
        Sesja bazy danych
    config_cn : float, optional
        Wartosc CN z konfiguracji (najwyzszy priorytet)
    use_kartograf : bool, optional
        Czy uzywac Kartografa, domyslnie True
    cache_dir : Path, optional
        Katalog cache pobranych danych (wymagany dla Kartografa): jego magazyn to
        ``<cache_dir>/kartograf`` (ADR-061)
    teryt : str, optional
        Kod TERYT powiatu dla Kartografa (4 cyfry); bez niego powiaty granicy

    Returns
    -------
    Tuple[float, str, Optional[Dict[str, Any]]]
        (cn_value, source, details)
        - cn_value: wartosc CN (0-100, wartosci wazone zaokraglone do 0.1)
        - source: zrodlo ('config', 'database_land_cover', 'kartograf_hsg')
        - details: udzialy kategorii pokrycia (``stats``) i udzial pokrycia z przyjeta
          grupa gleby (``hsg_assumed_percent``); None dla CN z konfiguracji

    Raises
    ------
    NoDataError
        ``cn_not_determined``: brak pokrycia terenu albo grup glebowych.

    Examples
    --------
    >>> cn, source, details = determine_cn(boundary, db, config_cn=80)
    >>> print(f"CN={cn} (zrodlo: {source})")
    CN=80 (zrodlo: config)
    """
    # 1. Jawnie podana wartosc
    if config_cn is not None:
        logger.info(f"CN z konfiguracji: {config_cn}")
        return (config_cn, "config", None)

    # 2. Z tabel land_cover i soil_hsg w DB
    source = "database_land_cover"
    try:
        land_cover = get_land_cover_for_boundary(boundary, db)
    except CalculationError as error:
        logger.warning("CN from the database: %s", error)
        land_cover = None

    # 3. Z Kartografa
    if (
        (land_cover is None or land_cover["weighted_cn"] is None)
        and use_kartograf
        and cache_dir
    ):
        from core.cn_calculator import land_cover_from_kartograf

        source = "kartograf_hsg"
        land_cover = land_cover_from_kartograf(boundary, cache_dir, teryt=teryt)

    if land_cover is None or land_cover["weighted_cn"] is None:
        raise NoDataError("cn_not_determined", reason="cn_not_determined")
    logger.info("CN (%s): %s", source, land_cover["weighted_cn"])
    return (
        land_cover["weighted_cn"],
        source,
        {
            "stats": {
                c["category"]: c["area_percent"] for c in land_cover["categories"]
            },
            "hsg_assumed_percent": land_cover["hsg_assumed_percent"],
            "covered_percent": land_cover["covered_percent"],
        },
    )
