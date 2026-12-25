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
from core.height_systems import (
    heights_crs,
    horizontal_crs,
    segment_vertical_crs,
    sheets_vertical_crs,
    vertical_crs,
)
from core.unit_rasters import write_unit_mosaics
from models.schemas import (
    FeedbackContext,
    MorphometricParameters,
    MorphometryOrigin,
)
from scripts.check_stream_directions import read_dem
from scripts.export_catchment_parameters import is_pl1992
from scripts.generate_dem_overlay import generate_overlay
from scripts.process_dem import process_dem
from tests.unit.test_handoff import OUTLET, _morphometry, _post
from utils.raster_utils import create_vrt_mosaic

BOTH_SYSTEMS = CRS.from_user_input("EPSG:2180+9651")
NODATA = -9999.0


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: MagicMock()
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _former(document: dict[str, Any]) -> dict[str, Any]:
    old = {present: name for name, present in RENAMED.items()}
    return {old.get(name, name): value for name, value in document.items()}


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
    def test_a_morphometry_in_the_old_names_gives_the_same_hydrograph(self, client):
        """Passed over, the forest would be 0 % and Lutz's K another one."""
        options = {
            "uh_model": "nash",
            "nash_estimation": "from_lutz",
            "morphometry": _morphometry(),
        }
        new = _post(client, **options)
        old = _post(client, **{**options, "morphometry": _former(_morphometry())})

        assert (old.status_code, new.status_code) == (200, 200), old.text
        expected, result = new.json()["result"], old.json()["result"]
        assert result["metadata"]["nash_forest_percent"] == 47.9
        assert result["hydrograph"] == expected["hydrograph"]
        assert result["handoff"]["payload"] == expected["handoff"]["payload"]

    def test_the_present_name_counts_beside_the_old_one(self):
        both = {**_morphometry(), "forest_pct": 1.0, "forest_percent": 2.0}

        assert MorphometricParameters(**both).forest_percent == 2.0

    def test_a_null_under_the_present_name_hides_no_value(self):
        both = {**_morphometry(), "forest_pct": 1.0, "forest_percent": None}

        assert MorphometricParameters(**both).forest_percent == 1.0

    def test_a_changed_field_is_named_either_way(self):
        origin = MorphometryOrigin(**OUTLET, changed=["cn", "forest_pct"])

        assert origin.changed == ["cn", "forest_percent"]
        with pytest.raises(ValueError, match="więcej niż raz"):
            MorphometryOrigin(**OUTLET, changed=["forest_pct", "forest_percent"])

    @pytest.mark.parametrize(
        ("given", "read"),
        [
            ({"provider": "IMGW", "station_code": "149180010"}, ("IMGW", "149180010")),
            ({"station": "IMGW:149180010"}, ("IMGW", "149180010")),
            ({"station": "149180010"}, (None, "149180010")),
            ({"station_code": "0-203-1-001000"}, (None, "0-203-1-001000")),
            ({"station": None}, (None, None)),
            ({"station": "IMGW:1", "station_code": None}, ("IMGW", "1")),
            ({"station": "IMGW:1", "station_code": "2"}, (None, "2")),
        ],
    )
    def test_a_report_names_its_station_either_way(self, given, read):
        context = FeedbackContext(view="browse", **given)

        assert (context.provider, context.station_code) == read
        assert "station" not in context.model_dump()


