"""The public names of Hydrograf 0.8.1 with ``hyetograph`` (ADR-093, Test 16).

``hydrograph generate`` takes ``hyetograph_type``, ``hyetograph_alpha`` and
``hyetograph_beta``. Their names of 0.8.0, ``hietogram_*``, answer the same through
0.8.x with the notice ``deprecated`` naming the new field and Hydrograf 0.9.0, which
removes them; given beside the new name they must agree. The catalog and OpenAPI show
only the new names, and every output carries only them: the result's metadata,
``hydrograph scenarios`` and the reason of an unknown type. Hydrograf uses Hydrolog
0.11.1's names: its hand-off writes ``hyetograph_type``, which ``hydrolog.testing``
reads, and none of its imports of Hydrolog is a name Hydrolog deprecates.
"""

import ast
import json
import subprocess
import sys
import warnings
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from hydrolog.testing import network_document, network_tables

from api.catalog import BY_NAME, options_of
from api.endpoints.hydrograph import _hyetograph
from api.main import app
from core.database import get_db
from core.errors import HydrografError
from core.messages import MESSAGES
from models.schemas import HydrographRequest
from tests.unit.test_handoff import _handoff, _post

BACKEND = Path(__file__).resolve().parents[2]
# The packages of Hydrograf's own code
PACKAGES = ("api", "core", "models", "utils", "scripts")

OLD_TO_NEW = {
    "hietogram_type": "hyetograph_type",
    "hietogram_alpha": "hyetograph_alpha",
    "hietogram_beta": "hyetograph_beta",
}


@pytest.fixture
def client() -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: MagicMock()
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.pop(get_db, None)


def _result(response: Any) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    assert response.status_code == 200, response.text
    body = response.json()
    return body["result"], body["notices"]


