"""
What Hydrograf reads under the names of Nogat's data model (DAT-1.1, DAT-5.2).

A request's morphometry, the fields a person changed and a report's station may have
the old or the present names; a raster of heights may hold both of its systems in one
compound CRS. Heights are given with their system, a gap of a profile as null.
"""

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient
from pyproj import CRS as ProjCRS
from rasterio.crs import CRS
from rasterio.transform import from_origin

from api.main import app
from core.config import Settings
from core.data_sources import instance_vertical_crs
from core.database import get_db
from core.field_names import RENAMED
from core.height_systems import horizontal_crs, segment_vertical_crs, vertical_crs
from core.unit_rasters import write_unit_mosaics
from models.schemas import (
    FeedbackContext,
    MorphometricParameters,
    MorphometryOrigin,
)
from scripts.check_stream_directions import read_dem
from scripts.export_catchment_parameters import is_pl1992
from tests.unit.test_handoff import OUTLET, _morphometry, _post

BOTH_SYSTEMS = CRS.from_user_input("EPSG:2180+9651")
NODATA = -9999.0


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: MagicMock()
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _present(document: dict[str, Any]) -> dict[str, Any]:
    return {RENAMED.get(name, name): value for name, value in document.items()}


def _instance(directory: Path, **nmt: Any) -> str:
    directory.mkdir(exist_ok=True)
    document = {"schema": "hydrograf-instance/1", "nmt": nmt}
    (directory / "instance.json").write_text(json.dumps(document), encoding="utf-8")
    return str(directory)


def _raster(path: Path, crs: Any, values: np.ndarray) -> Path:
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=values.shape[0],
        width=values.shape[1],
        count=1,
        dtype=values.dtype.name,
        crs=crs,
        transform=from_origin(500000.0, 600000.0, 5.0, 5.0),
        nodata=NODATA if values.dtype.kind == "f" else 0,
    ) as target:
        target.write(values, 1)
    return path


class TestRequests:
    def test_a_morphometry_in_the_present_names_gives_the_same_hydrograph(self, client):
        """Passed over, the forest would be 0 % and Lutz's K another one."""
        options = {
            "uh_model": "nash",
            "nash_estimation": "from_lutz",
            "morphometry": _morphometry(),
        }
        old = _post(client, **options)
        new = _post(client, **{**options, "morphometry": _present(_morphometry())})

        assert (old.status_code, new.status_code) == (200, 200), new.text
        expected, result = old.json()["result"], new.json()["result"]
        assert result["metadata"]["nash_forest_pct"] == 47.9
        assert result["hydrograph"] == expected["hydrograph"]
        assert result["handoff"]["payload"] == expected["handoff"]["payload"]

    def test_the_present_name_counts_beside_the_old_one(self):
        both = {**_morphometry(), "forest_pct": 1.0, "forest_percent": 2.0}

        assert MorphometricParameters(**both).forest_pct == 2.0

    def test_a_null_under_the_present_name_hides_no_value(self):
        both = {**_morphometry(), "forest_pct": 1.0, "forest_percent": None}

        assert MorphometricParameters(**both).forest_pct == 1.0

    def test_a_changed_field_is_named_either_way(self):
        origin = MorphometryOrigin(**OUTLET, changed=["cn", "forest_percent"])

        assert origin.changed == ["cn", "forest_pct"]
        with pytest.raises(ValueError, match="więcej niż raz"):
            MorphometryOrigin(**OUTLET, changed=["forest_pct", "forest_percent"])

    @pytest.mark.parametrize(
        ("given", "station"),
        [
            ({"station": "149180010"}, "149180010"),
            ({"provider": "IMGW", "station_code": "149180010"}, "IMGW:149180010"),
            ({"station_code": "0-203-1-001000"}, "0-203-1-001000"),
            ({"provider": None, "station_code": None}, None),
            ({"station": "IMGW:1", "provider": None, "station_code": None}, "IMGW:1"),
        ],
    )
    def test_a_report_names_its_station_either_way(self, given, station):
        assert FeedbackContext(view="browse", **given).station == station


