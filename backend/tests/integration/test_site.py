"""The operator's page, and what the former addresses of the front end answer.

The pages are the front's (ADR-104): Hydrograf has the operator's page at /admin/ alone,
and every former address is the problem ``not_found``, never a page.
"""

import re
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from api.endpoints.admin_page import FILES
from api.main import app
from core.attribution import SOILGRIDS_SOURCE
from core.database import get_db


def _gugik(products: str) -> str:
    """G of the products, without an instance.json that dates them."""
    return (
        f"Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, {products} "
        "(wytworzono b.d., pozyskano b.d.); dane przetworzone"
    )


# Every line of the service: G and SG of a catchment (DEV-20.4), and the lines of each
# kind of the map's layers. The design depth is the user's: no line (ADR-099)
LINES = {
    "attribution": [_gugik("NMT, BDOT10k"), SOILGRIDS_SOURCE],
    "terms_notice": [],
    "layers": {
        "elevation": {"attribution": [_gugik("NMT")], "terms_notice": []},
        "drainage": {"attribution": [_gugik("NMT, BDOT10k")], "terms_notice": []},
        "topography": {"attribution": [_gugik("BDOT10k")], "terms_notice": []},
        "soils": {
            "attribution": [_gugik("BDOT10k"), SOILGRIDS_SOURCE],
            "terms_notice": [],
        },
    },
}


@pytest.fixture
def client():
    return TestClient(app)


@pytest.mark.parametrize(
    "path",
    [
        "/index.html",
        "/guide/",
        "/instrukcja/",
        "/terms.html",
        "/regulamin.html",
        "/js/app.js",
        "/data/instance.json",
        "/tiles/tiles_metadata.json",
        "/admin/no-such-file.js",
        "/admin/../main.py",
    ],
)
def test_a_former_address_of_the_front_end_is_not_found(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"


@pytest.mark.parametrize(
    "path",
    [
        "/api/",
        "/api/no-such-route",
        "/api/delineate-watershed",
        "/api/v1/gui",
        "/api/v1/terms",
        "/api/v1/feedback",
        "/api/v1/downloads",
        "/api/v1/admin/feedback",
        "/api/v1/admin/stats",
        "/api/v1/admin/status",
        "/api/tiles/streams/12/2240/1370.pbf",
        "/api/tiles/sewer/12/2240/1370.pbf",
    ],
)
def test_an_unknown_path_under_api_is_the_problem_not_found(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "not_found"
    assert response.json()["details"] == {"reason": "route_not_found", "path": path}


def test_the_operators_page_and_all_its_files_are_served_without_a_key(client):
    page = client.get("/admin/")
    addresses = re.findall(r'(?:src|href)="([^"#][^"]*)"', page.text)
    files = {f"/admin/{f.relative_to(FILES)}" for f in FILES.rglob("*") if f.is_file()}

    assert page.status_code == 200
    assert "'self'" in page.headers["content-security-policy"]
    assert page.headers["cache-control"] == "no-store"
    # Relative, so that the page reads behind a proxy's prefix
    assert addresses
    assert not [a for a in addresses if a.startswith(("/", "http", ".."))]
    for path in files | {f"/admin/{a}" for a in addresses}:
        assert client.get(path).status_code == 200, path


def test_the_bare_address_of_the_operators_page_leads_to_it_relatively(client):
    response = client.get("/admin", follow_redirects=False)

    assert (response.status_code, response.headers["location"]) == (308, "admin/")


def test_the_module_of_the_area_map_has_a_script_s_type(client):
    module = client.get("/admin/vendor/maplibre-gl-6.14.0/maplibre-gl.mjs")

    assert module.headers["content-type"].startswith("text/javascript")


def test_the_lines_need_no_database(client):
    # The lines are the instance's: a database that fails changes none of them
    session = MagicMock()
    session.execute.side_effect = OperationalError("SELECT", {}, Exception())
    app.dependency_overrides[get_db] = lambda: session
    try:
        response = client.get("/api/v1/layers/attribution")
    finally:
        app.dependency_overrides.pop(get_db, None)

    assert response.status_code == 200
    assert response.json()["result"] == {
        "schema": "hydrograf-layer-attribution/1",
        **LINES,
    }