def _without_deprecated(notices: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [notice for notice in notices if notice["code"] != "deprecated"]


def _timeless(result: dict[str, Any]) -> dict[str, Any]:
    """The result without the second its hand-off was made."""
    handoff = {k: v for k, v in result["handoff"].items() if k != "created_at"}
    return {**result, "handoff": handoff}


class TestDeprecatedRequestFields:
    @pytest.mark.parametrize(
        "new",
        [
            {"hyetograph_type": "block"},
            {
                "hyetograph_type": "beta",
                "hyetograph_alpha": 3.5,
                "hyetograph_beta": 2.0,
            },
            {"hyetograph_type": "euler_ii"},
        ],
        ids=["block", "beta", "euler_ii"],
    )
    def test_the_old_names_give_the_result_of_the_new_with_the_notice(
        self, client, new
    ):
        old = {
            old_name: new[new_name]
            for old_name, new_name in OLD_TO_NEW.items()
            if new_name in new
        }

        expected, expected_notices = _result(_post(client, **new))
        result, notices = _result(_post(client, **old))

        assert _timeless(result) == _timeless(expected)
        assert result["metadata"]["hyetograph_type"] == new["hyetograph_type"]
        assert _without_deprecated(notices) == expected_notices
        deprecated = [notice for notice in notices if notice["code"] == "deprecated"]
        assert [notice["level"] for notice in deprecated] == ["warning"] * len(old)
        for notice, old_name in zip(deprecated, old, strict=True):
            assert old_name in notice["message"]
            assert OLD_TO_NEW[old_name] in notice["message"]
            assert "0.9.0" in notice["message"]

    def test_the_new_names_give_no_notice_deprecated(self, client):
        _, notices = _result(_post(client, hyetograph_type="block"))

        assert _without_deprecated(notices) == notices

    def test_both_names_agreeing_are_accepted(self, client):
        result, notices = _result(
            _post(client, hyetograph_type="block", hietogram_type="block")
        )

        assert result["metadata"]["hyetograph_type"] == "block"
        assert [n["code"] for n in notices if n["code"] == "deprecated"] == [
            "deprecated"
        ]

    @pytest.mark.parametrize(
        "fields",
        [
            {"hyetograph_type": "block", "hietogram_type": "beta"},
            {"hyetograph_alpha": 3.0, "hietogram_alpha": 2.5},
            {"hyetograph_beta": 5.0, "hietogram_beta": 4.0},
        ],
        ids=["type", "alpha", "beta"],
    )
    def test_both_names_differing_are_a_validation_error(self, client, fields):
        response = _post(client, **fields)

        assert response.status_code == 400, response.text
        assert response.json()["code"] == "validation_error"
        (old,) = (name for name in fields if name in OLD_TO_NEW)
        assert old in response.text
        assert OLD_TO_NEW[old] in response.text

    def test_an_old_name_keeps_the_rules_of_the_new(self, client):
        response = _post(client, hietogram_type="triangular")

        assert response.status_code == 400, response.text
        assert response.json()["code"] == "validation_error"


class TestOnlyTheNewNamesAreShown:
    def test_commands_schema_names_only_the_new_options(self):
        names = [o["name"] for o in options_of(BY_NAME["hydrograph generate"])]

        assert set(OLD_TO_NEW.values()) <= set(names)
        assert not [name for name in names if "hietogram" in name]

    def test_openapi_names_only_the_new_fields(self):
        schemas = app.openapi()["components"]["schemas"]
        request = schemas["HydrographRequest"]["properties"]

        assert set(OLD_TO_NEW.values()) <= set(request)
        # the Polish prose of a description may say „hietogramu”; no name has it
        assert "hietogram_" not in str(schemas)

    def test_a_request_dumps_only_the_new_names(self):
        request = HydrographRequest(
            latitude=51.0,
            longitude=15.9,
            duration="1h",
            probability=10,
            hietogram_type="block",
        )

        dumped = request.model_dump()
        assert dumped["hyetograph_type"] == "block"
        assert not [name for name in dumped if "hietogram" in name]

    def test_the_result_names_only_hyetograph_type(self, client):
        result, _ = _result(_post(client, hietogram_type="block"))

        assert result["metadata"]["hyetograph_type"] == "block"
        assert "hietogram_" not in str(result)

    def test_scenarios_name_hyetograph_types(self):
        response = TestClient(app).get("/api/v1/hydrograph/scenarios")

        assert response.status_code == 200, response.text
        result = response.json()["result"]
        assert result["hyetograph_types"] == ["beta", "block", "euler_ii"]
        assert "hietogram_" not in response.text

    def test_an_unknown_type_is_unknown_hyetograph_type(self):
        request = HydrographRequest.model_construct(hyetograph_type="triangular")

        with pytest.raises(HydrografError) as raised:
            _hyetograph(request, None)

        assert raised.value.details["reason"] == "unknown_hyetograph_type"
        assert raised.value.details["allowed"] == ["beta", "block", "euler_ii"]
        assert "unknown_hyetograph_type" in MESSAGES
        assert not [key for key in MESSAGES if "hietogram" in key]


def _hydrolog_imports() -> list[tuple[str, str | None]]:
    """Every ``import hydrolog…`` and ``from hydrolog… import name`` of Hydrograf."""
    found: set[tuple[str, str | None]] = set()
    for package in PACKAGES:
        for path in (BACKEND / package).rglob("*.py"):
            for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
                if isinstance(node, ast.ImportFrom) and node.level == 0:
                    module = node.module or ""
                    if module.split(".")[0] == "hydrolog":
                        found.update((module, alias.name) for alias in node.names)
                elif isinstance(node, ast.Import):
                    found.update(
                        (alias.name, None)
                        for alias in node.names
                        if alias.name.split(".")[0] == "hydrolog"
                    )
    return sorted(found, key=lambda pair: (pair[0], pair[1] or ""))


class TestHydrologsNames:
    def test_the_handoff_carries_hyetograph_type_that_hydrolog_reads(self, client):
        handoff = _handoff(client, hyetograph_type="block")
        payload = handoff["payload"]
        (subcatchment,) = [n for n in payload["nodes"] if n["type"] == "subcatchment"]
        rainfall = subcatchment["rainfall"]

        assert rainfall["hyetograph_type"] == "block"
        assert "hietogram_type" not in rainfall
        # Hydrolog 0.11.1 reads the field without a deprecation of its own
        with warnings.catch_warnings():
            warnings.simplefilter("error", DeprecationWarning)
            checked = network_document(
                *payload["nodes"],
                timestep_min=payload.get("timestep_min"),
            )
            tables = network_tables(payload)
        assert checked["nodes"] == payload["nodes"]
        assert f"hydrolog_node-hydrograph_{subcatchment['id']}.csv" in tables

    def test_hydrografs_imports_of_hydrolog_raise_no_deprecation(self):
        imports = _hydrolog_imports()
        assert ("hydrolog.precipitation", "BetaHyetograph") in imports
        script = (
            "import importlib, json, sys, warnings\n"
            "warnings.simplefilter('error', DeprecationWarning)\n"
            "for module, name in json.loads(sys.argv[1]):\n"
            "    imported = importlib.import_module(module)\n"
            "    if name is not None and name != '*':\n"
            "        getattr(imported, name)\n"
            "for module in sys.argv[2:]:\n"
            "    importlib.import_module(module)\n"
        )

        run = subprocess.run(
            [
                sys.executable,
                "-c",
                script,
                json.dumps(imports),
                "api.main",
                "core.formula_versions",
                "core.handoff",
                "scripts.analyze_watershed",
            ],
            cwd=BACKEND,
            capture_output=True,
            text=True,
            check=False,
        )

        assert run.returncode == 0, run.stderr
