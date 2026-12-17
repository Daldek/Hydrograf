"""
The API page (Nogat AGI-6.12, standard 1.11; api/endpoints/api_docs.py).

The server answers the kit's three files at `/api/v1/docs/` byte for byte as the kit
ships them (DEV-15.6), no-cache with an ETag, under a CSP that names no other origin;
`/api/v1/docs` answers 308 to the folder. The page's addresses are relative, so it reads
right under a mount prefix. FastAPI's own pages are off: no release served them through
nginx, so `/docs` and `/redoc` have no former address to keep and are not found.
"""

import hashlib
import re
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin

import pytest
from fastapi.testclient import TestClient
from starlette.applications import Starlette
from starlette.routing import Mount

from api.main import app

PACKAGED = Path(__file__).resolve().parents[2] / "api" / "nogat"
# SHA-256 of the files in Nogat's design/kit/nogat-kit.json, kit 1.6.0
KIT = {
    "nogat-api-docs.html": (
        "fe84984972658377323e05506081d3f30555bf9e57d3e20cc94930ae85e15c21"
    ),
    "nogat-api-docs.js": (
        "2997cc3b81eb13c6d32a8fa8900e25b3bc5a505f6c9b1ad172b378fb1dfbe236"
    ),
    "nogat-api-docs.css": (
        "7591bfb94d0e336a727fbfc3c4227f49846323290891aa5497d3e8fee2dc5500"
    ),
}
FILES = [
    ("/api/v1/docs/", "nogat-api-docs.html", "text/html; charset=utf-8"),
    (
        "/api/v1/docs/nogat-api-docs.js",
        "nogat-api-docs.js",
        "text/javascript; charset=utf-8",
    ),
    (
        "/api/v1/docs/nogat-api-docs.css",
        "nogat-api-docs.css",
        "text/css; charset=utf-8",
    ),
]
KEYWORD = re.compile(r"^'[a-z-]+'$")


@pytest.fixture
def client():
    return TestClient(app)


def _policy(header: str) -> dict[str, list[str]]:
    directives: dict[str, list[str]] = {}
    for part in header.split(";"):
        words = part.split()
        if words:
            directives[words[0]] = words[1:]
    return directives


class _Addresses(HTMLParser):
    """The addresses a page loads: its style sheets, scripts and the document."""

    def __init__(self) -> None:
        super().__init__()
        self.found: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        for name in ("href", "src", "openapi"):
            if values.get(name) and tag in ("link", "script", "nogat-api-docs"):
                self.found.append(values[name] or "")


def test_the_packaged_files_are_the_kits():
    hashes = {
        name: hashlib.sha256((PACKAGED / name).read_bytes()).hexdigest() for name in KIT
    }

    assert hashes == KIT


@pytest.mark.parametrize(("path", "name", "media_type"), FILES)
def test_a_file_of_the_page_is_answered_as_the_kit_ships_it(
    client, path, name, media_type
):
    response = client.get(path)

    assert response.status_code == 200
    assert response.headers["content-type"] == media_type
    assert response.content == (PACKAGED / name).read_bytes()
    assert hashlib.sha256(response.content).hexdigest() == KIT[name]
    assert response.headers["cache-control"] == "no-cache"
    assert response.headers["etag"]


@pytest.mark.parametrize(("path", "name", "media_type"), FILES)
def test_a_file_of_the_page_answers_head_with_the_same_headers(
    client, path, name, media_type
):
    get = client.get(path)
    head = client.head(path)

    assert head.status_code == 200
    assert head.content == b""
    for header in ("content-type", "cache-control", "etag", "content-security-policy"):
        assert head.headers[header] == get.headers[header]


@pytest.mark.parametrize(("path", "name", "media_type"), FILES)
def test_the_policy_of_a_file_names_no_other_origin(client, path, name, media_type):
    policy = _policy(client.get(path).headers["content-security-policy"])

    assert policy["default-src"] == ["'self'"]
    for directive in ("script-src", "style-src", "connect-src"):
        assert policy.get(directive, policy["default-src"]) == ["'self'"]
    assert all(
        KEYWORD.match(source) for sources in policy.values() for source in sources
    )


@pytest.mark.parametrize(("path", "name", "media_type"), FILES)
def test_a_file_the_browser_holds_is_not_modified(client, path, name, media_type):
    etag = client.get(path).headers["etag"]

    response = client.get(path, headers={"If-None-Match": etag})

    assert response.status_code == 304
    assert response.content == b""
    assert response.headers["etag"] == etag
    assert response.headers["cache-control"] == "no-cache"


@pytest.mark.parametrize("method", ["GET", "HEAD"])
def test_the_page_without_its_slash_is_redirected_to_the_folder(client, method):
    response = client.request(method, "/api/v1/docs", follow_redirects=False)

    assert response.status_code == 308
    assert response.headers["location"] == "docs/"


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/api/v1/docs/other"])
def test_no_other_documentation_page_is_served(client, path):
    response = client.get(path)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "not_found"


def test_the_page_is_no_operation_of_the_document(client):
    paths = client.get("/api/v1/openapi.json").json()["paths"]

    assert not [path for path in paths if path.startswith("/api/v1/docs")]


@pytest.mark.parametrize("prefix", ["", "/hydrograf"])
def test_every_address_of_the_page_reaches_its_file_under_a_prefix(prefix):
    client = TestClient(Starlette(routes=[Mount(prefix, app)]))
    folder = client.get(f"{prefix}/api/v1/docs", follow_redirects=False)
    page_url = urljoin(
        f"http://testserver{prefix}/api/v1/docs", folder.headers["location"]
    )
    page = client.get(page_url)
    addresses = _Addresses()
    addresses.feed(page.text)

    reached = {
        address: client.get(urljoin(page_url, address)) for address in addresses.found
    }

    assert page_url == f"http://testserver{prefix}/api/v1/docs/"
    assert page.content == (PACKAGED / "nogat-api-docs.html").read_bytes()
    assert set(reached) == {
        "nogat-api-docs.css",
        "nogat-api-docs.js",
        "../openapi.json",
    }
    assert all(response.status_code == 200 for response in reached.values())
    assert reached["../openapi.json"].json()["info"]["title"] == "Hydrograf API"
