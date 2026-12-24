"""
Integration tests for ``hydrograph generate``, run as a job (ADR-091).

The full path (no ``morphometry``) delineates the watershed with the code of
``GET /api/v1/watershed/delineate``; the tests mock:
- loaded_catchment_graph() -> CatchmentGraph with traverse/aggregate
- get_stream_info_by_segment_idx() -> stream segment dict
- merge_catchment_boundaries() -> MultiPolygon boundary
- get_segment_outlet() -> outlet coordinates
- build_morph_dict_from_graph() -> morphometric dict for Hydrolog
- get_land_cover_for_boundary() -> None (the CN of the morphometry)
- build_hsg_stats() -> None (no soil groups)
- DB session for precipitation query (IDW interpolation)
"""

from typing import Any
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
from fastapi.testclient import TestClient
from shapely.geometry import MultiPolygon, Polygon

from api.main import app
from core.attribution import SOILGRIDS_SOURCE
from core.database import get_db
from models.schemas import HsgCategory, HsgStats
from tests.job_runner import run_job

# Module paths for patching: the hydrograph merges the boundary of the sub-catchments
# the delineation selects, and the delineation builds the watershed
_HG = "api.endpoints.hydrograph"
_WS = "api.endpoints.watershed"


# ---------------------------------------------------------------------------
# Shared fixtures
# ---------------------------------------------------------------------------


def _make_boundary() -> MultiPolygon:
    """Create a small MultiPolygon boundary (~10 km2) in PL-1992 coords."""
    # Approx 3.16 km x 3.16 km square -> ~10 km2
    poly = Polygon(
        [
            (639000, 486000),
            (642160, 486000),
            (642160, 489160),
            (639000, 489160),
            (639000, 486000),
        ]
    )
    return MultiPolygon([poly])


def _make_morph_dict(cn: int | None = 75) -> dict[str, Any]:
    """
    Build a morph dict compatible with WatershedParameters.from_dict()
    and MorphometricParameters schema.
    """
    return {
        "area_km2": 10.0,
        "perimeter_km": 20.0,
        "length_km": 5.0,
        "elevation_min_m": 120.0,
        "elevation_max_m": 190.0,
        "elevation_mean_m": 155.0,
        "mean_slope_m_per_m": 0.04,
        "channel_length_km": 6.5,
        "channel_slope_m_per_m": 0.0108,
        "length_to_centroid_km": 3.5,
        # The longest flow path and its overland segment (ADR-070), the inputs of tc
        "hydraulic_length_km": 7.0,
        "flow_path_length_km": 7.0,
        "flow_path_slope_m_per_m": 0.01,
        "flow_path_equal_area_slope_m_per_m": 0.007,
        "overland_length_km": 0.2,
        "overland_slope_m_per_m": 0.05,
        "cn": cn,
        "source": "Hydrograf",
        "crs": "EPSG:2180",
        # Shape indices
        "compactness_coefficient": None,
        "circularity_ratio": None,
        "elongation_ratio": None,
        "form_factor": None,
        "mean_width_km": None,
        # Relief indices
        "relief_ratio": None,
        "hypsometric_integral": None,
        # Drainage network indices
        "drainage_density_km_per_km2": None,
        "stream_frequency_per_km2": None,
        "ruggedness_number": None,
        "max_strahler_order": None,
    }


def _make_mock_cg():
    """Create a mock CatchmentGraph with valid traversal results."""
    cg = MagicMock()
    cg.loaded = True
    cg._segment_idx = np.array([10, 11, 12], dtype=np.int32)
    cg.find_catchment_at_point.return_value = 0
    cg.traverse_upstream.return_value = np.array([0, 1, 2])
    cg.get_segment_indices.return_value = [10, 11, 12]
    cg.aggregate_stats.return_value = {
        "area_km2": 10.0,
        "elevation_min_m": 120.0,
        "elevation_max_m": 190.0,
        "elevation_mean_m": 155.0,
        "mean_slope_m_per_m": 0.04,
        "stream_length_km": 6.5,
        "drainage_density_km_per_km2": 0.65,
        "stream_frequency_per_km2": 0.3,
        "max_strahler_order": 3,
    }
    return cg


