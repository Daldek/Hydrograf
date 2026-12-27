"""The conventions of the providers' data against pieces of their files (Nogat CMP-1.8).

``scripts/formula_specs.py`` declares each convention; its control case is
``tests/fixtures/control/<name>/case.json`` (further ones ``case_<what>.json``): a piece
of a provider's real file, where it comes from, the arguments of the function and the
result expected, worked out by hand from the provider's file and description and never
recorded from the function.
"""

import importlib
import json
import math
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import geopandas as gpd
import numpy as np
import pyflwdir
import pytest
import rasterio
import shapely
from jsonschema import Draft202012Validator
from pyproj import Transformer
from rasterio.transform import from_origin
from shapely.geometry import box

from scripts.formula_specs import DELEGATED, TIER_B
from scripts.generate_formulas import DOCUMENT, document
from scripts.nogat_formulas import convert
from utils.soil_groups import SoilPiece

BACKEND = Path(__file__).resolve().parents[2]
CONTROL = BACKEND / "tests" / "fixtures" / "control"
CASES = sorted(CONTROL.glob("*/case*.json"))
SPECS = {spec.name: spec for spec in TIER_B}
_PARTS = re.compile(r"Day: .+; Gaps: .+; Sums: .+; Order: .+")


# --- how the functions that take the program's own types are called -----------------


def _gaps(function: Callable[..., Any], folder: Path, *, dem: Any, nodata: float):
    filled, count = function(np.array(dem), nodata)
    return {"dem": filled.tolist(), "filled": count}


def _overlaps(function: Callable[..., Any], folder: Path, *, sheets: Any):
    for sheet in sheets:
        path = folder / sheet["file"]
        path.write_text(f"ncols 1\nnrows 1\ncellsize {sheet['cell_m']}\n")
        metadata = {
            "schema": "kartograf-meta/1",
            "product": "nmt",
            "extra": {"source": {"acquisition_date": sheet["flight"]}},
        }
        path.with_name(f"{path.name}.meta.json").write_text(json.dumps(metadata))
    return [path.name for path in function(folder / s["file"] for s in sheets)]


def _slopes(
    function: Callable[..., Any],
    folder: Path,
    *,
    elevation_min_m: float,
    elevation_max_m: float,
    width_m: float,
    height_m: float,
):
    graph = MagicMock()
    graph.aggregate_stats.return_value = {
        "area_km2": convert(width_m * height_m, "m2", "km2"),
        "elevation_min_m": elevation_min_m,
        "elevation_max_m": elevation_max_m,
    }
    graph.lookup_by_segment_idx.return_value = None
    found = function(
        graph,
        np.array([0]),
        box(500_000, 200_000, 500_000 + width_m, 200_000 + height_m),
        outlet_x=500_000.0,
        outlet_y=200_000.0,
        segment_idx=1,
        threshold_m2=10_000,
    )
    return {
        name: found[name] for name in ("relief_ratio_m_per_km", "divide_slope_m_per_km")
    }


def _cover(function: Callable[..., Any], folder: Path, *, layers: Any):
    records = function(
        {
            code: gpd.GeoDataFrame(
                [{k: v for k, v in row.items() if k != "polygon"} for row in rows],
                geometry=[shapely.from_wkt(row["polygon"]) for row in rows],
                crs="EPSG:2180",
            )
            for code, rows in layers.items()
        }
    )
    return sorted(
        [
            record["bdot_class"],
            record["category"],
            record["imperviousness"],
            shapely.from_wkb(record["geom_wkb"]).area,
        ]
        for record in records
    )


def _shares(function: Callable[..., Any], folder: Path, *, rows: Any):
    from core.land_cover import ComplexRow

    found = function([ComplexRow(*row) for row in rows])
    return {
        "shares": {row["category"]: row["area_percent"] for row in found["categories"]},
        **{
            name: found[name]
            for name in (
                "total_area_m2",
                "weighted_imperviousness",
                "forest_percent",
                "urban_percent",
                "hsg_assumed_percent",
            )
        },
    }


def _dates(function: Callable[..., Any], folder: Path, *, package: str):
    found = function([CONTROL / "package_dates" / package])
    return {"created": sorted(found.created), "acquired": sorted(found.acquired)}


def _outline(function: Callable[..., Any], folder: Path, *, outline: str):
    return function(shapely.from_wkt(outline))


def _soil(
    function: Callable[..., Any],
    folder: Path,
    *,
    west: float,
    north: float,
    cell_x: float,
    cell_y: float,
    codes: Any,
    bbox: list[float],
):
    path = folder / "hsg.tif"
    data = np.array(codes, dtype=np.uint8)
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        dtype="uint8",
        count=1,
        height=data.shape[0],
        width=data.shape[1],
        crs="EPSG:4326",
        transform=from_origin(west, north, cell_x, cell_y),
        nodata=0,
    ) as target:
        target.write(data, 1)
    return _areas(function(path, tuple(bbox)))


def _wetland(
    function: Callable[..., Any], folder: Path, *, group: str, box: Any, wetland: str
):
    soil = SoilPiece(shapely.box(*box), group, False)
    return _areas(function([soil], [shapely.from_wkt(wetland)]))


def _areas(pieces: list[SoilPiece]) -> dict[str, float]:
    areas: dict[str, float] = {}
    for piece in pieces:
        name = f"{piece.group} assumed" if piece.assumed else piece.group
        areas[name] = areas.get(name, 0.0) + piece.geom.area
    return areas


