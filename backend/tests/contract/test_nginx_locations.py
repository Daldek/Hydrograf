"""
Contract: nginx passes everything to the API and serves no file (ADR-104).

The locations of `docker/nginx.conf` and of its TLS variant
`docker/nginx-ssl.conf.template` are read and a path is matched as nginx matches it: the
exact location (`=`), else nginx's 301 to a proxied folder for the folder's name without
its slash, else the longest prefix. An unknown path is the API's problem `not_found`
(Nogat DEV-15.20), and `/api/admin` its admin route, which checks the key first.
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
    return max(
        (
            one
            for one in locations
            if path.startswith(one.argument) and one.modifier != "="
        ),
        key=lambda location: len(location.argument),
    )


@pytest.mark.parametrize("name", CONFIGURATIONS)
@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("/", "/"),
        ("/no-such-page.html", "/"),
        ("/health", "/"),
        ("/admin", "/"),
        ("/admin/shell.js", "/"),
        ("/ogcapi/collections", "/"),
        ("/api/v1/watershed/delineate", "/"),
        ("/api/v1/docs", "/"),
        ("/api/v1/admin", "/"),
        ("/api/no-such-route.css", "/"),
        ("/api/admin", "= /api/admin"),
        ("/api/admin/sewer/upload", "^~ /api/admin/"),
        ("/api/admin/bootstrap/stream", "= /api/admin/bootstrap/stream"),
    ],
)
def test_a_path_reaches_its_location(name, path, expected):
    assert _match(_locations(name), path).name == expected


@pytest.mark.parametrize("name", CONFIGURATIONS)
def test_every_location_is_the_api_s(name):
    for location in _locations(name):
        # Without a URI, so the API sees the path it was asked
        assert "proxy_pass http://api_backend;" in location.directives, location
        # One of its own would drop those of the server, the client's address among them
        own = [d for d in location.directives if d.startswith(("proxy_set", "add_"))]
        assert own == [], location


def test_there_is_no_front_end():
    assert not (REPOSITORY / "frontend").exists()