def _make_segment_dict() -> dict[str, Any]:
    """Return a segment dict as from find_nearest_stream_segment."""
    return {
        "segment_idx": 10,
        "strahler_order": 3,
        "length_m": 1200.0,
        "upstream_area_km2": 10.0,
        "downstream_x": 639139.0,
        "downstream_y": 486706.0,
    }


def _make_precip_db_mock():
    """
    Create a mock DB session whose PMAXTP grid is one point with 45.0 mm
    for any precipitation_data query.
    """
    mock_session = MagicMock()
    grid_point = MagicMock(x=639139.0, y=486706.0, precipitation_mm=45.0)

    def execute_side_effect(query, params=None):
        result = MagicMock()
        query_str = str(query)
        if "precipitation_data" in query_str:
            result.fetchall.return_value = [grid_point]
        else:
            result.fetchone.return_value = None
            result.fetchall.return_value = []
        return result

    mock_session.execute.side_effect = execute_side_effect
    return mock_session


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


# ---------------------------------------------------------------------------
# Patch context manager for the "happy path" (successful generation)
# ---------------------------------------------------------------------------


def _patch_happy_path(cn: int | None = 75):
    """
    Return a stack of patches for a successful hydrograph generation.

    Patches the external functions the delineation of the full path calls, plus
    the DB override for precipitation.
    """
    boundary = _make_boundary()
    morph = _make_morph_dict(cn)
    mock_cg = _make_mock_cg()
    segment = _make_segment_dict()

    patches = {
        "cg": patch(f"{_WS}.loaded_catchment_graph", return_value=mock_cg),
        "seg": patch(f"{_WS}.get_stream_info_by_segment_idx", return_value=segment),
        "merge": patch(f"{_HG}.merge_catchment_boundaries", return_value=boundary),
        "outlet": patch(
            f"{_WS}.get_segment_outlet",
            return_value={"x": 639139.0, "y": 486706.0},
        ),
        "morph": patch(f"{_WS}.build_morph_dict_from_graph", return_value=morph),
        "lc": patch("core.land_cover.get_land_cover_for_boundary", return_value=None),
        "hsg": patch(f"{_WS}.build_hsg_stats", return_value=None),
    }
    return patches


class _HappyPathContext:
    """Context manager that activates all happy-path patches at once."""

    def __init__(self, cn: int | None = 75):
        self._patches = _patch_happy_path(cn)
        self._mocks: dict[str, MagicMock] = {}

    def __enter__(self):
        for key, p in self._patches.items():
            self._mocks[key] = p.start()
        return self._mocks

    def __exit__(self, *args):
        for p in self._patches.values():
            p.stop()


# ---------------------------------------------------------------------------
# TestGenerateHydrographEndpoint
# ---------------------------------------------------------------------------


