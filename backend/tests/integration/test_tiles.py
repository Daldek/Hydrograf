"""
Integration tests for the generated tiles and the ``layers thresholds`` command.
"""

import os
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from api.main import app
from core.config import get_settings
from core.database import get_db
from scripts.generate_tiles import write_metadata


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def mock_db_with_tile():
    """Mock database returning non-empty MVT tile data."""
    mock_session = MagicMock()
    # MVT tiles are binary protobuf; use a small fake payload
    fake_tile = b"\x1a\x00"
    row = MagicMock()
    row.__getitem__ = lambda self, idx: fake_tile if idx == 0 else None
    mock_session.execute.return_value.fetchone.return_value = row
    return mock_session


@pytest.fixture
def mock_db_with_thresholds():
    """Mock database returning threshold values."""
    mock_session = MagicMock()

    streams_rows = [MagicMock(), MagicMock(), MagicMock()]
    for r, v in zip(streams_rows, [1000, 10000, 100000], strict=False):
        r.__getitem__ = lambda self, idx, val=v: val if idx == 0 else None

    catchments_rows = [MagicMock(), MagicMock()]
    for r, v in zip(catchments_rows, [1000, 10000], strict=False):
        r.__getitem__ = lambda self, idx, val=v: val if idx == 0 else None

    def execute_side_effect(query, params=None):
        result = MagicMock()
        query_str = str(query)
        if "stream_network" in query_str:
            result.fetchall.return_value = streams_rows
        elif "stream_catchments" in query_str:
            result.fetchall.return_value = catchments_rows
        return result

    mock_session.execute.side_effect = execute_side_effect
    return mock_session


@pytest.mark.parametrize(
    "collection", ["hydrograf-streams-100000", "hydrograf-land-cover"]
)
def test_the_query_of_a_tile_has_a_time_limit(client, mock_db_with_tile, collection):
    app.dependency_overrides[get_db] = lambda: mock_db_with_tile
    path = f"/ogcapi/collections/{collection}/tiles/WebMercatorQuad"
    try:
        # Above the levels of the collection a tile would hold a whole table
        assert client.get(f"{path}/6/21/35").status_code == 204
        mock_db_with_tile.execute.assert_not_called()
        assert client.get(f"{path}/7/42/70").status_code == 200
    finally:
        app.dependency_overrides.clear()

    limit, _ = mock_db_with_tile.execute.call_args_list
    assert "statement_timeout" in str(limit.args[0])


class TestThresholdsEndpoint:
    """Tests for GET /api/v1/layers/thresholds."""

    def test_returns_200(self, client, mock_db_with_thresholds):
        """Test thresholds endpoint returns 200."""
        app.dependency_overrides[get_db] = lambda: mock_db_with_thresholds

        response = client.get("/api/v1/layers/thresholds")

        assert response.status_code == 200
        app.dependency_overrides.clear()

    def test_response_structure(self, client, mock_db_with_thresholds):
        """Test response has streams and catchments keys."""
        app.dependency_overrides[get_db] = lambda: mock_db_with_thresholds

        response = client.get("/api/v1/layers/thresholds")
        data = response.json()["result"]

        assert "streams" in data
        assert "catchments" in data
        assert isinstance(data["streams"], list)
        assert isinstance(data["catchments"], list)
        app.dependency_overrides.clear()

    def test_threshold_values(self, client, mock_db_with_thresholds):
        """Test that returned thresholds match mock data."""
        app.dependency_overrides[get_db] = lambda: mock_db_with_thresholds

        response = client.get("/api/v1/layers/thresholds")
        data = response.json()["result"]

        assert data["streams"] == [1000, 10000, 100000]
        assert data["catchments"] == [1000, 10000]
        app.dependency_overrides.clear()

    def test_empty_thresholds(self, client):
        """Test with database returning no thresholds."""
        mock_session = MagicMock()

        def execute_side_effect(query, params=None):
            result = MagicMock()
            result.fetchall.return_value = []
            return result

        mock_session.execute.side_effect = execute_side_effect
        app.dependency_overrides[get_db] = lambda: mock_session

        response = client.get("/api/v1/layers/thresholds")
        data = response.json()["result"]

        assert response.status_code == 200
        assert data["streams"] == []
        assert data["catchments"] == []
        app.dependency_overrides.clear()

    def test_catchments_table_missing_graceful(self, client):
        """Test graceful handling when stream_catchments table doesn't exist."""
        mock_session = MagicMock()
        call_count = 0

        def execute_side_effect(query, params=None):
            nonlocal call_count
            result = MagicMock()
            call_count += 1
            if call_count == 1:
                # stream_network returns data
                row = MagicMock()
                row.__getitem__ = lambda self, idx: 10000 if idx == 0 else None
                result.fetchall.return_value = [row]
            else:
                # stream_catchments raises
                raise Exception("relation does not exist")
            return result

        mock_session.execute.side_effect = execute_side_effect
        app.dependency_overrides[get_db] = lambda: mock_session

        response = client.get("/api/v1/layers/thresholds")
        data = response.json()["result"]

        assert response.status_code == 200
        assert data["streams"] == [10000]
        assert data["catchments"] == []
        app.dependency_overrides.clear()


class TestPreGeneratedTiles:
    """The OGC API gives the tile the map takes of ``instance/tiles`` (ADR-100)."""

    TILE = (
        "/ogcapi/collections/hydrograf-streams-10000/tiles/WebMercatorQuad/12/1360/2228"
    )

    @pytest.fixture
    def tiles_dir(self, tmp_path, monkeypatch, mock_db_with_tile):
        """The tiles of 10,000 m², one of them, as generate_tiles.py writes them."""
        tile = tmp_path / "streams_10000" / "12" / "2228" / "1360.pbf"
        tile.parent.mkdir(parents=True)
        tile.write_bytes(b"\x1a\x04made")
        write_metadata(tmp_path, [10000])
        monkeypatch.setenv("FRONTEND_TILES_DIR", str(tmp_path))
        get_settings.cache_clear()
        app.dependency_overrides[get_db] = lambda: mock_db_with_tile
        yield tmp_path
        app.dependency_overrides.clear()
        monkeypatch.undo()
        get_settings.cache_clear()

    def test_the_tile_is_the_file(self, client, tiles_dir):
        response = client.get(self.TILE)

        assert response.content == b"\x1a\x04made"
        assert response.headers["content-type"] == "application/vnd.mapbox-vector-tile"
        # A new run replaces the file, so it is not kept for long
        assert response.headers["cache-control"] == "public, max-age=3600"

    def test_no_file_is_no_content_and_never_the_database_s_tile(
        self, client, tiles_dir
    ):
        response = client.get(self.TILE.replace("/1360/", "/1361/"))

        assert (response.status_code, response.content) == (204, b"")

    @pytest.mark.parametrize("collection", ["streams-100000", "land-cover"])
    def test_what_was_not_generated_comes_of_the_database(
        self, client, tiles_dir, collection
    ):
        response = client.get(self.TILE.replace("streams-10000", collection))

        assert response.content == b"\x1a\x00"

    def test_a_new_run_is_seen_without_a_restart(self, client, tiles_dir):
        assert client.get(self.TILE).content == b"\x1a\x04made"

        metadata = write_metadata(tiles_dir, [])
        os.utime(metadata, ns=(1, 1))

        assert client.get(self.TILE).content == b"\x1a\x00"