def _rain(function: Callable[..., Any], folder: Path, **series: Any):
    found = function(**series)
    return {
        "total_mm": found.total_mm,
        "duration_min": found.duration_min,
        "times_min": found.times_min.tolist(),
    }


CALLS: dict[str, Callable[..., Any]] = {
    "nmt_overlaps": _overlaps,
    "nmt_gaps": _gaps,
    "slopes_m_per_km": _slopes,
    "bdot10k_cover": _cover,
    "cover_shares": _shares,
    "package_dates": _dates,
    "outline_area": _outline,
    "soil_groups": _soil,
    "wetland_soils": _wetland,
    "rain_series": _rain,
}
# The areas of the cases have four decimal places; the vertices of an outline in
# degrees come back within a tenth of a millimetre.
TOLERANCE = {
    "bdot10k_cover": {"abs": 1e-3},
    "wetland_soils": {"abs": 1e-3},
    "soil_groups": {"abs": 1e-3},
    "outline_area": {"rel": 1e-6},
}


def _near(found: Any, expected: Any, tolerance: dict[str, float]) -> bool:
    if isinstance(expected, dict):
        return found.keys() == expected.keys() and all(
            _near(found[key], expected[key], tolerance) for key in expected
        )
    if isinstance(expected, list):
        return len(found) == len(expected) and all(
            _near(a, b, tolerance) for a, b in zip(found, expected, strict=True)
        )
    if isinstance(expected, float):
        return math.isclose(
            found,
            expected,
            rel_tol=tolerance.get("rel", 1e-12),
            abs_tol=tolerance.get("abs", 0.0),
        )
    return bool(found == expected)


# --- the declarations and their cases -----------------------------------------------


@pytest.mark.parametrize("path", CASES, ids=lambda p: f"{p.parent.name}-{p.stem}")
def test_a_piece_of_a_provider_s_file_gives_the_expected_result(path, tmp_path):
    case = json.loads(path.read_text(encoding="utf-8"))
    name = case["spec"]
    module, _, attribute = case["function"].rpartition(".")
    function = getattr(importlib.import_module(module), attribute)

    found = CALLS[name](function, tmp_path, **case["arguments"])

    assert path.parent.name == name
    assert SPECS[name].function == case["function"]
    assert {"url", "retrieved", "piece"} <= case["source"].keys()
    assert _near(found, case["expected"], TOLERANCE.get(name, {})), found


def test_every_declaration_has_a_case_and_its_four_parts():
    assert {path.parent.name for path in CASES} == set(SPECS)
    assert len(SPECS) == len(TIER_B)
    for spec in TIER_B:
        assert _PARTS.fullmatch(spec.convention), spec.name


def test_the_document_of_the_formulas_is_fresh():
    assert DOCUMENT.read_text(encoding="utf-8") == document()


def test_the_copied_card_schema_is_a_schema():
    path = BACKEND.parent / "schemas" / "nogat" / "card-1.schema.json"

    Draft202012Validator.check_schema(json.loads(path.read_text(encoding="utf-8")))


# --- the units ----------------------------------------------------------------------


def test_the_constants_of_the_program_are_the_factors_of_the_units():
    from core.constants import M2_PER_KM2, M_PER_KM

    assert convert(1.0, "km", "m") == M_PER_KM
    assert convert(1.0, "km2", "m2") == M2_PER_KM2
    assert convert(1.0, "%", "m/m") == 0.01


def test_metres_per_kilometre_are_thousandths():
    """The indices of the relief are in per mille and in m/km, the same number."""
    assert convert(1.0, "m/km", "m/m") == 0.001


# --- the computations left to a library (CMP-1.2) -----------------------------------


def test_every_delegated_computation_names_a_test():
    for entry in DELEGATED:
        file, _, name = entry.test.partition("::")
        source = (BACKEND / file).read_text(encoding="utf-8")
        assert re.search(rf"^\s*def {name}\(", source, re.MULTILINE), entry.name


def test_pyproj_puts_a_point_where_the_meridian_arc_says():
    """On the central meridian the northing is its arc times the scale."""
    a, f = 6_378_137.0, 1 / 298.257222101  # GRS 80
    e2, latitude, steps = f * (2 - f), math.radians(52), 2000
    width = latitude / steps

    def curvature(angle: float) -> float:
        return float(a * (1 - e2) / (1 - e2 * math.sin(angle) ** 2) ** 1.5)

    arc = math.fsum(  # Simpson
        (1 if i in (0, steps) else 4 if i % 2 else 2) * curvature(i * width)
        for i in range(steps + 1)
    )
    northing = 0.9993 * arc * width / 3 - 5_300_000

    x, y = Transformer.from_crs("EPSG:4326", "EPSG:2180", always_xy=True).transform(
        19, 52
    )

    assert (x, y) == pytest.approx((500_000, northing), abs=1e-3)


def test_pyflwdir_fills_a_basin_to_its_outlet():
    basin = np.full((5, 5), 10.0)
    basin[1:4, 1:4] = 5.0
    basin[2, 4] = 8.0

    filled, directions = pyflwdir.dem.fill_depressions(basin, nodata=-9999.0)
    cells = pyflwdir.from_array(directions, ftype="d8").upstream_area()

    assert (filled[1:4, 1:4] == 8.0).all()
    assert cells[2, 4] == basin.size
