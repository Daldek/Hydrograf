"""
The pages of the public service and GET /api/v1/terms (api/endpoints/site.py; ADR-084),
whose provider lines the welcome window shows on every deployment, with or without an
operator.

A page of the front end is sent by nginx from the file the API names in
`X-Accel-Redirect`, except the start page, which the API sends with the Open Graph tags
that name Hydrograf's own address of `[nogat] gui` (Nogat DEV-15.18; ADR-094); the
regulamin is the filled page of the deployment, or a 404 with no link to it when the
deployment names no operator (Nogat DEV-15.7).
"""

import json
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

import api.endpoints.site
from api.main import app
from core.attribution import PMAXTP, SOILGRIDS_SOURCE
from core.config import get_settings
from core.database import get_db
from core.terms import Terms
from tests.contract.test_frontend_kit import FIXED_TAGS, TAGLINE, preview_tags

TERMS = Terms(
    page="<!doctype html><h1>Regulamin</h1>",
    operator_email="op@example.pl",
    version="1.1",
)


def _gugik(products: str) -> str:
    """G of the products, without an instance.json that dates them."""
    return (
        f"Źródło: Główny Urząd Geodezji i Kartografii – GUGiK, {products} "
        "(wytworzono b.d., pozyskano b.d.); dane przetworzone"
    )