class TestRastersOfTwoSystems:
    def test_the_parts_of_a_compound_system(self):
        assert horizontal_crs(BOTH_SYSTEMS).to_epsg() == 2180
        assert vertical_crs(BOTH_SYSTEMS) == "EPSG:9651"
        plain = CRS.from_epsg(2180)
        assert horizontal_crs(plain) is plain
        assert vertical_crs(plain) is None
        assert is_pl1992(ProjCRS.from_user_input(horizontal_crs(BOTH_SYSTEMS)))

    def test_a_dem_of_both_systems_is_read(self, tmp_path):
        values = np.arange(100, dtype="float32").reshape(10, 10)
        path = _raster(tmp_path / "dem.tif", BOTH_SYSTEMS, values)

        dem, _, _ = read_dem(path, (500000.0, 599950.0, 500050.0, 600000.0))

        np.testing.assert_array_equal(dem, values)

    def test_the_rasters_of_the_units_have_the_horizontal_system(self, tmp_path):
        """The DEM names both systems, the rasters made from it only one."""
        dem = _raster(tmp_path / "dem.tif", BOTH_SYSTEMS, np.ones((8, 8), "float32"))
        flow = _raster(tmp_path / "flow.tif", "EPSG:2180", np.ones((8, 8), "int16"))

        vrts, _ = write_unit_mosaics(
            dem,
            np.ones((8, 8), np.uint8),
            ("U1",),
            {"03_flowdir": (flow, 0)},
            tmp_path / "run",
            "dem",
        )

        with rasterio.open(vrts["03_flowdir"]) as source:
            assert source.crs.to_epsg() == 2180


class TestHeightsNameTheirSystem:
    @pytest.mark.parametrize(
        ("segment", "key"),
        [
            ("nmt/pl_1992_5m_evrf2007", "EPSG:9651"),
            ("nmt/pl_1992_1m_kron86", "EPSG:9650"),
            ("hsg/global_soilgrids_0-5cm_mean", None),
            (None, None),
        ],
    )
    def test_a_segment_of_the_store_names_the_system(self, segment, key):
        assert segment_vertical_crs(segment) == key

    def test_the_instance_names_it_old_files_by_their_segment(self, tmp_path):
        named = _instance(tmp_path / "a", vertical_crs="EPSG:9650", segment=None)
        old = _instance(tmp_path / "b", segment="nmt/pl_1992_5m_evrf2007")
        unknown = _instance(tmp_path / "c", resolution_m=5.0, segment=None)

        assert instance_vertical_crs(named) == "EPSG:9650"
        assert instance_vertical_crs(old) == "EPSG:9651"
        assert instance_vertical_crs(unknown) is None
        assert instance_vertical_crs(str(tmp_path / "none")) is None

    def test_a_profile_has_its_system_and_null_in_a_gap(self, client, tmp_path):
        values = np.full((10, 10), 150.0, "float32")
        values[:, 5:] = NODATA
        dem = _raster(tmp_path / "dem.tif", BOTH_SYSTEMS, values)
        settings = Settings(
            dem_path=str(dem),
            frontend_data_dir=_instance(tmp_path, vertical_crs="EPSG:9651"),
        )
        from utils.geometry import transform_pl1992_to_wgs84

        ends = [transform_pl1992_to_wgs84(x, 599975.0) for x in (500005.0, 500045.0)]
        with patch("api.endpoints.profile.get_settings", return_value=settings):
            answer = client.post(
                "/api/v1/terrain/profile",
                json={
                    "geometry": {
                        "type": "LineString",
                        "coordinates": [list(end) for end in ends],
                    },
                    "n_samples": 2,
                },
            )

        result = answer.json()["result"]
        assert answer.status_code == 200, answer.text
        assert result["elevations_m"] == [150.0, None]
        assert result["dem_gaps"] == [False, True]
        assert result["vertical_crs"] == "EPSG:9651"
