"""
Tests for hydrograph request options: the user's design depth and its duration, AMC,
fractional CN, own rainfall series, the areal reduction factor, and the public layer
availability endpoint.

The fast path (pre-computed morphometry in the request) is used so no
watershed delineation is needed. ``hydrograph generate`` runs as a job (ADR-091), so
its invalid options are named under ``/body/options``.
"""

import json
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from api.endpoints.hydrograph import _custom_hyetograph, _design_storm
from api.main import app
from core.config import get_settings
from core.database import get_db
from core.errors import InvalidRequestError
from core.precipitation import record_envelope_mm
from models.schemas import (
    CUSTOM_PRECIPITATION_MAX_STEPS,
    CustomPrecipitation,
    HydrographRequest,
)
from tests.job_runner import run_job


def _morphometry(cn: float = 72.0) -> dict[str, Any]:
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
        "flow_path_length_km": 7.0,
        "flow_path_slope_m_per_m": 0.01,
        "length_to_centroid_km": 3.5,
        "imperviousness": 0.1,
        "cn": cn,
    }


def _request(**overrides) -> dict[str, Any]:
    body = {
        "latitude": 51.0,
        "longitude": 16.05,
        "precipitation_mm": 45.0,
        "duration_min": 60,
        "morphometry": _morphometry(),
    }
    body.update(overrides)
    return body


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = lambda: MagicMock()
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Schema validation
# ---------------------------------------------------------------------------


class TestCustomPrecipitationSchema:
    @pytest.mark.parametrize(
        ("payload", "fragment"),
        [
            ({"timestep_min": 10, "depths_mm": []}, "co najmniej jedną"),
            ({"timestep_min": 10, "depths_mm": [1.0, -0.5]}, "krok 2"),
            ({"timestep_min": 0, "depths_mm": [1.0]}, "większy od 0"),
            ({"timestep_min": -5, "depths_mm": [1.0]}, "większy od 0"),
            ({"timestep_min": 1441, "depths_mm": [1.0]}, "1440"),
            ({"timestep_min": 10, "depths_mm": [0.0, 0.0]}, "Suma opadu"),
            (
                {
                    "timestep_min": 1,
                    "depths_mm": [1.0] * (CUSTOM_PRECIPITATION_MAX_STEPS + 1),
                },
                "najwyżej",
            ),
        ],
    )
    def test_invalid_series_rejected_with_polish_message(self, payload, fragment):
        with pytest.raises(ValidationError) as exc:
            CustomPrecipitation(**payload)
        assert fragment in str(exc.value)

    def test_series_at_limits_accepted(self):
        series = CustomPrecipitation(
            timestep_min=0.5,
            depths_mm=[0.0] * (CUSTOM_PRECIPITATION_MAX_STEPS - 1) + [0.1],
        )
        assert len(series.depths_mm) == CUSTOM_PRECIPITATION_MAX_STEPS


class TestHydrographRequestSchema:
    def test_amc_defaults_to_ii_and_rejects_unknown(self):
        assert HydrographRequest(**_request()).amc == "II"
        with pytest.raises(ValidationError):
            HydrographRequest(**_request(amc="IV"))

    @pytest.mark.parametrize(
        "given",
        [
            {"morphometry": {**_morphometry(), "mean_slope_percent": 2.0}},
            {
                "custom_precipitation": {
                    "timestep_min": 10,
                    "depths_mm": [1.0],
                    "unit": "cm",
                }
            },
        ],
        ids=["morphometry", "custom_precipitation"],
    )
    def test_a_field_it_does_not_have_is_refused_and_not_ignored(self, given):
        with pytest.raises(ValidationError, match="Extra inputs are not permitted"):
            HydrographRequest(**_request(**given))

    def test_morphometry_accepts_fractional_cn(self):
        req = HydrographRequest(**_request(morphometry=_morphometry(cn=72.5)))
        assert req.morphometry.cn == 72.5


