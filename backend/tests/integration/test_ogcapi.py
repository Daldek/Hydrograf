"""The OGC API of the map's layers at ``/ogcapi/`` (Nogat AGI-6.9, ADR-100).

The documents are checked against the schemas OGC publishes
(``fixtures/ogc/ogcapi-tiles-1.schemas.json``), the links against what a client of the
standard follows: absolute, at the address the client itself used.
"""

import json
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from jsonschema import Draft202012Validator

from api.main import app
from core.config import get_settings
from core.database import get_db

SCHEMAS = json.loads(
    (Path(__file__).parents[1] / "fixtures/ogc/ogcapi-tiles-1.schemas.json").read_text(
        encoding="utf-8"
    )
)
# The ids of Nogat's registry (`interfaces.ogcapi` of ecosystem.yaml): permanent, so a
# change of this list is a change for every client
IDS = [
    "hydrograf-streams-10000",
    "hydrograf-streams-100000",
    "hydrograf-streams-1000000",
    "hydrograf-streams-10000000",
    "hydrograf-land-cover",
]
EXTENT = (15.88, 50.98, 16.04, 51.05)
# The API's peer behind nginx: a private hop
PROXY = ("172.18.0.5", 40000)
OUTSIDE = ("203.0.113.7", 40000)


def problems(document: object, schema: str) -> list[str]:
    """What of ``document`` OGC's schema refuses."""
    validator = Draft202012Validator(
        {"$ref": f"#/components/schemas/{schema}", **SCHEMAS}
    )
    return [error.message for error in validator.iter_errors(document)]


def client(peer: tuple[str, int] = PROXY, extent: object = EXTENT) -> TestClient:
    """Return a client whose requests reach the API from ``peer``."""
    session = MagicMock()
    session.execute.return_value.one.return_value = extent
    app.dependency_overrides[get_db] = lambda: session
    return TestClient(app, base_url="http://maps.example:8080", client=peer)


@pytest.fixture(autouse=True)
def _own_database(monkeypatch):
    monkeypatch.setattr(get_settings(), "hydrograf_allowed_hosts", "maps.example")
    yield
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def prefixed(monkeypatch):
    monkeypatch.setattr(get_settings(), "hydrograf_proxy_prefix", True)


def hrefs(document: Any) -> list[str]:
    """Every ``href`` of a document but the providers' own pages."""
    if isinstance(document, dict):
        own = [document["href"]] if document.get("rel") not in (None, "license") else []
        return own + [h for value in document.values() for h in hrefs(value)]
    if isinstance(document, list):
        return [h for value in document for h in hrefs(value)]
    return []


@pytest.mark.parametrize(
    ("path", "schema"),
    [
        ("/ogcapi/", "landingPage"),
        ("/ogcapi/conformance", "confClasses"),
        ("/ogcapi/collections", "collections"),
        ("/ogcapi/collections/hydrograf-land-cover", "collectionInfo"),
        (
            "/ogcapi/collections/hydrograf-land-cover/tiles/WebMercatorQuad",
            "tileSet",
        ),
        ("/ogcapi/tileMatrixSets/WebMercatorQuad", "tileMatrixSet"),
    ],
)
def test_the_documents_are_valid(path, schema):
    response = client().get(path)

    assert response.status_code == 200, response.text
    assert problems(response.json(), schema) == []


def test_every_link_of_the_landing_page_answers():
    http = client()
    for href in hrefs(http.get("/ogcapi/").json()):
        assert http.get(href).status_code == 200, href


def test_the_collections_are_those_of_the_registry_with_their_lines():
    listed = client().get("/ogcapi/collections").json()["collections"]

    assert [collection["id"] for collection in listed] == IDS
    for collection in listed:
        assert "Główny Urząd Geodezji i Kartografii" in collection["attribution"]
        assert collection["attribution"] in collection["description"]
        assert "license" in {link["rel"] for link in collection["links"]}
        assert collection["extent"]["spatial"]["bbox"] == [list(EXTENT)]


def test_an_empty_table_has_no_extent():
    http = client(extent=(None, None, None, None))
    collection = http.get(f"/ogcapi/collections/{IDS[0]}").json()

    assert "extent" not in collection
    assert problems(collection, "collectionInfo") == []


def test_an_unknown_collection_is_a_problem():
    response = client().get("/ogcapi/collections/hydrograf-sewer")

    assert response.status_code == 404
    assert response.json()["details"]["reason"] == "unknown_collection"


@pytest.mark.parametrize(
    ("peer", "headers", "base"),
    [
        (PROXY, {}, "http://maps.example:8080"),
        (PROXY, {"X-Forwarded-Proto": "https"}, "https://maps.example:8080"),
        (PROXY, {"X-Forwarded-Proto": "gopher"}, "http://maps.example:8080"),
        (PROXY, {"X-Forwarded-Host": "evil.example"}, "http://maps.example:8080"),
        # The setting does not say that the proxy sets the prefix
        (PROXY, {"X-Forwarded-Prefix": "/water"}, "http://maps.example:8080"),
        # No proxy at the other end: the client's own word
        (OUTSIDE, {"X-Forwarded-Proto": "https"}, "http://maps.example:8080"),
    ],
    ids=["host", "scheme", "no-scheme", "forwarded-host", "prefix-unset", "no-proxy"],
)
def test_the_links_are_absolute_at_the_address_of_the_client(peer, headers, base):
    for path in ("/ogcapi/", "/ogcapi/collections"):
        for href in hrefs(client(peer).get(path, headers=headers).json()):
            assert href.startswith(f"{base}/"), href


@pytest.mark.parametrize(
    ("peer", "prefix", "path"),
    [
        (PROXY, "/water", "/water"),
        (PROXY, "/water/", "/water"),
        (PROXY, "", ""),
        (PROXY, "//evil.example", ""),
        (PROXY, "https://evil.example", ""),
        (OUTSIDE, "/water", ""),
    ],
)
@pytest.mark.usefixtures("prefixed")
def test_the_prefix_of_a_trusted_proxy_stands_in_every_link(peer, prefix, path):
    document = client(peer).get(
        "/ogcapi/", headers={"X-Forwarded-Prefix": prefix, "X-Forwarded-Proto": "http"}
    )

    for href in hrefs(document.json()):
        assert href.startswith(f"http://maps.example:8080{path}/"), href
        assert "evil" not in href


def test_the_server_document_names_the_landing_page():
    service = client().get("/api/v1/server").json()["services"][0]

    assert service["ogcapi"] == "../../ogcapi/"
