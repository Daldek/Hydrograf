"""Contract: every document of the catalog has a published schema (AGI-4.1).

The files are those the script writes from the models; the fixture
``_answers_keep_their_schemas`` of ``tests/conftest.py`` holds the answer of every
command that any test runs against them.
"""

import json
from typing import Any

import pytest
from jsonschema import Draft202012Validator

from api.catalog import COMMANDS
from core.field_names import RENAMED
from scripts import generate_schemas

SCHEMAS: dict[str, Any] = {
    path.name: json.loads(path.read_text(encoding="utf-8"))
    for path in generate_schemas.DIRECTORY.glob("*.schema.json")
}
NOGATS = {"hydrograf-commands/1", "hydrograf-command-list/1"}


def test_the_files_are_those_the_models_give():
    assert generate_schemas.stale() == []


def test_every_document_of_the_catalog_has_one():
    documents = {command.result for command in COMMANDS} - NOGATS

    assert set(SCHEMAS) == {generate_schemas.file_name(name) for name in documents}


@pytest.mark.parametrize("name", sorted(SCHEMAS))
def test_a_schema_names_its_document_and_stays_open(name):
    schema = SCHEMAS[name]

    Draft202012Validator.check_schema(schema)
    assert schema["$id"].endswith(f"/schemas/{name}")
    assert schema["properties"]["schema"] == {"const": schema["title"]}
    assert "schema" in schema["required"]
    # A field of a later version is no error (DAT-6.1)
    assert '"additionalProperties": false' not in json.dumps(schema)


def _objects(node: Any) -> list[dict[str, Any]]:
    if isinstance(node, list):
        return [found for item in node for found in _objects(item)]
    if not isinstance(node, dict):
        return []
    own = [node] if isinstance(node.get("properties"), dict) else []
    return own + [found for value in node.values() for found in _objects(value)]


def test_a_renamed_field_stands_under_both_names_and_one_is_needed():
    objects = [found for schema in SCHEMAS.values() for found in _objects(schema)]
    renamed = {
        old
        for found in objects
        for old in found["properties"]
        if old in RENAMED and found["properties"][old].get("deprecated")
    }

    assert renamed == set(RENAMED)
    for found in objects:
        for old in renamed & found["properties"].keys():
            assert RENAMED[old] in found["properties"]
    soils = SCHEMAS["hydrograf-watershed-1.schema.json"]["$defs"]["HsgCategory"]
    category = Draft202012Validator(soils)
    whole = {"group": "B", "area_m2": 1.0}
    assert category.is_valid({**whole, "percentage": 10.0})
    assert category.is_valid({**whole, "area_percent": 10.0})
    assert not category.is_valid(whole)
