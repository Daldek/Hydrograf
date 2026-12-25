"""The conventions of the providers' data that Hydrograf implements (Nogat CMP-1.8).

``TIER_B`` has one ``TierBSpec`` per family of files, or per rule, where Hydrograf
decides on a number. Its ``convention`` has four parts in a fixed order: ``Day`` (the
day of a value and its zone), ``Gaps`` (codes of missing values), ``Sums`` (sums, means
and conversions) and ``Order`` (which of two sources wins); ``none`` where a part does
not apply. ``DELEGATED`` has the computations left to a library (CMP-1.2).

The curve numbers, the hydrographs and the texture of a soil are formulas of Hydrolog
and Kartograf, declared there.

``python -m scripts.generate_formulas`` writes ``docs/FORMULAS.md`` from both, and
``tests/unit/test_cmp.py`` runs the control case of each spec
(``tests/fixtures/control/<name>/``). The program itself reads neither.
"""

from typing import Final

from scripts.nogat_formulas import Constant, Delegated, Source, TierBSpec

_DOCS: Final = "https://github.com/Daldek/Hydrograf/blob/main/docs"
_TESTS: Final = "tests/unit/test_cmp.py"
_CASES: Final = f"{_TESTS}::test_a_piece_of_a_provider_s_file_gives_the_expected_result"


def _convention(*, day: str, gaps: str, sums: str, order: str) -> str:
    """Return the four parts of a convention, in their fixed order."""
    return f"Day: {day}; Gaps: {gaps}; Sums: {sums}; Order: {order}"


def _decision(number: str, file: str, locator: str) -> Source:
    return Source(
        citation=f"Hydrograf, {number}",
        locator=locator,
        url=f"{_DOCS}/decisions/{file}.md",
    )


def _pipeline(locator: str) -> Source:
    return Source(
        citation="Hydrograf, the pipeline of the computations",
        locator=locator,
        url=f"{_DOCS}/COMPUTATION_PIPELINE.md",
    )


_COVER_ADR: Final = _decision(
    "ADR-074",
    "0074-land-cover-from-the-bdot10k-partition-and-its-attributes",
    "the categories of the layers and the complexes",
)
_SOIL_ADR: Final = _decision(
    "ADR-097", "0097-one-rule-of-soil-group-and-curve-number", "the soil groups"
)

TIER_B: Final[tuple[TierBSpec, ...]] = (
    # --- GUGiK: heights -----------------------------------------------------------
    TierBSpec(
        name="nmt_overlaps",
        function="utils.raster_utils.in_precedence",
        definition="The sheet that gives the height of a cell several sheets have",
        convention=_convention(
            day="the date of the flight in GUGiK's index, as Kartograf keeps it; a "
            "sheet without one counts as the oldest",
            gaps="a height of any sheet before a gap",
            sums="none",
            order="the newer flight, then the smaller cell (to 1 cm), then the later "
            "path; the sheets are returned with the one that wins last",
        ),
        source=_pipeline("1.1, the mosaic of the sheets"),
    ),
    TierBSpec(
        name="nmt_gaps",
        function="core.hydrology.fill_internal_nodata_holes",
        definition="Heights of the small holes of the terrain model [m]",
        convention=_convention(
            day="none",
            gaps="-9999; a gap with 5 or more of its 8 neighbours known is filled, in "
            "at most 3 passes, any other stays a gap",
            sums="the plain mean of the known neighbours before the pass, not rounded",
            order="a height of the file before a filled one",
        ),
        source=_pipeline("1.2, the holes of the terrain model"),
        constants=(
            Constant(
                name="missing_height",
                value=-9999.0,
                unit="m",
                source=_pipeline("1.2, the holes of the terrain model"),
            ),
        ),
    ),
    TierBSpec(
        name="slopes_m_per_km",
        function="core.watershed_service.build_morph_dict_from_graph",
        definition="Relief of a watershed over the root of its area and over its "
        "perimeter [m/km]; core.network_delineation._element_watershed gives them by "
        "the same rule to a watershed closed at its point and to the elements of a "
        "network",
        convention=_convention(
            day="none",
            gaps="no height in the watershed gives no index",
            sums="metres over kilometres, the same number as per mille, to 4 decimal "
            "places; every other slope is in m/m",
            order="none",
        ),
        source=_pipeline("3.4, the indices of the relief"),
    ),
    # --- GUGiK: BDOT10k -----------------------------------------------------------
    TierBSpec(
        name="bdot10k_cover",
        function="scripts.import_landcover.prepare_records",
        definition="Land cover, its source and its imperviousness from BDOT10k",
        convention=_convention(
            day="none",
            gaps="a kind the table does not have gets the class of its layer, a layer "
            "it does not have the class inny",
            sums="the pieces of a polygon cover it exactly, so the areas sum to that "
            "of the PT layers; areas on the plane of EPSG:2180",
            order="an industrial complex (KUPG) before the cover under it, except "
            "water and industrial land; then a park, a sports ground or an airfield "
            "(KUKO, KUSK) before grass alone; of two complexes the earlier one",
        ),
        source=_COVER_ADR,
    ),
    TierBSpec(
        name="cover_shares",
        function="core.land_cover.summarize_complexes",
        definition="Shares of the land covers of a watershed and of assumed soil [%]",
        convention=_convention(
            day="none",
            gaps="land without a soil group takes the groups of the rest of the "
            "watershed in their shares and counts as assumed",
            sums="area over the area of all the land cover, times 100, to 0.1; the "
            "imperviousness is the mean weighted by the area, to 0.001",
            order="none",
        ),
        source=_SOIL_ADR,
    ),
    TierBSpec(
        name="package_dates",
        function="scripts.write_instance_info.bdot10k_dates",
        definition="Year a package of BDOT10k was made and day it was downloaded",
        convention=_convention(
            day="the day of the download in UTC, a time without a zone read as UTC",
            gaps="a package without metadata counts the day of its file",
            sums="none",
            order="the year of the edition, then of Last-Modified, then of the newest "
            "last_change of the tables",
        ),
        source=_decision(
            "ADR-085",
            "0085-gugik-and-soilgrids-lines-own-files-and-logs",
            "the years in the line of GUGiK",
        ),
    ),
    TierBSpec(
        name="outline_area",
        function="core.boundary.boundary_area_km2",
        definition="Area of an outline [km2]",
        convention=_convention(
            day="none",
            gaps="none",
            sums="on the plane of EPSG:2180, without a correction for its scale "
            "(0.9993 on the meridian 19 E); m2 over 1 000 000",
            order="none",
        ),
        source=_pipeline("2.4, the area"),
    ),
    # --- ISRIC and BDOT10k: soils ----------------------------------------------------
    TierBSpec(
        name="soil_groups",
        function="utils.soil_groups.soil_polygons",
        definition="Hydrologic soil groups of an area, on cells of 250 m",
        convention=_convention(
            day="none",
            gaps="0; the cell takes the group of the nearest cell with one and is "
            "marked as assumed",
            sums="a cell takes the value at its centre, nothing is averaged; pieces "
            "below 50 m2 are left out",
            order="the data before the group of soil.default_hsg, which counts only "
            "where the whole area has none",
        ),
        source=_SOIL_ADR,
    ),
    TierBSpec(
        name="wetland_soils",
        function="scripts.import_landcover.soils_with_wetlands",
        definition="Soil group of the land under a wetland of BDOT10k",
        convention=_convention(
            day="none",
            gaps="none",
            sums="the pieces of a soil polygon cover it exactly",
            order="the wetland (OIMK) before SoilGrids: group D, not assumed",
        ),
        source=_decision(
            "ADR-078",
            "0078-wetlands-are-soil-group-d-and-lawns-are-open-space",
            "the wetlands",
        ),
    ),
    # --- rain of the user ---------------------------------------------------------
    TierBSpec(
        name="rain_series",
        function="api.endpoints.hydrograph._custom_hyetograph",
        definition="Total of a rain series the user gives [mm]",
        convention=_convention(
            day="a value is the depth of the step that ends at its time, from 0; a "
            "daily export of Obserwator keeps the days of its provider, 1440 min each",
            gaps="refused, never 0: a missing day, a sum of several days or a flag "
            "that is not known; no_phenomenon is 0 mm",
            sums="the sum of the depths, not rounded",
            order="none",
        ),
        source=_decision(
            "ADR-099",
            "0099-the-users-design-depth-replaces-pmaxtp",
            "the series of the user",
        ),
    ),
)

