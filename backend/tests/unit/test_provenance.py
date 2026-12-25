"""Where the data come from: ``core.data_origins`` and ``provenance list`` (DAT-7.1)."""

import hashlib
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest
import rasterio
from fastapi.testclient import TestClient
from kartograf.testing import PL_SEGMENT, PL_SHEET, build_fixture_store
from rasterio.transform import from_origin

from api.main import app
from core.data_origins import LOADED_SETS, file_origin, file_origins, raster_files
from core.database import get_db
from core.moments import rfc3339


def _digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _tif(path: Path, west: float) -> Path:
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=2,
        width=2,
        count=1,
        dtype="float32",
        crs="EPSG:2180",
        transform=from_origin(west, 600000.0, 5.0, 5.0),
    ) as target:
        target.write(np.full((1, 2, 2), west, "float32"))
    return path


class TestFileOrigins:
    def test_a_sheet_of_the_store_has_its_provider_dataset_version_and_sum(
        self, tmp_path
    ):
        root = tmp_path / "store"
        build_fixture_store(root)
        [sheet] = [
            path
            for path in (root / PL_SEGMENT).rglob(f"{PL_SHEET}.asc")
            if not {"versions", "full_sheet"} & set(path.parts)
        ]

        origin = file_origin(sheet)

        assert (origin.provider, origin.area_code) == ("GUGIK", PL_SHEET)
        assert origin.dataset is not None
        assert origin.dataset.startswith("pl.gugik.nmt")
        assert origin.sha256 == _digest(sheet)
        # A directory below the root, never a path of this computer
        assert origin.version is not None
        assert origin.version.startswith(f"{PL_SEGMENT}/versions/")
        assert _digest(root / origin.version / sheet.name) == origin.sha256
        assert file_origin(root / origin.version / sheet.name) == origin

    @pytest.mark.parametrize(
        ("written", "provider"),
        [
            ("GUGiK", "GUGIK"),
            ("PGW Wody Polskie", "PGW"),
            ("Copernicus CLMS", "CLMS"),
            ("PGW", "PGW"),
            ("ISRIC", "ISRIC"),
        ],
    )
    def test_a_provider_has_its_id_not_its_name(
        self, tmp_path, monkeypatch, written, provider
    ):
        side = MagicMock(provider=written, sha256="a" * 64, extra={})
        monkeypatch.setattr("kartograf.read_sidecar", lambda path: side)

        assert file_origin(tmp_path / "pgw.gpkg").provider == provider

    def test_a_file_without_metadata_has_its_sum_alone(self, tmp_path):
        file = tmp_path / "kanalizacja.gpkg"
        file.write_bytes(b"siec")

        [origin] = file_origins([file, file])

        assert origin.sha256 == _digest(file)
        assert (origin.provider, origin.dataset, origin.version) == (None, None, None)

    def test_a_vrt_is_made_of_its_files(self, tmp_path):
        tiles = [_tif(tmp_path / "a.tif", 500000.0), _tif(tmp_path / "b.tif", 500010.0)]
        vrt = tmp_path / "mosaic.vrt"
        with rasterio.open(tiles[0]) as source:
            wkt = source.crs.to_wkt()
        bands = "".join(
            f'<SimpleSource><SourceFilename relativeToVRT="1">{tile.name}'
            "</SourceFilename><SourceBand>1</SourceBand>"
            '<SrcRect xOff="0" yOff="0" xSize="2" ySize="2"/>'
            f'<DstRect xOff="{2 * i}" yOff="0" xSize="2" ySize="2"/></SimpleSource>'
            for i, tile in enumerate(tiles)
        )
        vrt.write_text(
            f'<VRTDataset rasterXSize="4" rasterYSize="2"><SRS>{wkt}</SRS>'
            "<GeoTransform>500000, 5, 0, 600000, 0, -5</GeoTransform>"
            f'<VRTRasterBand dataType="Float32" band="1">{bands}</VRTRasterBand>'
            "</VRTDataset>"
        )

        assert sorted(raster_files(vrt)) == tiles
        assert raster_files(tiles[0]) == [tiles[0]]


class TestCommand:
    @pytest.fixture
    def client(self):
        known = {
            "loaded_set": "land_cover",
            "provider": "GUGIK",
            "dataset": "pl.gugik.bdot10k",
            "version": "landcover/pl_bdot10k_gpkg/versions/teryt/2026_0123abcd",
            "area_code": "0207",
            "sha256": "a" * 64,
            # The session of the database may stand in any zone
            "loaded_at": datetime(
                2026, 12, 24, 11, tzinfo=timezone(timedelta(hours=1))
            ),
            "run_id": "r1",
        }
        unknown = {**dict.fromkeys(known), "loaded_set": "streams"}
        session = MagicMock()
        session.execute.return_value.mappings.return_value = [known, unknown]
        app.dependency_overrides[get_db] = lambda: session
        yield TestClient(app)
        app.dependency_overrides.clear()

    def test_it_gives_every_file_and_the_unknown_origin(self, client):
        answer = client.get("/api/v1/provenance/list")

        assert answer.status_code == 200, answer.text
        result = answer.json()["result"]
        assert result["schema"] == "hydrograf-provenance/1"
        provenance = result["provenance"]
        assert provenance["producer"]["tool"] == "hydrograf"
        known, unknown = provenance["inputs"]
        assert known["area_code"] == "0207"
        assert known["loaded_at"] == "2026-12-24T10:00:00Z"
        assert unknown.pop("loaded_set") == "streams"
        assert set(unknown.values()) == {None}


def test_a_moment_is_utc_with_z():
    warsaw = timezone(timedelta(hours=2))

    assert rfc3339(datetime(2026, 7, 1, 1, 30, tzinfo=warsaw)) == "2026-06-30T23:30:00Z"
    assert rfc3339(datetime(2026, 7, 1, tzinfo=UTC)) == "2026-07-01T00:00:00Z"


def test_the_migration_knows_every_loaded_set():
    source = Path(__file__).resolve().parents[2] / "migrations" / "versions"
    text = (source / "011_data_origins.py").read_text(encoding="utf-8")

    assert all(f'"{name}": ' in text for name in LOADED_SETS)
