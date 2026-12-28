"""The CN from Kartograf's data without the database: the one rule in memory (ADR-097).

The real Kartograf serves a stubbed county and SoilGrids layers. The watershed is
1 km x 1 km; its land cover is read by kind, as the import of the pipeline reads it.
"""

from contextlib import nullcontext

import geopandas as gpd
import kartograf
import pytest
from shapely.geometry import box

from core.cn_calculator import land_cover_from_kartograf, soil_groups
from core.errors import NoDataError
from core.land_cover import determine_cn
from tests.kartograf_offline import (
    SANDY,
    SANDY_LOAM,
    Counties,
    SoilRasters,
    bdot10k_counties,
    soil_rasters,
)
from tests.kartograf_offline import offline as offline  # noqa: F401

X0, Y0 = 500_000.0, 500_000.0
WATERSHED = box(X0, Y0, X0 + 1000, Y0 + 1000)
EMPTY = {"clay": 0.0, "sand": 0.0, "silt": 0.0}


class _Database:
    """A database whose tables have nothing for the watershed."""

    def begin_nested(self):
        return nullcontext()

    def execute(self, *_):
        return self

    def fetchall(self):
        return []


@pytest.fixture
def county(tmp_path):
    """A county: grass, a commercial district, a road and unused land, a wetland.

    The layers reach beyond the watershed, so the parts outside it must not count.
    """
    path = tmp_path / "county.gpkg"
    layers = {
        "OT_PTTR_A": (
            {"RODZAJ": "roślinność trawiasta"},
            box(X0, Y0, X0 + 400, Y0 + 2e3),
        ),
        "OT_PTZB_A": (
            {"RODZAJ": "handlowo-usługowa"},
            box(X0 + 400, Y0, X0 + 700, Y0 + 2e3),
        ),
        "OT_PTKM_A": ({}, box(X0 + 700, Y0, X0 + 800, Y0 + 2e3)),
        "OT_PTGN_A": ({}, box(X0 + 800, Y0, X0 + 1000, Y0 + 2e3)),
        "OT_OIMK_A": ({"RODZAJ": "bagno"}, box(X0, Y0, X0 + 100, Y0 + 1000)),
    }
    for name, (attributes, geometry) in layers.items():
        gpd.GeoDataFrame(
            {key: [value] for key, value in attributes.items()},
            geometry=[geometry],
            crs="EPSG:2180",
        ).to_file(path, layer=name, driver="GPKG")
    return Counties(["1465"], geopackages={"1465": path})


@pytest.mark.usefixtures("offline")
class TestLandCoverFromKartograf:
    def test_the_cn_is_that_of_the_kinds_on_the_soil_with_wetlands_as_d(
        self, county, tmp_path
    ):
        """On sandy loam (B): meadow 58, commercial 92, road 89, green 69; bog D 78.

        CN = 0.1*78 + 0.3*58 + 0.3*92 + 0.1*89 + 0.2*69 = 75.5
        """
        with bdot10k_counties(county), soil_rasters(SoilRasters(SANDY_LOAM)):
            result = land_cover_from_kartograf(WATERSHED, tmp_path / "cache")

        assert result["weighted_cn"] == 75.5
        assert result["total_area_m2"] == pytest.approx(1e6)
        assert result["hsg_assumed_percent"] == 0.0

    def test_without_soil_data_there_is_no_cn_and_the_reason_is_given(
        self, county, tmp_path
    ):
        with (
            bdot10k_counties(county),
            soil_rasters(SoilRasters(EMPTY)),
            pytest.raises(NoDataError) as caught,
        ):
            determine_cn(WATERSHED, _Database(), cache_dir=tmp_path / "cache")

        assert caught.value.details["reason"] == "cn_not_determined"
        assert "--cn" in caught.value.hint


@pytest.mark.usefixtures("offline")
class TestSoilGroups:
    def test_the_group_is_that_of_the_least_permeable_layer(
        self, tmp_path, monkeypatch
    ):
        """Loamy sand (A) over sandy loam at 60-100 cm (B) is B (ADR-079)."""
        monkeypatch.chdir(tmp_path)
        with soil_rasters(SoilRasters(SANDY, layers={"60-100cm": SANDY_LOAM})):
            pieces = soil_groups(WATERSHED.bounds)

        assert {(piece.group, piece.assumed) for piece in pieces} == {("B", False)}
        assert list(tmp_path.iterdir()) == []

    def test_a_failed_download_gives_no_group(self):
        down = {name: kartograf.DownloadError("HTTP 500") for name in SANDY_LOAM}
        with soil_rasters(SoilRasters(down)):
            assert soil_groups(WATERSHED.bounds) == []