def test_custom_hyetograph_uses_interval_end_times():
    result = _custom_hyetograph([1.0, 4.0, 2.5], 10.0)
    assert result.times_min.tolist() == [10.0, 20.0, 30.0]
    assert result.total_mm == pytest.approx(7.5)
    assert result.duration_min == 30.0
    assert result.timestep_min == 10.0


class TestWholeSteps:
    """The design storm is a whole number of time steps (Hydrolog ADR-0046)."""

    @pytest.mark.parametrize(
        ("duration_min", "timestep_min"),
        [(45, 10.0), (5, 10.0)],
        ids=["45-min-by-10", "shorter-than-a-step"],
    )
    def test_a_duration_of_no_whole_number_of_steps_is_refused(
        self, duration_min, timestep_min
    ):
        request = HydrographRequest(
            **_request(duration_min=duration_min, timestep_min=timestep_min)
        )

        with pytest.raises(InvalidRequestError) as refused:
            _design_storm(request)

        assert refused.value.code == "validation_error"
        assert refused.value.details == {
            "reason": "not_multiple",
            "duration_min": duration_min,
            "timestep_min": timestep_min,
        }

    @pytest.mark.parametrize(
        ("duration_min", "timestep_min"),
        # 0.1 * 3 * 100 is 30.000000000000004: still three steps of 10 min
        [(45, 15.0), (0.1 * 3 * 100, 10.0)],
        ids=["45-min-by-15", "rounding-error-of-30-min"],
    )
    def test_a_duration_of_whole_steps_is_the_storms(self, duration_min, timestep_min):
        request = HydrographRequest(
            **_request(duration_min=duration_min, timestep_min=timestep_min)
        )

        assert _design_storm(request) == (duration_min, 45.0)


# ---------------------------------------------------------------------------
# Endpoint behaviour
# ---------------------------------------------------------------------------


def _post(client, body) -> dict[str, Any]:
    response = run_job(client, "hydrograph generate", body)
    assert response.status_code == 200, response.text
    data: dict[str, Any] = response.json()["result"]
    return data


def _refusal(response) -> dict[str, Any]:
    """The problem of a request refused as invalid."""
    assert response.status_code == 400, response.text
    problem: dict[str, Any] = response.json()
    assert problem["code"] == "validation_error"
    return problem


def _scenarios(client) -> dict[str, Any]:
    response = client.get("/api/v1/hydrograph/scenarios")
    assert response.status_code == 200, response.text
    scenarios: dict[str, Any] = response.json()["result"]
    return scenarios


def _area_limit_km2(client) -> float:
    limit: float = _scenarios(client)["area_limit_km2"]
    return limit


