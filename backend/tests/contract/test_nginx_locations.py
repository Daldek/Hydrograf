"""
Contract: nginx answers an unknown path with 404, never the start page (DEV-15.20).

The locations of `docker/nginx.conf` and of its TLS variant
`docker/nginx-ssl.conf.template` are read and a path is matched as nginx matches it: the
exact location (`=`), else nginx's 301 to a proxied folder for the folder's name without
its slash, else the longest prefix, which ends the search when it is `^~`, else the
first regular expression in the file's order, else that longest prefix. Every path below
`/api/` is the API's, which answers the problem `not_found` for a route it does not have
and checks the admin key first at and below `/api/admin` and `/api/v1/admin`: no regular
expression of the static files takes such a path. The kit's API page at `/api/v1/docs/`
(Nogat AGI-6.12) and its two files reach the API, whose CSP alone they carry, and the
page's address without its slash the API's 308. `location /` sends a file or a folder's
`index.html` and is 404 otherwise; FastAPI's former `/docs` and `/redoc` were never the
site's, so they stay the front end's.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import pytest

REPOSITORY = Path(__file__).resolve().parents[3]
CONFIGURATIONS = ("docker/nginx.conf", "docker/nginx-ssl.conf.template")
LOCATION = re.compile(r"^location\s+(?:(=|\^~|~\*|~)\s+)?(\S+)\s*\{$")


@dataclass(frozen=True)
class Location:
    """A location of the site's server: its modifier, argument and directives."""

    modifier: str
    argument: str
    directives: tuple[str, ...]

    @property
    def name(self) -> str:
        return f"{self.modifier} {self.argument}".strip()


def _locations(name: str) -> list[Location]:
    """The locations of the last server of the file, the one that serves the site."""
    servers: list[list[Location]] = []
    depth = 0
    current: tuple[str, str, list[str]] | None = None
    for line in (REPOSITORY / name).read_text(encoding="utf-8").splitlines():
        stripped = line.split("#", 1)[0].strip()
        if not stripped:
            continue
        if stripped == "server {":
            servers.append([])
        location = LOCATION.match(stripped)
        if location and current is None:
            current = (location.group(1) or "", location.group(2), [])
        elif current is not None and stripped != "}":
            current[2].append(stripped)
        if stripped.endswith("{"):
            depth += 1
        elif stripped == "}":
            depth -= 1
            if current is not None:
                servers[-1].append(Location(current[0], current[1], tuple(current[2])))
                current = None
    assert depth == 0
    return servers[-1]


def _match(locations: list[Location], path: str) -> Location:
    """The location nginx picks for ``path``."""
    for location in locations:
        if location.modifier == "=" and location.argument == path:
            return location
    for location in locations:
        if location.argument == path + "/" and any(
            directive.startswith("proxy_pass ") for directive in location.directives
        ):
            return Location("301", location.argument, ())
    prefixes = [
        location
        for location in locations
        if location.modifier in ("", "^~") and path.startswith(location.argument)
    ]
    longest = max(prefixes, key=lambda location: len(location.argument))
    if longest.modifier == "^~":
        return longest
    for location in locations:
        if location.modifier in ("~", "~*"):
            flags = re.IGNORECASE if location.modifier == "~*" else 0
            if re.search(location.argument, path, flags):
                return location
    return longest


