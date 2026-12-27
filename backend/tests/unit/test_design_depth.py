"""The design depth the user enters: its computation and its provenance (ADR-099).

``hydrograph generate`` takes the depth P [mm] of a duration D [min], distributes it by
the request's hyetograph and computes the hydrograph with Hydrolog; no provider is asked
and none of the server's precipitation data is read. The morphometry of the request
stands for a delineated catchment.
"""

from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from hydrolog import BetaHyetograph, BlockHyetograph

from api.main import app
from core.database import get_db
from core.precipitation import record_envelope_mm
from tests.job_runner import run_job
from tests.kartograf_offline import no_network
from tests.unit.test_handoff import NETWORK, _morphometry

DEPTH_MM = 101.8
DURATION_MIN = 1440
STEP_MIN = 30


class NoData:
    """A database whose every query fails: the depth's path has none."""

    def __getattr__(self, name: str) -> Any:
        raise AssertionError(f"the database was asked: {name}")


@pytest.fixture
def client():
    app.dependency_overrides[get_db] = NoData
    try:
        with no_network():
            yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def _options(**changed: Any) -> dict[str, Any]:
    return {
        "latitude": 51.01544,
        "longitude": 15.88984,
        "precipitation_mm": DEPTH_MM,
        "duration_min": DURATION_MIN,
        "timestep_min": STEP_MIN,
        "morphometry": _morphometry(),
        **changed,
    }


def _result(client: TestClient, **changed: Any) -> dict[str, Any]:
    response = run_job(client, "hydrograph generate", _options(**changed))
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()["result"]
    return result


def _refusal(client: TestClient, options: dict[str, Any]) -> dict[str, Any]:
    response = run_job(
        client, "hydrograph generate", options, headers={"Accept-Language": "pl"}
    )
    assert response.status_code == 400, response.text
    problem: dict[str, Any] = response.json()
    assert problem["code"] == "validation_error"
    return problem


@pytest.mark.parametrize(
    ("shape", "hyetograph"),
    [
        (
            {
                "hyetograph_type": "beta",
                "hyetograph_alpha": 3.0,
                "hyetograph_beta": 2.0,
            },
            BetaHyetograph(alpha=3.0, beta=2.0),
        ),
        ({"hyetograph_type": "block"}, BlockHyetograph()),
    ],
    ids=["beta", "block"],
)
def test_the_storm_is_the_depth_in_the_hyetograph(client, shape, hyetograph):
    expected = hyetograph.generate(
        total_mm=DEPTH_MM, duration_min=DURATION_MIN, timestep_min=STEP_MIN
    )

    rain = _result(client, **shape)["precipitation"]

    assert rain["source"] == "depth"
    assert rain["design_depth_mm"] == rain["total_mm"] == DEPTH_MM
    assert rain["duration_min"] == DURATION_MIN
    assert rain["areal_reduction_factor"] is None
    assert rain["intensities_mm"] == pytest.approx(
        expected.intensities_mm.tolist(), abs=5e-4
    )


def test_the_hydrograph_is_that_of_the_same_rain_as_a_series(client):
    """The other rainfall of the command gives the same flows from the same steps."""
    storm = _result(client)
    series = _result(
        client,
        precipitation_mm=None,
        duration_min=None,
        custom_precipitation={
            "timestep_min": STEP_MIN,
            "depths_mm": storm["precipitation"]["intensities_mm"],
        },
    )

    assert storm["hydrograph"]["peak_discharge_m3_per_s"] == pytest.approx(
        series["hydrograph"]["peak_discharge_m3_per_s"], rel=1e-4
    )
    assert (
        storm["hydrograph"]["time_to_peak_min"]
        == series["hydrograph"]["time_to_peak_min"]
    )


def test_the_users_areal_factor_reduces_the_depth_and_stays_visible(client):
    result = _result(client, areal_reduction_factor=0.9)

    rain = result["precipitation"]
    assert rain["design_depth_mm"] == DEPTH_MM
    assert rain["areal_reduction_factor"] == 0.9
    assert rain["total_mm"] == round(DEPTH_MM * 0.9, 2)
    assert result["water_balance"]["total_precip_mm"] == round(DEPTH_MM * 0.9, 2)
    handoff = result["handoff"]
    assert handoff["provenance"]["rainfall"] == {
        "source": "user",
        "areal_reduction_factor": 0.9,
    }


def test_the_provenance_is_the_users_and_no_provider_is_named(client):
    result = _result(client)

    handoff = result["handoff"]
    assert handoff["provenance"]["rainfall"] == {"source": "user"}
    (catchment,) = [
        node for node in handoff["payload"]["nodes"] if node["type"] == "subcatchment"
    ]
    assert catchment["rainfall"] == {
        "kind": "design",
        "hyetograph_type": "beta",
        "total_mm": DEPTH_MM,
        "duration_min": DURATION_MIN,
        "alpha": 2.0,
        "beta": 5.0,
    }
    assert list(NETWORK.iter_errors(handoff["payload"])) == []
    # The morphometry is the user's as well, so no line of a provider is due
    assert result["attribution"] == result["terms_notice"] == []


def test_a_depth_above_the_worlds_records_is_refused_as_a_slip_of_units(client):
    limit_mm = record_envelope_mm(60)

    accepted = _result(
        client, precipitation_mm=limit_mm, duration_min=60, timestep_min=5
    )
    problem = _refusal(
        client,
        _options(precipitation_mm=limit_mm + 0.01, duration_min=60, timestep_min=5),
    )

    assert accepted["precipitation"]["design_depth_mm"] == limit_mm
    (error,) = problem["errors"]
    assert error["pointer"] == "/body/options/precipitation_mm"
    assert "422 mm" in error["message"]


def test_a_duration_of_no_whole_number_of_steps_is_refused(client):
    problem = _refusal(client, _options(duration_min=45, timestep_min=10))

    assert problem["details"] == {
        "reason": "not_multiple",
        "duration_min": 45.0,
        "timestep_min": 10.0,
    }


@pytest.mark.parametrize(
    ("changed", "field"),
    [
        ({"precipitation_mm": None}, "/body/options"),
        ({"duration_min": None}, "/body/options"),
        ({"probability": 1}, "/body/options/probability"),
        ({"pmaxtp_grid": []}, "/body/options/pmaxtp_grid"),
        ({"hyetograph_type": "euler_ii"}, "/body/options/hyetograph_type"),
    ],
    ids=["no-depth", "no-duration", "probability", "grid", "euler-ii"],
)
def test_an_incomplete_storm_and_the_removed_options_are_refused(
    client, changed, field
):
    problem = _refusal(client, _options(**changed))

    assert problem["details"]["fields"] == [field]


def test_the_published_longest_duration_is_the_longest_accepted():
    app.dependency_overrides[get_db] = lambda: MagicMock()
    try:
        client = TestClient(app)
        longest = client.get("/api/v1/hydrograph/scenarios").json()["result"][
            "max_duration_min"
        ]
        assert _result(client, duration_min=longest)["precipitation"][
            "duration_min"
        ] == (longest)
        problem = _refusal(client, _options(duration_min=longest + STEP_MIN))
    finally:
        app.dependency_overrides.clear()

    assert problem["details"]["fields"] == ["/body/options/duration_min"]