class TestDesignDepth:
    """The design depth P [mm] of a duration D [min] the user enters (ADR-099)."""

    @pytest.mark.parametrize("depth_mm", [0, -5.0])
    def test_a_depth_not_above_0_is_refused(self, client, depth_mm):
        response = run_job(
            client, "hydrograph generate", _request(precipitation_mm=depth_mm)
        )

        problem = _refusal(response)
        assert problem["details"]["fields"] == ["/body/options/precipitation_mm"]
        assert problem["errors"][0]["type"] == "greater_than"

    @pytest.mark.parametrize("field", ["precipitation_mm", "duration_min"])
    @pytest.mark.parametrize("value", [float("nan"), float("inf")])
    def test_a_non_finite_depth_or_duration_is_refused(self, client, field, value):
        job = {"command": "hydrograph generate", "options": _request(**{field: value})}

        response = client.post(
            "/api/v1/jobs",
            content=json.dumps(job),  # NaN, Infinity
            headers={"Content-Type": "application/json"},
        )

        problem = _refusal(response)
        assert problem["details"]["fields"] == [f"/body/options/{field}"]

    @pytest.mark.parametrize("duration_min", [0, -60])
    def test_a_duration_not_above_0_is_refused(self, client, duration_min):
        response = run_job(
            client, "hydrograph generate", _request(duration_min=duration_min)
        )

        problem = _refusal(response)
        assert problem["details"]["fields"] == ["/body/options/duration_min"]

    def test_the_published_longest_duration_is_computed_and_a_longer_refused(
        self, client
    ):
        longest_min = _scenarios(client)["max_duration_min"]

        data = _post(
            client,
            _request(precipitation_mm=300.0, duration_min=longest_min, timestep_min=30),
        )
        response = run_job(
            client, "hydrograph generate", _request(duration_min=longest_min + 1)
        )

        assert longest_min == 72 * 60
        precip = data["precipitation"]
        assert precip["duration_min"] == longest_min
        assert precip["total_mm"] == 300.0
        assert data["water_balance"]["total_precip_mm"] == 300.0
        problem = _refusal(response)
        assert problem["details"]["fields"] == ["/body/options/duration_min"]

    @pytest.mark.parametrize(
        ("duration_min", "timestep_min", "envelope"),
        [(60, 5.0, "422 mm"), (5, 1.0, "130 mm")],
        ids=["1-h", "5-min"],
    )
    def test_a_depth_at_the_envelope_is_computed_and_above_it_refused(
        self, client, duration_min, timestep_min, envelope
    ):
        limit_mm = record_envelope_mm(duration_min)
        at_limit = _request(
            precipitation_mm=limit_mm,
            duration_min=duration_min,
            timestep_min=timestep_min,
        )

        data = _post(client, at_limit)
        response = run_job(
            client,
            "hydrograph generate",
            {**at_limit, "precipitation_mm": limit_mm + 0.01},
            headers={"Accept-Language": "pl"},
        )

        assert data["precipitation"]["design_depth_mm"] == limit_mm
        problem = _refusal(response)
        assert problem["details"]["fields"] == ["/body/options/precipitation_mm"]
        # The Polish message names the envelope of the duration
        assert envelope in problem["errors"][0]["message"]

    @pytest.mark.parametrize(
        "given",
        [
            {"precipitation_mm": 45.0},
            {"duration_min": 60},
        ],
        ids=["depth-without-duration", "duration-without-depth"],
    )
    def test_a_depth_and_its_duration_come_together(self, client, given):
        body = {
            "latitude": 51.0,
            "longitude": 16.05,
            "morphometry": _morphometry(),
            **given,
        }

        response = run_job(
            client, "hydrograph generate", body, headers={"Accept-Language": "pl"}
        )

        problem = _refusal(response)
        assert problem["details"]["fields"] == ["/body/options"]
        (error,) = problem["errors"]
        # The message names what to give instead
        for name in ("precipitation_mm", "duration_min", "custom_precipitation"):
            assert name in error["message"]

    def test_euler_ii_is_refused(self, client):
        """Euler II needs a depth-duration curve, which a single depth does not give."""
        response = run_job(
            client, "hydrograph generate", _request(hyetograph_type="euler_ii")
        )

        problem = _refusal(response)
        assert problem["details"]["fields"] == ["/body/options/hyetograph_type"]


class TestAmc:
    def test_amc_changes_cn_and_effective_rainfall(self, client):
        results = {amc: _post(client, _request(amc=amc)) for amc in ("I", "II", "III")}
        cn = {amc: r["water_balance"]["cn_used"] for amc, r in results.items()}
        pe = {
            amc: r["water_balance"]["total_effective_mm"] for amc, r in results.items()
        }

        assert cn["II"] == 72.0
        assert cn["I"] < cn["II"] < cn["III"]
        assert pe["I"] < pe["II"] < pe["III"]
        for amc, r in results.items():
            assert r["metadata"]["amc"] == amc

    def test_nash_urban_regression_uses_amc_adjusted_cn(self, client):
        data = _post(
            client,
            _request(
                amc="III",
                uh_model="nash",
                nash_estimation="from_urban_regression",
            ),
        )
        # The regression input must be the event's effective rainfall
        assert data["metadata"]["nash_effective_precip_mm"] == pytest.approx(
            data["water_balance"]["total_effective_mm"], abs=0.01
        )


