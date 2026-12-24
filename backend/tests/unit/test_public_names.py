"""The public names of Hydrograf 0.8.1 with ``hyetograph`` (ADR-093, Test 16).

``hydrograph generate`` takes ``hyetograph_type``, ``hyetograph_alpha`` and
``hyetograph_beta``. Their names of 0.8.0, ``hietogram_*``, are refused like any other
unknown field. The catalog, OpenAPI and every output carry only the new names: the
result's metadata, ``hydrograph scenarios`` and the reason of an unknown type. Hydrograf
uses Hydrolog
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

OLD_NAMES = ("hietogram_type", "hietogram_alpha", "hietogram_beta")
NEW_NAMES = {"hyetograph_type", "hyetograph_alpha", "hyetograph_beta"}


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


class TestTheRemovedNames:
    @pytest.mark.parametrize("old_name", OLD_NAMES)
    def test_an_old_name_is_refused_never_ignored(self, client, old_name):
        """Ignored, it would give the hydrograph of the default storm."""
        response = _post(client, **{old_name: "block"})

        assert response.status_code == 400, response.text
        problem = response.json()
        assert problem["code"] == "validation_error"
        assert [(e["pointer"], e["type"]) for e in problem["errors"]] == [
            (f"/body/options/{old_name}", "extra_forbidden")
        ]


class TestOnlyTheNewNamesAreShown:
    def test_commands_schema_names_only_the_new_options(self):
        names = [o["name"] for o in options_of(BY_NAME["hydrograph generate"])]

        assert set(names) >= NEW_NAMES
        assert not [name for name in names if "hietogram" in name]

    def test_openapi_names_only_the_new_fields(self):
        schemas = app.openapi()["components"]["schemas"]
        request = schemas["HydrographRequest"]["properties"]

        assert set(request) >= NEW_NAMES
        # the Polish prose of a description may say „hietogramu”; no name has it
        assert "hietogram_" not in str(schemas)

    def test_the_result_names_only_hyetograph_type(self, client):
        result, _ = _result(_post(client, hyetograph_type="block"))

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
        assert ("hydrolog", "BetaHyetograph") in imports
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