# Every line of the service: PMAXTP's, then G and SG of a catchment (DEV-20.4), and
# the lines of each kind of the map's layers
LINES = {
    "attribution": [*PMAXTP.attribution, _gugik("NMT, BDOT10k"), SOILGRIDS_SOURCE],
    "terms_notice": list(PMAXTP.terms_notice),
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


@pytest.fixture
def terms(monkeypatch):
    """Serve the deployment's regulamin as given (None: no operator)."""

    def serve(value: Terms | None) -> None:
        monkeypatch.setattr(api.endpoints.site, "current_terms", lambda: value)

    return serve


@pytest.fixture
def pmaxtp():
    """Answer whether `precipitation_data` has rows; None: the database fails."""

    def held(rows: bool | None) -> None:
        session = MagicMock()
        if rows is None:
            session.execute.side_effect = OperationalError("SELECT", {}, Exception())
        else:
            session.execute.return_value.scalar.return_value = rows
        app.dependency_overrides[get_db] = lambda: session

    yield held
    app.dependency_overrides.pop(get_db, None)


@pytest.fixture
def gui(monkeypatch):
    """Give the deployment the table `gui` (HYDROGRAF_GUI, DEV-15.4) as JSON."""

    def give(table: dict[str, str]) -> None:
        monkeypatch.setenv("HYDROGRAF_GUI", json.dumps(table))
        get_settings.cache_clear()

    yield give
    get_settings.cache_clear()


@pytest.mark.parametrize("page", ["admin/index.html", "guide/index.html"])
@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_nginx_sends_the_file_of_a_page(client, page, method):
    response = client.request(method, f"/{page}")

    assert response.status_code == 200
    assert response.headers["X-Accel-Redirect"] == f"/_site/{page}"
    assert response.content == b""


@pytest.mark.parametrize(
    ("address", "base"),
    [
        ("https://hydrograf.example.pl/", "https://hydrograf.example.pl/"),
        ("https://example.pl/hydrograf", "https://example.pl/hydrograf/"),
    ],
)
def test_the_start_page_names_hydrograf_s_own_address(client, gui, address, base):
    gui({"hydrolog": "https://hydrolog.example.pl/", "hydrograf": address})

    # The request's Host is no address to publish
    response = client.get(
        "/index.html?basin=12&view=map", headers={"Host": "other.example"}
    )

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    assert response.headers["cache-control"] == "no-cache"
    assert "X-Accel-Redirect" not in response.headers
    assert preview_tags(response.text) == [
        *FIXED_TAGS,
        ("og:url", f"{base}?basin=12&view=map"),
        ("og:image", f"{base}nogat/og-image.png"),
        ("og:image:type", "image/png"),
        ("og:image:width", "1200"),
        ("og:image:height", "630"),
        ("og:image:alt", f"Hydrograf, Nogat ecosystem: {TAGLINE}"),
    ]
    assert f'content="{base}?basin=12&amp;view=map"' in response.text
    assert "og:address" not in response.text


def test_without_its_address_the_start_page_names_none(client, gui):
    gui({"hydrolog": "https://hydrolog.example.pl/"})

    response = client.get("/index.html?basin=12")

    assert response.status_code == 200
    assert preview_tags(response.text) == FIXED_TAGS
    assert "og:address" not in response.text


def test_the_start_page_answers_head(client, gui):
    gui({"hydrograf": "https://hydrograf.example.pl/"})

    response = client.head("/index.html")

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    assert "X-Accel-Redirect" not in response.headers


def test_a_start_page_the_api_cannot_read_is_sent_by_nginx(
    client, gui, monkeypatch, tmp_path
):
    gui({"hydrograf": "https://hydrograf.example.pl/"})
    monkeypatch.setattr(api.endpoints.site, "START_PAGE", tmp_path / "index.html")

    response = client.get("/index.html")

    assert response.status_code == 200
    assert response.headers["X-Accel-Redirect"] == "/_site/index.html"
    assert response.content == b""


@pytest.mark.parametrize("page", ["/other.html", "/admin.html"])
def test_an_unknown_page_is_not_found(client, page):
    assert client.get(page).status_code == 404


# nginx passes every path under /api/ to the API (Nogat DEV-15.20): the former routes
# before /api/v1, the former admin API and any other answer not_found, never a page
@pytest.mark.parametrize(
    "path",
    ["/api/", "/api/no-such-route", "/api/delineate-watershed", "/api/admin/status"],
)
def test_an_unknown_path_under_api_is_the_problem_not_found(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "not_found"
    assert response.json()["details"] == {"reason": "route_not_found", "path": path}


def test_regulamin_of_a_public_deployment(client, terms, pmaxtp):
    terms(TERMS)
    pmaxtp(True)

    response = client.get("/terms.html")

    assert response.status_code == 200
    assert response.headers["content-type"] == "text/html; charset=utf-8"
    assert response.headers["cache-control"] == "no-cache"
    assert response.text == TERMS.page
    assert client.get("/api/v1/terms").json() == {
        "url": "/terms.html",
        "operator_email": "op@example.pl",
        **LINES,
    }


@pytest.mark.parametrize("operator", [TERMS, None])
@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_the_former_address_of_the_regulamin_answers_308_to_it(
    client, terms, operator, method
):
    terms(operator)

    response = client.request(method, "/regulamin.html", follow_redirects=False)

    assert response.status_code == 308
    assert response.headers["location"] == "/terms.html"


def test_without_an_operator_there_is_no_regulamin(client, terms, pmaxtp):
    terms(None)
    pmaxtp(True)

    response = client.get("/terms.html")

    assert response.status_code == 404
    assert response.json()["details"]["reason"] == "terms_not_configured"
    assert client.get("/api/v1/terms").json() == {
        "url": None,
        "operator_email": None,
        **LINES,
    }


def test_an_instance_without_pmaxtp_names_no_pmaxtp_line(client, terms, pmaxtp):
    # Bootstrapped with --skip-precipitation: no design storm, no product of PMAXTP
    terms(TERMS)
    pmaxtp(False)

    info = client.get("/api/v1/terms").json()

    assert info["attribution"] == [_gugik("NMT, BDOT10k"), SOILGRIDS_SOURCE]
    assert info["terms_notice"] == []
    assert info["layers"] == LINES["layers"]


def test_the_pmaxtp_lines_stay_when_the_database_cannot_tell(client, terms, pmaxtp):
    terms(TERMS)
    pmaxtp(None)

    info = client.get("/api/v1/terms").json()

    assert info["attribution"] == LINES["attribution"]
    assert info["terms_notice"] == LINES["terms_notice"]