class TestGenerateHydrographEndpoint:
    """Tests for the job of ``hydrograph generate`` (POST /api/v1/jobs)."""

    # Default request payload used across most tests
    _DEFAULT_PAYLOAD = {
        "latitude": 52.23,
        "longitude": 21.01,
        "duration": "1h",
        "probability": 10,
    }

    def _post(self, client, payload=None):
        return run_job(client, "hydrograph generate", payload or self._DEFAULT_PAYLOAD)

    # ---- 1. test_success_returns_200 ----

    def test_success_returns_200(self, client):
        """Test successful hydrograph generation returns 200."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        try:
            with _HappyPathContext():
                response = self._post(client)
            assert response.status_code == 200
        finally:
            app.dependency_overrides.clear()

    # ---- 2. test_response_structure ----

    def test_response_structure(self, client):
        """Test response has correct top-level keys."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        try:
            with _HappyPathContext():
                response = self._post(client)

            data = response.json()["result"]
            assert "watershed" in data
            assert "precipitation" in data
            assert "hydrograph" in data
            assert "water_balance" in data
            assert "metadata" in data
        finally:
            app.dependency_overrides.clear()

    # ---- 3. test_hydrograph_data_structure ----

    def test_hydrograph_data_structure(self, client):
        """Test hydrograph data has correct structure."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        try:
            with _HappyPathContext():
                response = self._post(client)

            data = response.json()["result"]
            hydro = data["hydrograph"]

            assert "times_min" in hydro
            assert "discharge_m3s" in hydro
            assert "peak_discharge_m3s" in hydro
            assert "time_to_peak_min" in hydro
            assert "total_volume_m3" in hydro

            assert len(hydro["times_min"]) > 0
            assert len(hydro["discharge_m3s"]) > 0
            assert hydro["peak_discharge_m3s"] > 0
            assert hydro["time_to_peak_min"] > 0
            assert hydro["total_volume_m3"] > 0
        finally:
            app.dependency_overrides.clear()

    def test_handoff_carries_the_area_the_hydrograph_used(self, client):
        """The graph's unrounded area, not the morphometry's 0.01 km2, is handed off."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        try:
            with _HappyPathContext() as mocks:
                stats = mocks["cg"].return_value.aggregate_stats.return_value
                stats["area_km2"] = 10.004321
                small = self._post(client).json()["result"]
                stats["area_km2"] = 10.0
                rounded = self._post(client).json()["result"]

            watershed = small["handoff"]["payload"]["nodes"][0]["watershed"]
            assert watershed["area_km2"] == 10.004321
            volume = small["handoff"]["result"]["total_volume_m3"]
            assert volume == pytest.approx(
                rounded["handoff"]["result"]["total_volume_m3"] * 1.0004321
            )
        finally:
            app.dependency_overrides.clear()

    # ---- 4. test_water_balance_structure ----

    def test_water_balance_structure(self, client):
        """Test water balance data has correct structure (CN=75 default)."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        try:
            with _HappyPathContext():
                response = self._post(client)

            data = response.json()["result"]
            wb = data["water_balance"]

            assert "total_precip_mm" in wb
            assert "total_effective_mm" in wb
            assert "runoff_coefficient" in wb
            assert "cn_used" in wb
            assert "retention_mm" in wb
            assert "initial_abstraction_mm" in wb

            assert wb["cn_used"] == 75  # of the morphometry
            assert 0 <= wb["runoff_coefficient"] <= 1
        finally:
            app.dependency_overrides.clear()

    # ---- 5. test_metadata_structure ----

    def test_metadata_structure(self, client):
        """Test metadata has correct structure and defaults."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        try:
            with _HappyPathContext():
                response = self._post(client)

            data = response.json()["result"]
            meta = data["metadata"]

            assert "tc_min" in meta
            assert "tc_method" in meta
            assert "hyetograph_type" in meta
            assert "uh_model" in meta

            assert meta["tc_min"] > 0
            assert meta["tc_method"] == "nrcs"
            assert meta["hyetograph_type"] == "beta"
            assert meta["uh_model"] == "scs"
        finally:
            app.dependency_overrides.clear()

    # ---- 6. test_morphometry_in_response ----

    def test_morphometry_in_response(self, client):
        """Test that morphometry is included in watershed response."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        try:
            with _HappyPathContext():
                response = self._post(client)

            data = response.json()["result"]
            morph = data["watershed"]["morphometry"]

            assert morph is not None
            assert morph["area_km2"] > 0
            assert morph["perimeter_km"] > 0
            assert morph["length_km"] > 0
            assert morph["elevation_min_m"] < morph["elevation_max_m"]
            assert morph["source"] == "Hydrograf"
            assert morph["crs"] == "EPSG:2180"
        finally:
            app.dependency_overrides.clear()

    def test_a_watershed_without_a_cn_is_refused(self, client):
        """No land cover or no soil groups: no curve number is assumed (ADR-097)."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db
        try:
            with _HappyPathContext(cn=None):
                response = self._post(client)

            assert response.status_code == 404, response.text
            assert response.json()["code"] == "no_data"
            assert response.json()["details"]["reason"] == "cn_missing"
        finally:
            app.dependency_overrides.clear()

    # ---- 6a. test_lutz_uses_the_land_cover_of_the_watershed ----

    def test_lutz_uses_the_land_cover_of_the_watershed(self, client):
        """Nash by Lutz takes W and U from the land cover of the delineation."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db
        land_cover = {
            "categories": [],
            "total_area_m2": 10_000_000.0,
            "weighted_cn": 70.0,
            "weighted_imperviousness": 0.08,
            "forest_pct": 40.0,
            "urban_pct": 5.0,
            "hsg_assumed_pct": 0.0,
        }
        payload = {
            **self._DEFAULT_PAYLOAD,
            "uh_model": "nash",
            "nash_estimation": "from_lutz",
        }

        try:
            with _HappyPathContext() as mocks:
                mocks["lc"].return_value = land_cover
                response = self._post(client, payload)

            assert response.status_code == 200, response.text
            data = response.json()["result"]
            meta = data["metadata"]
            morph = data["watershed"]["morphometry"]
            handed = data["handoff"]["payload"]["nodes"][0]["watershed"]
            assert (meta["nash_forest_pct"], meta["nash_urban_pct"]) == (40.0, 5.0)
            assert (morph["forest_pct"], morph["urban_pct"]) == (40.0, 5.0)
            assert (handed["forest_pct"], handed["urban_pct"]) == (40.0, 5.0)
        finally:
            app.dependency_overrides.clear()

    # ---- 6b. test_full_path_lines_are_those_of_its_delineation ----

    @pytest.mark.parametrize("with_soil_groups", [True, False])
    def test_full_path_lines_are_those_of_its_delineation(
        self, client, with_soil_groups
    ):
        """The soil groups of the delineated watershed give SG, as the delineation."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db
        soil_groups = HsgStats(
            categories=[HsgCategory(group="B", percentage=100.0, area_m2=1e7)],
            dominant_group="B",
        )

        try:
            with _HappyPathContext() as mocks:
                mocks["hsg"].return_value = soil_groups if with_soil_groups else None
                response = self._post(client)

            assert response.status_code == 200, response.text
            data = response.json()["result"]
            assert (SOILGRIDS_SOURCE in data["attribution"]) == with_soil_groups
            assert data["handoff"]["attribution"] == data["attribution"]
        finally:
            app.dependency_overrides.clear()

    # ---- 7. test_no_stream_returns_404 ----

    def test_no_stream_returns_404(self, client):
        """Test that missing catchment returns 404."""
        mock_db = MagicMock()
        app.dependency_overrides[get_db] = lambda: mock_db

        mock_cg = MagicMock()
        mock_cg.loaded = True
        mock_cg.find_catchment_at_point.side_effect = ValueError(
            "Nie znaleziono zlewni cząstkowej"
        )

        try:
            with patch(f"{_WS}.loaded_catchment_graph", return_value=mock_cg):
                response = self._post(
                    client,
                    {
                        "latitude": 52.0,
                        "longitude": 21.0,
                        "duration": "1h",
                        "probability": 10,
                    },
                )

            assert response.status_code == 404
            assert response.json()["code"] == "not_found"
            assert response.json()["details"]["reason"] == "no_catchment_at_point"
        finally:
            app.dependency_overrides.clear()

    # ---- 8. test_area_too_large_returns_422 ----

    def test_area_too_large_returns_422(self, client):
        """A watershed > 250 km2 is unsupported (422) before its boundary is merged."""
        mock_db = MagicMock()
        app.dependency_overrides[get_db] = lambda: mock_db

        # CatchmentGraph that reports 300 km2
        mock_cg = _make_mock_cg()
        mock_cg.aggregate_stats.return_value = {
            "area_km2": 300.0,
            "elevation_min_m": 100.0,
            "elevation_max_m": 250.0,
            "elevation_mean_m": 175.0,
            "mean_slope_m_per_m": 0.03,
            "stream_length_km": 20.0,
        }

        try:
            with (
                patch(f"{_WS}.loaded_catchment_graph", return_value=mock_cg),
                patch(f"{_HG}.merge_catchment_boundaries") as merge,
            ):
                response = self._post(client)

            assert response.status_code == 422
            problem = response.json()
            assert problem["code"] == "unsupported"
            assert problem["details"]["limit_km2"] == 250
            assert problem["details"]["area_km2"] == 300.0
            merge.assert_not_called()
        finally:
            app.dependency_overrides.clear()

    # ---- 8a. test_full_path_merges_from_a_coarser_threshold_above_300 ----

    def test_full_path_merges_from_a_coarser_threshold_above_300(self, client):
        """Above 300 sub-catchments at 1 ha the boundary is merged from a coarser
        threshold, as the delineation cascades (E5b-04: the merge of thousands of
        1 ha sub-catchments took minutes)."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db
        fine = list(range(1, 302))  # 301 sub-catchments at 10 000 m2
        coarse = [7, 8]

        try:
            with _HappyPathContext() as mocks:
                cg = mocks["cg"].return_value
                cg.thresholds_m2.return_value = [10_000, 100_000]
                cg.find_catchment_at_point.side_effect = lambda x, y, threshold, db: (
                    0 if threshold == 10_000 else 5
                )
                cg.get_segment_indices.side_effect = lambda upstream, threshold: (
                    fine if threshold == 10_000 else coarse
                )
                response = self._post(client)

            assert response.status_code == 200, response.text
            mocks["merge"].assert_called_once_with(coarse, 100_000, mock_db)
        finally:
            app.dependency_overrides.clear()

    # ---- 9. test_invalid_duration_returns_400 ----

    def test_invalid_duration_returns_400(self, client):
        """Test that invalid duration returns 400 (Pydantic validation)."""
        response = self._post(
            client,
            {
                "latitude": 52.23,
                "longitude": 21.01,
                "duration": "96h",  # Invalid
                "probability": 10,
            },
        )

        assert response.status_code == 400

    # ---- 10. test_invalid_probability_returns_400 ----

    def test_invalid_probability_returns_400(self, client):
        """Test that invalid probability returns 400."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        try:
            with _HappyPathContext():
                response = self._post(
                    client,
                    {
                        "latitude": 52.23,
                        "longitude": 21.01,
                        "duration": "1h",
                        "probability": 15,  # Invalid (not in 1,2,5,10,20,50)
                    },
                )

            assert response.status_code == 400
        finally:
            app.dependency_overrides.clear()

    # ---- 11. test_valid_durations ----

    def test_valid_durations(self, client):
        """Test all valid duration values produce 200."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        valid_durations = [
            "5min",
            "10min",
            "15min",
            "30min",
            "45min",
            "1h",
            "1.5h",
            "2h",
            "3h",
            "6h",
            "12h",
            "18h",
            "24h",
            "36h",
            "48h",
            "72h",
        ]

        try:
            with _HappyPathContext():
                for duration in valid_durations:
                    response = self._post(
                        client,
                        {
                            "latitude": 52.23,
                            "longitude": 21.01,
                            "duration": duration,
                            "probability": 10,
                        },
                    )
                    assert response.status_code == 200, (
                        f"Failed for duration={duration}"
                    )
        finally:
            app.dependency_overrides.clear()

    # ---- 12. test_valid_probabilities ----

    def test_valid_probabilities(self, client):
        """Test all valid probability values produce 200."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        valid_probabilities = [1, 2, 5, 10, 20, 50]

        try:
            with _HappyPathContext():
                for prob in valid_probabilities:
                    response = self._post(
                        client,
                        {
                            "latitude": 52.23,
                            "longitude": 21.01,
                            "duration": "1h",
                            "probability": prob,
                        },
                    )
                    assert response.status_code == 200, f"Failed for probability={prob}"
        finally:
            app.dependency_overrides.clear()

    # ---- 13. test_different_tc_methods ----

    def test_different_tc_methods(self, client):
        """Test different time of concentration methods."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        methods = ["kirpich", "nrcs", "giandotti"]

        try:
            with _HappyPathContext():
                for method in methods:
                    response = self._post(
                        client,
                        {
                            "latitude": 52.23,
                            "longitude": 21.01,
                            "duration": "1h",
                            "probability": 10,
                            "tc_method": method,
                        },
                    )
                    assert response.status_code == 200, f"Failed for tc_method={method}"
                    assert response.json()["result"]["metadata"]["tc_method"] == method
        finally:
            app.dependency_overrides.clear()

    # ---- 14. test_different_hyetograph_types ----

    def test_different_hyetograph_types(self, client):
        """Test different hyetograph types."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        types = ["beta", "block", "euler_ii"]

        try:
            with _HappyPathContext():
                for htype in types:
                    response = self._post(
                        client,
                        {
                            "latitude": 52.23,
                            "longitude": 21.01,
                            "duration": "1h",
                            "probability": 10,
                            "hyetograph_type": htype,
                        },
                    )
                    assert response.status_code == 200, (
                        f"Failed for hyetograph_type={htype}"
                    )
                    result = response.json()["result"]
                    assert result["metadata"]["hyetograph_type"] == htype
        finally:
            app.dependency_overrides.clear()

    # ---- 15. test_custom_timestep ----

    def test_custom_timestep(self, client):
        """Test custom timestep parameter."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        try:
            with _HappyPathContext():
                response = self._post(
                    client,
                    {
                        "latitude": 52.23,
                        "longitude": 21.01,
                        "duration": "1h",
                        "probability": 10,
                        "timestep_min": 10.0,
                    },
                )

            assert response.status_code == 200
            data = response.json()["result"]
            assert data["precipitation"]["timestep_min"] == 10.0
        finally:
            app.dependency_overrides.clear()

    # ---- 16. test_precipitation_info_structure ----

    def test_precipitation_info_structure(self, client):
        """Test precipitation info has correct structure and values."""
        mock_db = _make_precip_db_mock()
        app.dependency_overrides[get_db] = lambda: mock_db

        try:
            with _HappyPathContext():
                response = self._post(client)

            data = response.json()["result"]
            precip = data["precipitation"]

            assert precip["total_mm"] == 45.0  # Mocked value
            assert precip["duration_min"] == 60.0
            assert precip["probability_percent"] == 10
            assert precip["timestep_min"] == 5.0
            assert len(precip["times_min"]) > 0
            assert len(precip["intensities_mm"]) > 0
        finally:
            app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# TestSynchronousRoute: the long command is served only as a job (AGI-6.10)
# ---------------------------------------------------------------------------


class TestSynchronousRoute:
    """Tests for POST /api/v1/hydrograph/generate."""

    URL = "/api/v1/hydrograph/generate"

    def test_valid_body_is_refused_as_run_as_job(self, client):
        """A valid body gets 409: the command runs only as a job."""
        with patch(f"{_HG}.point_depth") as depth:
            response = client.post(
                self.URL, json=TestGenerateHydrographEndpoint._DEFAULT_PAYLOAD
            )

        assert response.status_code == 409
        assert response.headers["content-type"] == "application/problem+json"
        problem = response.json()
        assert problem["code"] == "conflict"
        assert problem["details"]["reason"] == "run_as_job"
        assert problem["command"] == "hydrograph generate"
        depth.assert_not_called()

    def test_invalid_body_is_400_naming_the_field(self, client):
        """The route still checks the body: the problem points into it."""
        response = client.post(
            self.URL,
            json={**TestGenerateHydrographEndpoint._DEFAULT_PAYLOAD, "duration": "96h"},
        )

        assert response.status_code == 400
        problem = response.json()
        assert problem["code"] == "validation_error"
        assert problem["details"]["fields"] == ["/body/duration"]
        assert problem["command"] == "hydrograph generate"


# ---------------------------------------------------------------------------
# TestScenariosEndpoint (no DB or watershed dependency)
# ---------------------------------------------------------------------------


class TestScenariosEndpoint:
    """Tests for GET /api/v1/hydrograph/scenarios."""

    URL = "/api/v1/hydrograph/scenarios"

    def test_scenarios_returns_200(self, client):
        """Test scenarios endpoint returns 200."""
        response = client.get(self.URL)
        assert response.status_code == 200
        assert response.json()["command"] == "hydrograph scenarios"
        assert response.json()["result"]["schema"] == "hydrograf-scenarios/1"

    def test_scenarios_response_structure(self, client):
        """Test scenarios response has correct structure."""
        response = client.get(self.URL)
        data = response.json()["result"]

        assert "durations" in data
        assert "probabilities" in data
        assert "tc_methods" in data
        assert "hyetograph_types" in data
        assert "area_limit_km2" in data

    def test_scenarios_valid_durations(self, client):
        """Test scenarios returns valid durations."""
        response = client.get(self.URL)
        data = response.json()["result"]

        expected = [
            "5min",
            "10min",
            "15min",
            "30min",
            "45min",
            "1h",
            "1.5h",
            "2h",
            "3h",
            "6h",
            "12h",
            "18h",
            "24h",
            "36h",
            "48h",
            "72h",
        ]
        assert data["durations"] == expected

    def test_scenarios_valid_probabilities(self, client):
        """Test scenarios returns valid probabilities."""
        response = client.get(self.URL)
        data = response.json()["result"]

        assert len(data["probabilities"]) == 27
        assert data["probabilities"][0] == 0.01
        assert data["probabilities"][-1] == 99.9

    def test_scenarios_area_limit(self, client):
        """Test scenarios returns area limit."""
        response = client.get(self.URL)
        data = response.json()["result"]

        assert data["area_limit_km2"] == 250.0
