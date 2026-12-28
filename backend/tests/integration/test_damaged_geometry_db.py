"""The land cover and the soils of a watershed where a geometry is damaged (``db``)."""

from pathlib import Path

import pytest
import shapely
from shapely.geometry import MultiPolygon, Polygon, box

from core import land_cover, soil_hsg
from core.errors import CalculationError
from core.intersection import valid_outline
from core.land_cover import get_land_cover_for_boundary
from core.soil_hsg import get_hsg_for_boundary
from core.watershed_service import build_hsg_stats, build_land_cover_stats
from tests.conftest_db import requires_db
from tests.integration.test_land_cover_db import X0, Y0, _land_cover, _soil

pytest_plugins = ["tests.conftest_db"]
pytestmark = [requires_db, pytest.mark.db]

# The outline of a sub-catchment of the Barycz whose hole leaves the shell when it is
# simplified as the outline of a large watershed is
OUTLINE = shapely.from_wkt(
    (
        Path(__file__).parents[1] / "fixtures" / "outline_with_a_hole_at_its_edge.wkt"
    ).read_text(encoding="utf-8")
)
WATERSHED = box(X0, Y0, X0 + 200, Y0 + 100)
# Two squares that overlap by a quarter, 60 m each: 6300 m² of land, not 7200
DAMAGED = MultiPolygon(
    [box(X0, Y0, X0 + 60, Y0 + 60), box(X0 + 30, Y0 + 30, X0 + 90, Y0 + 90)]
)
LAND_M2 = 6300.0


def test_a_simplified_outline_keeps_its_hole(db_session):
    assert not OUTLINE.simplify(20).is_valid
    around = OUTLINE.envelope.buffer(100)
    _land_cover(db_session, "las", "PTLZ", around)
    _soil(db_session, "B", around)

    cover = build_land_cover_stats(OUTLINE, db_session, simplify_tolerance=20)
    soils = build_hsg_stats(OUTLINE, db_session, simplify_tolerance=20)

    outline = valid_outline(OUTLINE, 20)
    assert outline.is_valid
    assert outline.area == pytest.approx(OUTLINE.area, rel=0.05)
    assert cover is not None
    assert cover.weighted_cn == 55
    assert cover.categories[0].area_m2 == pytest.approx(outline.area, rel=1e-3)
    assert soils is not None
    assert soils.categories[0].area_m2 == pytest.approx(outline.area, rel=1e-3)


@pytest.mark.parametrize("table", ["land_cover", "soils"])
def test_a_damaged_row_counts_with_its_land_once(db_session, table):
    assert not DAMAGED.is_valid
    whole = box(X0, Y0, X0 + 200, Y0 + 100)
    _land_cover(db_session, "las", "PTLZ", DAMAGED if table == "land_cover" else whole)
    _soil(db_session, "B", DAMAGED if table == "soils" else whole)

    cover = get_land_cover_for_boundary(WATERSHED, db_session)
    soils = get_hsg_for_boundary(WATERSHED.wkb_hex, db_session)

    assert cover is not None
    assert cover["weighted_cn"] == 55
    assert soils is not None
    (soil,) = soils["categories"]
    if table == "land_cover":
        assert cover["total_area_m2"] == pytest.approx(LAND_M2)
    else:
        assert soil["area_m2"] == pytest.approx(LAND_M2)


def test_what_cannot_be_repaired_is_an_error_and_not_no_data(db_session, monkeypatch):
    # The repair is taken away: PostGIS refuses the row as it is
    monkeypatch.setattr(land_cover, "_REPAIRING_SQL", land_cover._COMPLEXES_SQL)
    monkeypatch.setattr(soil_hsg, "VALID_GEOM", "t.geom")
    _land_cover(db_session, "las", "PTLZ", DAMAGED)
    _soil(db_session, "B", DAMAGED)

    with pytest.raises(CalculationError) as cover:
        get_land_cover_for_boundary(WATERSHED, db_session)
    # The session goes on after a refused query
    with pytest.raises(CalculationError) as soils:
        get_hsg_for_boundary(WATERSHED.wkb_hex, db_session)

    assert cover.value.details["reason"] == "land_cover_failed"
    assert soils.value.details["reason"] == "soils_failed"


def test_a_bow_tie_is_two_triangles():
    bow = Polygon([(0, 0), (100, 100), (100, 0), (0, 100)])

    assert valid_outline(bow).area == pytest.approx(5000)