_PROJ: Final = "pyproj>=3.6.1 (3.8.0 locked, PROJ 9.8.1)"
_GDAL: Final = "rasterio>=1.3.9 (1.5.2 locked, GDAL 3.12.2)"

DELEGATED: Final[tuple[Delegated, ...]] = (
    Delegated(
        name="Change of a horizontal system",
        library="pyproj (PROJ)",
        versions=_PROJ,
        smoke_case="52 deg N on the central meridian of EPSG:2180: easting 500000 m, "
        "northing from the arc of the meridian, within 1 mm",
        test=f"{_TESTS}::test_pyproj_puts_a_point_where_the_meridian_arc_says",
    ),
    Delegated(
        name="Area and common part of polygons",
        library="shapely (GEOS)",
        versions="shapely>=2.0.2 (2.2.0 locked, GEOS 3.14.1)",
        smoke_case="the control case bdot10k_cover: polygons of BDOT10k cut by a "
        "complex, by exact arithmetic, within 0.001 m2",
        test=_CASES,
    ),
    Delegated(
        name="Area and common part of polygons in the database",
        library="PostGIS (ST_Area, ST_Intersection)",
        versions="PostGIS 3.7",
        smoke_case="squares of land cover cut by the boundary of a watershed",
        test="tests/integration/test_land_cover_db.py::"
        "test_only_the_part_inside_the_boundary_counts",
    ),
    Delegated(
        name="Value of a grid at a point of another system",
        library="rasterio (GDAL warp, nearest)",
        versions=_GDAL,
        smoke_case="the control case soil_groups: the cell of SoilGrids that holds the "
        "centre of a cell of 250 m",
        test=_CASES,
    ),
    Delegated(
        name="Nearest cell with a value",
        library="scipy.ndimage.distance_transform_edt",
        versions="scipy>=1.12.0 (1.18.1 locked)",
        smoke_case="the control case soil_groups: four gaps and the cell beside each",
        test=_CASES,
    ),
    Delegated(
        name="Filling of depressions and flow accumulation",
        library="pyflwdir",
        versions="pyflwdir>=0.6,<0.7 (0.6.0 locked)",
        smoke_case="a basin of 5 by 5 cells fills to its outlet, and all of its cells "
        "drain there",
        test=f"{_TESTS}::test_pyflwdir_fills_a_basin_to_its_outlet",
    ),
)
"""The computations Hydrograf leaves to a library (CMP-1.2)."""
