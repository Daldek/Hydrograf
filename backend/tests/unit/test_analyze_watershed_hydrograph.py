"""Step 5 of analyze_watershed (hydrograph) on a small synthetic catchment, offline.

The morphometry of step 4 carries shape/relief indices and the CN next to the
fields of Hydrolog's WatershedParameters; step 5 must hand Hydrolog only the
accepted fields and the CN computed by the script. The design storm is the depth the
user gives (ADR-099), so the results of step 7 carry only the lines of the
watershed's data.
"""

import json
from typing import Any

import pytest
from shapely.geometry import Polygon

from core.attribution import NO_PROVIDER, ProviderLines
from models.schemas import MorphometricParameters
from scripts.analyze_watershed import (
    AnalysisConfig,
    calculate_morphometry,
    data_lines,
    generate_hydrograph,
    load_cached_results,
    save_results,
    write_attribution_file,
)


@pytest.fixture
def watershed() -> dict[str, Any]:
    """A 3 km2 catchment as step 3 returns it: the morphometry of the API."""
    morphometry = MorphometricParameters(
        area_km2=3.0,
        perimeter_km=8.0,
        length_km=2.5,
        elevation_min_m=100.0,
        elevation_max_m=125.0,
        elevation_mean_m=112.0,
        mean_slope_m_per_m=0.03,
        channel_length_km=2.4,
        channel_slope_m_per_m=0.01,
        flow_path_length_km=2.6,
        flow_path_slope_m_per_m=0.0115,
        compactness_coefficient=1.3,
        circularity_ratio=0.6,
        relief_ratio_m_per_km=14.4,
    )
    return {
        "morphometry": morphometry.model_dump(),
        "boundary": Polygon([(0, 0), (300, 0), (300, 200), (0, 200)]),
        "boundary_wgs84": [[17.0, 52.0], [17.01, 52.0], [17.01, 52.01]],
        "outlet": {"latitude": 52.0, "longitude": 17.0, "elevation_m": 100.0},
        "notices": [],
    }


def _config(
    tmp_path, *, cn: int, tc_method: str, precipitation_mm: float | None = 40.0
) -> AnalysisConfig:
    return AnalysisConfig(
        cn=cn,
        tc_method=tc_method,
        precipitation_mm=precipitation_mm,
        duration_min=60,
        output_dir=tmp_path / "results",
        data_dir=tmp_path / "data",
    )


@pytest.mark.parametrize("tc_method", ["kirpich", "nrcs"])
def test_generates_hydrograph_from_step_4_morphometry(tmp_path, watershed, tc_method):
    config = _config(tmp_path, cn=80, tc_method=tc_method)
    morph = calculate_morphometry(config, watershed, db=None)
    # The shape/relief indices of step 4 are what broke WatershedParameters(**morph).
    assert "compactness_coefficient" in morph

    hydrograph = generate_hydrograph(config, morph)

    assert hydrograph["cn"] == 80
    assert hydrograph["tc_method"] == tc_method
    assert hydrograph["tc_min"] > 0
    assert hydrograph["design_storm"]["P_mm"] == 40.0
    assert hydrograph["design_storm"]["Qmax_m3s"] > 0
    # The scenarios scale the user's depth, no depth of their own
    depths = [s["P_mm"] for s in hydrograph["scenarios"]]
    assert depths == [24.0, 32.0, 40.0, 48.0, 60.0]


def test_hydrograph_uses_the_cn_computed_by_the_script(tmp_path, watershed):
    low = calculate_morphometry(
        _config(tmp_path, cn=60, tc_method="nrcs"), watershed, db=None
    )
    high = calculate_morphometry(
        _config(tmp_path, cn=90, tc_method="nrcs"), watershed, db=None
    )

    q_low = generate_hydrograph(_config(tmp_path, cn=60, tc_method="nrcs"), low)
    q_high = generate_hydrograph(_config(tmp_path, cn=90, tc_method="nrcs"), high)

    assert q_low["cn"] == 60
    assert q_high["cn"] == 90
    assert q_high["design_storm"]["Qmax_m3s"] > q_low["design_storm"]["Qmax_m3s"]


def test_a_storm_shorter_than_tc_keeps_its_duration(tmp_path, watershed):
    """The same depth in 40 min runs off lower and later than in 5 min."""
    config = _config(tmp_path, cn=80, tc_method="nrcs")
    morph = calculate_morphometry(config, watershed, db=None)

    config.duration_min = 5
    short = generate_hydrograph(config, morph)
    config.duration_min = 40
    long = generate_hydrograph(config, morph)

    assert long["tc_min"] > config.duration_min
    assert short["design_storm"]["Q_mm"] == long["design_storm"]["Q_mm"]
    assert short["design_storm"]["Qmax_m3s"] > long["design_storm"]["Qmax_m3s"]
    assert short["time_to_peak_min"] < long["time_to_peak_min"]


