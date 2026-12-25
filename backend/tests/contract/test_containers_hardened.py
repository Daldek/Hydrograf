"""Contract: the rights of the containers in the compose files (ADR-098).

Read from the files, without Docker: every image that is not built here is named by its
digest, nginx and the database run without root and without a capability, the database
is only on the internal network, and the API's container gets neither the
administrator's role nor its password. What the role may do is tested against a database
in ``tests/integration/test_database_role_db.py``.
"""

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

REPOSITORY = Path(__file__).resolve().parents[3]
BASE = "docker-compose.yml"
OVERLAYS = (
    "docker-compose.override.yml",
    "docker-compose.prod.yml",
    "docker-compose.staging.yml",
)
DIGEST = re.compile(r"@sha256:[0-9a-f]{64}(\s|$)")


class _Loader(yaml.SafeLoader):  # type: ignore[misc]
    """Reads Compose's own tags (`!override`) as plain values."""


_Loader.add_multi_constructor(
    "!",
    lambda loader, suffix, node: (
        loader.construct_sequence(node, deep=True)
        if isinstance(node, yaml.SequenceNode)
        else loader.construct_mapping(node, deep=True)
    ),
)


def _compose(name: str) -> dict[str, Any]:
    document = yaml.load(
        (REPOSITORY / name).read_text(encoding="utf-8"),
        Loader=_Loader,  # noqa: S506 - a subclass of the safe loader
    )
    assert isinstance(document, dict)
    return document


def _service(files: tuple[str, ...], name: str, key: str) -> dict[str, Any]:
    """The mapping ``key`` of a service, merged over ``files``."""
    merged: dict[str, Any] = {}
    for file in files:
        merged.update(_compose(file)["services"].get(name, {}).get(key, {}))
    return merged


def test_every_image_of_others_is_named_by_its_digest():
    images = {
        service["image"]
        for file in (BASE, *OVERLAYS)
        for service in _compose(file)["services"].values()
        if "image" in service
    }
    built_here = {"${COMPOSE_PROJECT_NAME}-api", "hydrograf-api:staging"}
    dockerfile = (REPOSITORY / "backend" / "Dockerfile").read_text(encoding="utf-8")
    bases = re.findall(r"^FROM (\S+)", dockerfile, re.MULTILINE)
    copied = [
        source
        for source in re.findall(r"^COPY --from=(\S+)", dockerfile, re.MULTILINE)
        if source != "builder"
    ]
    workflow = (REPOSITORY / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    services = re.findall(r"^\s+image: (\S+)", workflow, re.MULTILINE)

    others = [*(images - built_here), *bases, *copied, *services]

    assert built_here < images
    assert [image for image in others if not DIGEST.search(image)] == []


def test_the_tests_run_on_the_databases_image():
    workflow = (REPOSITORY / ".github/workflows/ci.yml").read_text(encoding="utf-8")

    assert set(re.findall(r"^\s+image: (\S+)", workflow, re.MULTILINE)) == {
        _compose(BASE)["services"]["db"]["image"]
    }


@pytest.mark.parametrize("name", ["db", "migrate", "api", "nginx"])
def test_no_container_has_a_capability(name):
    service = _compose(BASE)["services"][name]

    assert service["cap_drop"] == ["ALL"]
    assert "cap_add" not in service
    assert service["security_opt"] == ["no-new-privileges:true"]


@pytest.mark.parametrize("name", ["db", "nginx"])
def test_the_images_that_start_as_root_get_a_user(name):
    uid, gid = _compose(BASE)["services"][name]["user"].split(":")

    assert int(uid) > 0
    assert int(gid) > 0
    for overlay in OVERLAYS:
        assert "user" not in _compose(overlay)["services"].get(name, {})


@pytest.mark.parametrize("name", ["nginx.conf", "nginx-ssl.conf.template"])
def test_nginx_listens_where_no_root_is_needed(name):
    text = (REPOSITORY / "docker" / name).read_text(encoding="utf-8")
    ports = re.findall(r"^\s*listen (\d+)", text, re.MULTILINE)

    assert ports
    assert all(int(port) > 1023 for port in ports)


def test_the_database_is_only_on_the_internal_network():
    compose = _compose(BASE)
    services = compose["services"]

    assert compose["networks"]["db"] == {"internal": True}
    assert services["db"]["networks"] == ["db"]
    assert {name for name, s in services.items() if "db" in s.get("networks", [])} == {
        "db",
        "migrate",
        "api",
    }
    for file in (BASE, *OVERLAYS):
        assert "ports" not in _compose(file)["services"].get("db", {})


@pytest.mark.parametrize("overlay", OVERLAYS)
def test_the_api_gets_neither_the_administrator_nor_its_password(overlay):
    files = (BASE, overlay)
    api = _service(files, "api", "environment")
    migrate = _service(files, "migrate", "environment")
    given = str(api) + str(_compose(overlay)["services"]["api"].get("secrets"))

    assert api["POSTGRES_USER"] == "${POSTGRES_API_USER:-hydro_api}"
    assert "/db_password" not in given
    assert "'db_password'" not in given
    assert "${POSTGRES_PASSWORD" not in given
    # The migrations have both, so that they can set up the role
    assert migrate["POSTGRES_USER"] == "${POSTGRES_USER:-hydro_user}"
    assert {"POSTGRES_PASSWORD", "POSTGRES_PASSWORD_FILE"} & migrate.keys()
    assert migrate["POSTGRES_API_PASSWORD_FILE"] == "/run/secrets/db_api_password"


def test_the_api_starts_after_the_migrations():
    condition = _compose(BASE)["services"]["api"]["depends_on"]["migrate"]

    assert condition == {"condition": "service_completed_successfully"}