class TestWrittenNames:
    def test_metres_per_kilometre_are_the_former_per_mille(self):
        """The two relief indices took a unit into the name, not another number."""
        morphometry = {**_morphometry(), "relief_ratio": 14.4, "divide_slope": 8.1}

        read = MorphometricParameters(**morphometry)

        assert read.relief_ratio_m_per_km == 14.4
        assert read.divide_slope_m_per_km == 8.1

    def test_no_document_has_an_old_name(self):
        """Neither the schemas nor the OpenAPI document and the catalog's examples."""
        root = Path(__file__).resolve().parents[3]
        paths = [*root.glob("schemas/*.schema.json")]
        paths += [root / "interface" / n for n in ("openapi.json", "catalog.json")]
        texts = [path.read_text(encoding="utf-8") for path in paths]

        assert [old for old in RENAMED if any(f'"{old}"' in t for t in texts)] == []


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
        """The DEM and the fill name both systems, the flow directions only one."""
        dem = _raster(tmp_path / "dem.tif", BOTH_SYSTEMS, np.ones((8, 8), "float32"))
        flow = _raster(tmp_path / "flow.tif", "EPSG:2180", np.ones((8, 8), "int16"))

        vrts, _ = write_unit_mosaics(
            dem,
            np.ones((8, 8), np.uint8),
            ("U1",),
            {"01_dem": (dem, NODATA), "03_flowdir": (flow, 0)},
            tmp_path / "run",
            "dem",
            heights=("01_dem",),
        )

        with rasterio.open(vrts["03_flowdir"]) as source:
            assert source.crs.to_epsg() == 2180
        with rasterio.open(vrts["01_dem"]) as source:
            assert vertical_crs(source.crs) == "EPSG:9651"
            [tile] = [Path(name) for name in source.files if name.endswith("U1.tif")]
        with rasterio.open(tile) as source:
            assert vertical_crs(source.crs) == "EPSG:9651"
            assert horizontal_crs(source.crs).to_epsg() == 2180

    def test_a_mosaic_has_the_heights_of_its_sheets(self, tmp_path):
        store = tmp_path / "nmt" / "pl_1992_5m_evrf2007"
        store.mkdir(parents=True)
        # As a sheet of the store: an ASC without a CRS
        sheet = store / "N-34-1.asc"
        sheet.write_text(
            "ncols 2\nnrows 2\nxllcorner 500000\nyllcorner 600000\n"
            "cellsize 5\nNODATA_value -9999\n1 2\n3 4\n"
        )

        system = sheets_vertical_crs([sheet])
        mosaic = create_vrt_mosaic(
            [sheet], tmp_path / "dem_mosaic.vrt", target_crs=heights_crs(system)
        )

        with rasterio.open(mosaic) as source:
            assert vertical_crs(source.crs) == "EPSG:9651"
            assert horizontal_crs(source.crs).to_epsg() == 2180
        assert heights_crs(sheets_vertical_crs([tmp_path / "own.tif"])) == "EPSG:2180"

    def test_the_rasters_of_heights_name_both_and_the_numbers_stay(self, tmp_path):
        """A DEM of before names one system, and its rasters are the same cells."""
        rows, cols = np.indices((60, 60))
        values = (200 - 0.5 * rows + 0.2 * abs(cols - 30)).astype("float32")
        made = {}
        for name, crs in (("plain", "EPSG:2180"), ("both", BOTH_SYSTEMS)):
            folder = tmp_path / name
            folder.mkdir()
            process_dem(
                _raster(folder / "dem.tif", crs, values),
                dry_run=True,
                save_intermediates=True,
                output_dir=folder,
                thresholds=[2000],
            )
            made[name] = {path.name: path for path in folder.glob("dem_*.tif")}

        assert made["plain"].keys() == made["both"].keys()
        heights = {"dem_01_dem.tif", "dem_02_filled.tif"}
        assert heights < made["both"].keys()
        for name, path in made["both"].items():
            with rasterio.open(path) as new, rasterio.open(made["plain"][name]) as old:
                np.testing.assert_array_equal(new.read(1), old.read(1))
                assert old.crs.to_epsg() == 2180
                assert horizontal_crs(new.crs) == old.crs
                expected = "EPSG:9651" if name in heights else None
                assert vertical_crs(new.crs) == expected, name

    def test_the_picture_of_a_dem_does_not_depend_on_its_heights_system(self, tmp_path):
        values = np.arange(400, dtype="float32").reshape(20, 20)
        made = []
        for name, crs in (("plain", "EPSG:2180"), ("both", BOTH_SYSTEMS)):
            picture, meta = tmp_path / f"{name}.png", tmp_path / f"{name}.json"
            generate_overlay(
                str(_raster(tmp_path / f"{name}.tif", crs, values)),
                str(picture),
                str(meta),
            )
            document = json.loads(meta.read_text(encoding="utf-8"))
            made.append((picture.read_bytes(), {**document, "generated_at": None}))

        assert made[0] == made[1]
        assert made[1][1]["crs_source"] == "EPSG:2180"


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