def test_a_hydrograph_without_a_design_depth_is_refused(tmp_path, watershed):
    config = _config(tmp_path, cn=80, tc_method="nrcs", precipitation_mm=None)
    morph = calculate_morphometry(config, watershed, db=None)

    with pytest.raises(ValueError, match="--precipitation-mm"):
        generate_hydrograph(config, morph)


def test_cached_results_are_the_measured_ones_with_the_users_cn(tmp_path, watershed):
    """A slope of a lowland keeps its digits, and --cn counts with --use-cached."""
    watershed["morphometry"]["flow_path_slope_m_per_m"] = 0.000347
    config = _config(tmp_path, cn=80, tc_method="nrcs")
    morph = calculate_morphometry(config, watershed, db=None)
    hydrograph = generate_hydrograph(config, morph)
    step_3 = {**watershed, "area_km2": 3.0, "catchment_count": 4}
    save_results(config, step_3, morph, hydrograph)

    _, cached = load_cached_results(_config(tmp_path, cn=65, tc_method="nrcs"))

    assert cached["flow_path_slope_m_per_m"] == 0.000347
    assert (cached["cn"], cached["cn_source"]) == (65, "config")
    config.threshold_m2 *= 10
    with pytest.raises(ValueError, match="threshold"):
        load_cached_results(config)


def test_results_hold_the_design_storm_and_only_the_watershed_lines(
    tmp_path, watershed
):
    config = _config(tmp_path, cn=80, tc_method="nrcs", precipitation_mm=42.0)
    morph = calculate_morphometry(config, watershed, db=None)
    hydrograph = generate_hydrograph(config, morph)
    step_3 = {**watershed, "area_km2": 3.0, "catchment_count": 4}

    path = save_results(config, step_3, morph, hydrograph)
    results = json.loads(path.read_text(encoding="utf-8"))

    assert results["metadata"]["config"]["precipitation_mm"] == 42.0
    assert results["metadata"]["config"]["duration_min"] == 60
    assert results["hydrograph"]["design_storm"]["P_mm"] == 42.0
    # G and SG of the watershed (DEV-20.4); the user's depth brings no line
    assert results["attribution"] == list(data_lines().attribution)
    assert results["attribution"][0].startswith("Źródło: Główny Urząd Geodezji")
    assert "terms_notice" not in results


# Lines of another provider, as another command may leave them in the directory
OTHER = ProviderLines(
    attribution=("Źródło: inny dostawca",),
    terms_notice=("Regulamin danych innego dostawcy: https://inny.example/regulamin",),
)


def test_attribution_file_holds_the_lines_and_merges_into_an_existing_one(tmp_path):
    watershed_lines = list(data_lines().attribution)
    assert write_attribution_file(tmp_path, NO_PROVIDER) is None
    assert not (tmp_path / "ATTRIBUTION.txt").exists()

    path = write_attribution_file(tmp_path, data_lines())
    assert path.read_text(encoding="utf-8") == "".join(
        f"{x}\n" for x in watershed_lines
    )

    # Another command's lines already in the file stay, the watershed's come once
    lines = path.read_text(encoding="utf-8").splitlines()
    path.write_text(
        "\n".join([*OTHER.attribution, *lines, *OTHER.terms_notice]) + "\n",
        encoding="utf-8",
    )
    write_attribution_file(tmp_path, data_lines())

    assert path.read_text(encoding="utf-8").splitlines() == [
        *OTHER.attribution,
        *watershed_lines,
        *OTHER.terms_notice,
    ]


def test_attribution_file_merge_drops_the_retired_lines_and_orders_the_terms(tmp_path):
    # A file written before Nogat's ECO-065: the old N and RK, another tool's terms
    # line in the new form („Regulamin <whose terms>: <address>”) ahead of its line
    path = tmp_path / "ATTRIBUTION.txt"
    path.write_text(
        "\n".join(
            [
                *OTHER.terms_notice,
                *OTHER.attribution,
                "Dane IMGW-PIB można wykorzystywać nieodpłatnie do celów prywatnych "
                "(niezarobkowych). Wykorzystanie … wymaga umowy z IMGW-PIB.",
                "Regulamin: https://klimat.imgw.pl/opady-maksymalne",
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    write_attribution_file(tmp_path, data_lines())

    assert path.read_text(encoding="utf-8").splitlines() == [
        *OTHER.attribution,
        *data_lines().attribution,
        *OTHER.terms_notice,
    ]