def test_fractional_cn_is_used_as_given(client):
    data = _post(client, _request(morphometry=_morphometry(cn=72.5)))
    assert data["water_balance"]["cn_used"] == 72.5
    # S = 25400 / CN - 254
    assert data["water_balance"]["retention_mm"] == pytest.approx(
        25400 / 72.5 - 254, abs=0.01
    )


class TestAreaLimit:
    """The SCS-CN limit holds for a catchment given in ``morphometry`` too."""

    def _area(self, area_km2: float) -> dict[str, Any]:
        morphometry = _morphometry()
        morphometry["area_km2"] = area_km2
        return _request(morphometry=morphometry)

    def test_area_above_the_published_limit_is_unsupported(self, client):
        limit = _area_limit_km2(client)

        response = run_job(client, "hydrograph generate", self._area(limit + 0.01))

        assert response.status_code == 422
        problem = response.json()
        assert problem["code"] == "unsupported"
        assert problem["details"]["reason"] == "area_exceeds_limit"
        assert problem["details"]["limit_km2"] == limit

    def test_area_at_the_limit_is_computed(self, client):
        limit = _area_limit_km2(client)

        data = _post(client, self._area(limit))

        assert data["hydrograph"]["peak_discharge_m3_per_s"] > 0


class TestCustomPrecipitation:
    def test_series_replaces_the_design_depth(self, client):
        depths = [1.5, 4.0, 12.5, 20.0, 8.0]
        body = _request(custom_precipitation={"timestep_min": 10, "depths_mm": depths})
        del body["precipitation_mm"], body["duration_min"]

        data = _post(client, body)

        precip = data["precipitation"]
        assert precip["source"] == "custom"
        assert precip["design_depth_mm"] is None
        assert precip["total_mm"] == pytest.approx(sum(depths))
        assert precip["duration_min"] == 50.0
        assert precip["timestep_min"] == 10.0
        assert precip["times_min"] == [10.0, 20.0, 30.0, 40.0, 50.0]
        assert precip["intensities_mm"] == depths
        assert data["water_balance"]["total_precip_mm"] == pytest.approx(sum(depths))
        assert data["metadata"]["hyetograph_type"] is None
        # The hydrograph runs on the series' own timestep
        times = data["hydrograph"]["times_min"]
        assert times[1] - times[0] == pytest.approx(10.0)

    def test_series_takes_precedence_over_the_design_depth(self, client):
        data = _post(
            client,
            _request(
                custom_precipitation={"timestep_min": 5, "depths_mm": [10.0, 30.0]},
            ),
        )
        assert data["precipitation"]["source"] == "custom"
        assert data["precipitation"]["total_mm"] == 40.0
        assert data["precipitation"]["design_depth_mm"] is None

    def test_invalid_series_returns_400_with_polish_message(self, client):
        response = run_job(
            client,
            "hydrograph generate",
            _request(
                custom_precipitation={"timestep_min": 10, "depths_mm": [1.0, -2.0]}
            ),
        )
        assert response.status_code == 400
        problem = response.json()
        assert problem["code"] == "validation_error"
        assert problem["details"]["fields"] == [
            "/body/options/custom_precipitation/depths_mm"
        ]
        assert "nieujemną" in problem["errors"][0]["message"]


