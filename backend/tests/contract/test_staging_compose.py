"""Contract: a staging project never takes the resources of another stack.

`scripts/staging-compose.sh` runs here with a `docker` that only prints its arguments
and the name the script exports, so no container is touched. Another project than
`hydrograf-staging` gets containers, a volume and a network of its own name; one whose
name would give those of production or of `hydrograf-staging` is refused before Docker
is called.
"""

import os
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "staging-compose.sh"
DOCKER = """#!/usr/bin/env bash
echo "docker $*"
echo "name=${HYDROGRAF_STAGING_NAME-unset}"
"""


@pytest.fixture
def launch(tmp_path):
    """Run the script for a project; ``None`` leaves the project to its default."""
    docker = tmp_path / "bin" / "docker"
    docker.parent.mkdir()
    docker.write_text(DOCKER, encoding="utf-8")
    docker.chmod(0o755)
    env_file = tmp_path / "staging.env"
    env_file.touch()

    def run(project: str | None) -> subprocess.CompletedProcess[str]:
        environment = {
            name: value
            for name, value in os.environ.items()
            if not name.startswith("HYDROGRAF_")
        }
        environment["PATH"] = f"{docker.parent}{os.pathsep}{environment['PATH']}"
        environment["HYDROGRAF_STAGING_ENV_FILE"] = str(env_file)
        environment["HYDROGRAF_STAGING_NAME"] = "left_over"
        if project is not None:
            environment["HYDROGRAF_STAGING_PROJECT"] = project
        return subprocess.run(
            ["bash", str(SCRIPT), "down", "-v"],
            env=environment,
            capture_output=True,
            text=True,
            check=False,
        )

    return run


@pytest.mark.parametrize("project", [None, "hydrograf-staging"])
def test_the_default_project_keeps_the_names_of_its_compose_file(launch, project):
    done = launch(project)

    assert done.returncode == 0, done.stderr
    assert "docker compose -p hydrograf-staging " in done.stdout
    assert "name=unset" in done.stdout


def test_another_project_names_its_own_resources(launch):
    done = launch("hydrograf-gate-1")

    assert done.returncode == 0, done.stderr
    assert "docker compose -p hydrograf-gate-1 " in done.stdout
    assert "name=hydrograf_gate_1" in done.stdout


@pytest.mark.parametrize(
    "project",
    [
        "hydro",
        "hydrograf",
        "hydro-staging",
        "hydro_staging",
        "hydrograf_staging",
    ],
)
def test_a_project_with_the_names_of_another_stack_is_refused(launch, project):
    done = launch(project)

    assert done.returncode == 1
    assert project in done.stderr
    assert "docker" not in done.stdout
