"""The CLI of analyze_watershed refuses a storm it cannot compute.

The design storm is the depth P [mm] the user gives for ``--duration-min`` (ADR-099): a
run without it, or with a depth not above zero or above the greatest rainfalls on
earth, is refused. Hydrolog builds a hyetograph only of whole time steps (ADR-0046):
the step must divide the duration.
The script stops before any download or delineation, with exit 2.
"""

import sys
from typing import Any

import pytest

from scripts import analyze_watershed as script


@pytest.fixture
def runs(monkeypatch) -> list[script.AnalysisConfig]:
    """The configs analyze_watershed was called with; nothing is computed."""
    calls: list[script.AnalysisConfig] = []

    def analyze(config: script.AnalysisConfig) -> dict[str, Any]:
        calls.append(config)
        return {
            "watershed": {"area_km2": 1.0},
            "morphometry": {"channel_length_km": 1.0, "cn": 70},
            "hydrograph": {"tc_min": 30.0, "design_storm": {"Qmax_m3s": 1.0}},
        }

    monkeypatch.setattr(script, "analyze_watershed", analyze)
    return calls


def _main(monkeypatch, tmp_path, *options: str, depth: str | None = "40") -> None:
    argv = ["analyze_watershed", "--latitude", "52.45", "--longitude", "17.31"]
    if depth is not None:
        argv += ["--precipitation-mm", depth]
    monkeypatch.setattr(sys, "argv", [*argv, "-o", str(tmp_path), *options])
    script.main()


def test_a_run_without_a_design_depth_is_refused(monkeypatch, tmp_path, capsys, runs):
    with pytest.raises(SystemExit) as stop:
        _main(monkeypatch, tmp_path, depth=None)

    assert stop.value.code == 2
    assert runs == []
    assert "--precipitation-mm" in capsys.readouterr().err


@pytest.mark.parametrize("depth", ["0", "-5", "nan", "inf"])
def test_a_depth_not_above_zero_is_refused(monkeypatch, tmp_path, capsys, runs, depth):
    with pytest.raises(SystemExit) as stop:
        _main(monkeypatch, tmp_path, depth=depth)

    assert stop.value.code == 2
    assert runs == []
    error = capsys.readouterr().err
    assert "Opcja --precipitation-mm" in error
    assert "musi być większa od zera" in error


def test_a_depth_no_rain_has_reached_is_refused(monkeypatch, tmp_path, capsys, runs):
    with pytest.raises(SystemExit) as stop:
        _main(monkeypatch, tmp_path, "--duration-min", "60", depth="430")

    assert stop.value.code == 2
    assert runs == []
    # The words of the API's refusal
    refusal = "Opad 430 mm w ciągu 60 min jest nierealny"
    assert refusal in " ".join(capsys.readouterr().err.split())


@pytest.mark.parametrize(
    ("options", "used", "suggested"),
    [
        # 7 min does not divide 60 min
        (("--duration-min", "60", "--timestep-min", "7"), "60 min", "--timestep-min 6"),
        # 9 min does not divide 50 min
        (("--duration-min", "50", "--timestep-min", "9"), "50 min", "--timestep-min 5"),
        # a step longer than the storm is less than one whole step
        (
            ("--duration-min", "60", "--timestep-min", "120"),
            "60 min",
            "--timestep-min 60",
        ),
    ],
)
def test_step_that_does_not_divide_the_duration_is_refused(
    monkeypatch, tmp_path, capsys, runs, options, used, suggested
):
    with pytest.raises(SystemExit) as stop:
        _main(monkeypatch, tmp_path, *options)

    assert stop.value.code == 2
    assert runs == []
    error = capsys.readouterr().err
    assert f"Czas trwania opadu {used}" in error
    assert suggested in error


@pytest.mark.parametrize("timestep", ["0", "-5", "nan"])
def test_step_not_above_zero_is_refused(monkeypatch, tmp_path, runs, timestep):
    with pytest.raises(SystemExit) as stop:
        _main(monkeypatch, tmp_path, "--timestep-min", timestep)

    assert stop.value.code == 2
    assert runs == []


@pytest.mark.parametrize(
    ("options", "duration", "timestep"),
    [
        ((), 60, 5.0),
        (("--duration-min", "60", "--timestep-min", "10"), 60, 10.0),
        (("--duration-min", "50", "--timestep-min", "10"), 50, 10.0),
        (("--duration-min", "90", "--timestep-min", "7.5"), 90, 7.5),
    ],
)
def test_step_that_divides_the_duration_runs_the_analysis(
    monkeypatch, tmp_path, runs, options, duration, timestep
):
    _main(monkeypatch, tmp_path, *options, depth="42.5")

    [config] = runs
    assert config.precipitation_mm == 42.5
    assert config.duration_min == duration
    assert config.timestep_min == timestep