@pytest.mark.parametrize("name", CONFIGURATIONS)
@pytest.mark.parametrize(
    ("path", "expected"),
    [
        # Unknown paths below /api/: the API, whatever their ending
        ("/api/", "^~ /api/"),
        ("/api/no-such-route", "^~ /api/"),
        ("/api/delineate-watershed", "^~ /api/"),
        ("/api/no-such-file.js", "^~ /api/"),
        ("/api/no-such-page.html", "^~ /api/"),
        ("/api/v1/no-such-route.css", "^~ /api/v1/"),
        ("/api/admin", "= /api/admin"),
        ("/api/admin/no-such-route.js", "^~ /api/admin/"),
        ("/api/admin/no-such-tile.pbf", "^~ /api/admin/"),
        ("/api/v1/admin", "^~ /api/v1/"),
        ("/api/v1/admin/resources", "^~ /api/v1/"),
        # The API's own locations keep winning
        ("/api/v1/watershed/delineate", "^~ /api/v1/"),
        ("/api/admin/resources", "^~ /api/admin/"),
        ("/api/admin/bootstrap/stream", "= /api/admin/bootstrap/stream"),
        ("/api/v1/admin/status", "^~ /api/v1/"),
        ("/api/tiles/streams/10/560/330.pbf", "^~ /api/tiles/"),
        ("/ogcapi/", "^~ /ogcapi/"),
        ("/ogcapi/collections", "^~ /ogcapi/"),
        ("/health", "= /health"),
        # The API page and its files (Nogat AGI-6.12), not the static .js and .css
        ("/api/v1/docs", "= /api/v1/docs"),
        ("/api/v1/docs/", "^~ /api/v1/docs/"),
        ("/api/v1/docs/nogat-api-docs.js", "^~ /api/v1/docs/"),
        ("/api/v1/docs/nogat-api-docs.css", "^~ /api/v1/docs/"),
        ("/api/v1/openapi.json", "^~ /api/v1/"),
        # The pages, the files and the former guide
        ("/", "/"),
        ("/guide/", "/"),
        ("/index.html", "~* \\.html$"),
        ("/terms.html", "~* \\.html$"),
        ("/admin", "= /admin"),
        ("/admin/", "/"),
        ("/admin/index.html", "= /admin/index.html"),
        ("/admin/admin.js", "~ ^/admin/.+\\.(css|js)$"),
        ("/instrukcja/index.html", "~ ^/instrukcja(?:/(\\S*))?$"),
        ("/js/app.js", "~* \\.(css|js|mjs|ico|svg)$"),
        ("/nogat/og-image.png", "/"),
        ("/data/instance.json", "^~ /data/"),
        ("/tiles/tiles_metadata.json", "^~ /tiles/"),
        # Any other path: location /, 404 without a file
        ("/no-such-page", "/"),
        ("/healthz", "/"),
        ("/docs", "/"),
        ("/redoc", "/"),
    ],
)
def test_a_path_reaches_its_location(name, path, expected):
    assert _match(_locations(name), path).name == expected


@pytest.mark.parametrize("name", CONFIGURATIONS)
def test_every_location_below_api_ends_the_search(name):
    below_api = [
        location
        for location in _locations(name)
        if location.argument.startswith("/api/")
    ]

    assert {location.modifier for location in below_api} <= {"^~", "="}
    assert "^~ /api/" in {location.name for location in below_api}


@pytest.mark.parametrize("name", CONFIGURATIONS)
def test_every_other_path_below_api_is_passed_to_the_api(name):
    api = next(location for location in _locations(name) if location.name == "^~ /api/")

    # Without a URI, so the API sees the path it was asked and names it as instance
    assert "proxy_pass http://api_backend;" in api.directives


@pytest.mark.parametrize("name", CONFIGURATIONS)
def test_the_static_files_have_no_fallback_to_the_start_page(name):
    static = next(location for location in _locations(name) if location.name == "/")

    assert [d for d in static.directives if d.startswith("try_files")] == [
        "try_files $uri $uri/ =404;"
    ]


@pytest.mark.parametrize("name", CONFIGURATIONS)
def test_the_api_page_carries_the_apis_policy_alone(name):
    page = next(
        location for location in _locations(name) if location.name == "^~ /api/v1/docs/"
    )
    headers = {d.split()[1] for d in page.directives if d.startswith("add_header ")}

    # A header of its own keeps the server's off, the map's CSP among them; the API
    # sends the page's CSP and nosniff, so nginx repeats neither
    assert headers
    assert not headers & {"Content-Security-Policy", "X-Content-Type-Options"}
    assert "proxy_pass http://api_backend;" in page.directives