class TestArealReductionFactor:
    """The user's own areal reduction factor of the depth; none by default (ADR-099)."""

    def test_without_a_factor_the_depth_is_used_as_given(self, client):
        data = _post(client, _request())

        precip = data["precipitation"]
        assert precip["source"] == "depth"
        assert precip["design_depth_mm"] == 45.0
        assert precip["total_mm"] == 45.0
        assert precip["areal_reduction_factor"] is None
        assert data["water_balance"]["total_precip_mm"] == 45.0
        assert data["handoff"]["provenance"]["rainfall"] == {"source": "user"}

    def test_the_factor_multiplies_the_depth(self, client):
        data = _post(client, _request(areal_reduction_factor=0.9))

        precip = data["precipitation"]
        assert precip["design_depth_mm"] == 45.0
        assert precip["areal_reduction_factor"] == 0.9
        assert precip["total_mm"] == pytest.approx(40.5)
        assert sum(precip["intensities_mm"]) == pytest.approx(40.5, abs=0.01)
        assert data["water_balance"]["total_precip_mm"] == pytest.approx(40.5)
        handoff = data["handoff"]
        assert handoff["provenance"]["rainfall"] == {
            "source": "user",
            "areal_reduction_factor": 0.9,
        }
        rainfall = handoff["payload"]["nodes"][0]["rainfall"]
        assert rainfall["total_mm"] == pytest.approx(40.5)

    def test_a_custom_series_ignores_the_factor(self, client):
        data = _post(
            client,
            _request(
                areal_reduction_factor=0.5,
                custom_precipitation={"timestep_min": 5, "depths_mm": [10.0, 30.0]},
            ),
        )

        precip = data["precipitation"]
        assert precip["total_mm"] == 40.0
        assert precip["design_depth_mm"] is None
        assert precip["areal_reduction_factor"] is None

    @pytest.mark.parametrize(
        ("factor", "message"),
        [
            (0, "Wartość musi być większa od 0."),
            (-0.2, "Wartość musi być większa od 0."),
            (1.01, "Wartość nie może być większa niż 1."),
        ],
    )
    def test_a_factor_outside_0_1_is_refused_in_polish(self, client, factor, message):
        response = run_job(
            client,
            "hydrograph generate",
            _request(areal_reduction_factor=factor),
            headers={"Accept-Language": "pl"},
        )

        assert response.status_code == 400
        problem = response.json()
        assert problem["code"] == "validation_error"
        assert problem["details"]["fields"] == ["/body/options/areal_reduction_factor"]
        assert problem["errors"][0]["message"] == message


class TestNashEstimation:
    def test_estimation_from_tc_is_refused_with_the_allowed_methods(self, client):
        response = run_job(
            client,
            "hydrograph generate",
            _request(uh_model="nash", nash_estimation="from_tc"),
        )
        assert response.status_code == 400
        problem = response.json()
        assert problem["code"] == "validation_error"
        assert problem["details"]["fields"] == ["/body/options/nash_estimation"]
        assert problem["errors"][0]["message"] == (
            "Input should be 'from_lutz' or 'from_urban_regression'"
        )


# ---------------------------------------------------------------------------
# Layer availability
# ---------------------------------------------------------------------------


class TestLayerAvailability:
    def _client_with_db(self, db):
        app.dependency_overrides[get_db] = lambda: db
        return TestClient(app)

    def teardown_method(self):
        app.dependency_overrides.clear()

    @pytest.fixture(autouse=True)
    def _offered(self, monkeypatch):
        monkeypatch.setattr(get_settings(), "hydrograf_sewer_public", True)

    def test_a_network_not_offered_to_others_is_no_layer(self, monkeypatch):
        monkeypatch.setattr(get_settings(), "hydrograf_sewer_public", False)
        db = MagicMock()
        db.execute.return_value.scalar.return_value = True
        client = self._client_with_db(db)

        answer = client.get("/api/v1/layers/availability").json()

        assert answer["result"]["sewer"] is False
        assert client.get("/ogcapi/collections/hydrograf-sewer").status_code == 404

    @pytest.mark.parametrize("exists", [True, False])
    def test_reports_sewer_presence(self, exists):
        db = MagicMock()
        db.execute.return_value.scalar.return_value = exists
        response = self._client_with_db(db).get("/api/v1/layers/availability")
        assert response.status_code == 200
        assert response.json()["result"] == {
            "schema": "hydrograf-layers/1",
            "sewer": exists,
        }

    def test_query_failure_reports_no_sewer(self):
        db = MagicMock()
        db.execute.side_effect = RuntimeError("relation does not exist")
        response = self._client_with_db(db).get("/api/v1/layers/availability")
        assert response.status_code == 200
        assert response.json()["result"] == {
            "schema": "hydrograf-layers/1",
            "sewer": False,
        }
        db.rollback.assert_called_once()
