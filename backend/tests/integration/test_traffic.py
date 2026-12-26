"""
The request limits of every request (api/traffic.py; ADR-084).

Nogat AGI-6.9, AGI-6.10: on a server without its clients' keys the routes are limited
per client address, the right-most address of `X-Forwarded-For` that is not on the
network of nginx, believed only from that network; over the limit the answer is the
problem `rate_limited` with `Retry-After`; a client holds at most 2 active jobs; no log
holds the address. The limits per key are in `test_front_key.py`.
"""

import dataclasses
import json
import logging
import threading
from collections.abc import Iterator
from contextlib import nullcontext
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from tuga import Client

from api import catalog
from api.envelope import Outcome
from api.jobs import JobStore
from api.main import app
from api.traffic import Traffic
from core.config import Settings
from core.database import get_db
from tests.stand_in import StandIn

# The hops of a request through the Cloudflare Tunnel or Latarnik: the proxy on the
# host sends the client's address in X-Forwarded-For, nginx appends its own peer, that
# proxy seen from the Docker network, and nginx's container calls the API
NGINX = ("172.18.0.3", 50000)
HOST = "172.18.0.1"
CLIENT = "203.0.113.77"
THROUGH_TUNNEL = {"X-Forwarded-For": f"{CLIENT}, {HOST}"}
# Another client behind the same proxy and nginx
OTHER_CLIENT = "198.51.100.4"
OTHER_THROUGH_TUNNEL = {"X-Forwarded-For": f"{OTHER_CLIENT}, {HOST}"}
# The client as the layer names it
VISITOR = Client(CLIENT)
JOBS = "/api/v1/jobs"
HYDROGRAPH_JOB = {
    "command": "hydrograph generate",
    "options": {
        "latitude": 52.23,
        "longitude": 21.01,
        "duration_min": 60,
        "precipitation_mm": 45.0,
    },
}


@pytest.fixture
def traffic():
    """Install the traffic of a new process with the given limit and return it."""

    def install(limit: int = 2) -> Traffic:
        state = Traffic(
            Settings(
                hydrograf_request_limit=limit,
                hydrograf_request_window=60,
            )
        )
        app.state.traffic = state
        return state

    return install


@pytest.fixture
def client():
    return TestClient(app, client=NGINX)


@pytest.fixture
def held_jobs(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Keep every job of ``hydrograph generate`` running until the test ends."""
    release = threading.Event()

    def hold(options: object, db: object) -> Outcome:
        release.wait(60)
        return StandIn({})

    command = dataclasses.replace(catalog.BY_NAME["hydrograph generate"], run=hold)
    monkeypatch.setitem(catalog.BY_NAME, command.name, command)
    store = JobStore(None, session=lambda: nullcontext(MagicMock()))
    monkeypatch.setattr(app.state, "jobs", store)
    yield
    release.set()


class TestClientAddress:
    """Who a request is, by its peer and its `X-Forwarded-For` (`api/front.py`)."""

    @pytest.mark.parametrize(
        ("peer", "forwarded", "same_client"),
        [
            # Through the tunnel: the proxy on the host put the client before its hop
            (NGINX, f"{CLIENT}, {HOST}", True),
            # Straight to nginx, whose peer is then the client
            (NGINX, CLIENT, True),
            # A header of the client's own before the address its proxy saw
            (NGINX, f"192.0.2.66, {CLIENT}, {HOST}", True),
            (NGINX, f"{CLIENT}, {OTHER_CLIENT}, {HOST}", False),
            # A peer outside the network of nginx is the client, whatever it says: also
            # one on the operator's own network
            ((OTHER_CLIENT, 50000), CLIENT, False),
            (("192.168.1.20", 50000), CLIENT, False),
            # Left of what is no address nothing is believed
            (NGINX, f"{CLIENT}, unknown, {HOST}", False),
        ],
    )
    def test_a_request_counts_for_its_client(
        self, traffic, client, peer, forwarded, same_client
    ):
        traffic(limit=1)
        client.get("/api/v1/server", headers=THROUGH_TUNNEL)

        response = TestClient(app, client=peer).get(
            "/api/v1/server", headers={"X-Forwarded-For": forwarded}
        )

        assert response.status_code == (429 if same_client else 200)


class TestRequestLimit:
    def test_over_the_limit_a_route_answers_the_problem_rate_limited(
        self, traffic, client
    ):
        traffic(limit=2)
        headers = {**THROUGH_TUNNEL, "Accept-Language": "pl"}
        first = [
            client.get("/api/v1/server", headers=headers).status_code for _ in "ab"
        ]

        response = client.get("/api/v1/server", headers=headers)

        assert first == [200, 200]
        assert response.status_code == 429
        assert response.headers["content-type"] == "application/problem+json"
        wait = int(response.headers["Retry-After"])
        assert 1 <= wait <= 60
        problem = response.json()
        assert problem["code"] == "rate_limited"
        assert problem["detail"] == f"Zbyt wiele żądań. Spróbuj ponownie za {wait} s."
        assert problem["details"] == {
            "reason": "request_limit",
            "retry_after_s": wait,
            "limit": 2,
            "window_s": 60,
        }

    def test_two_clients_behind_one_proxy_are_limited_apart(self, traffic, client):
        traffic(limit=1)
        first = client.get("/api/v1/server", headers=THROUGH_TUNNEL)

        second = client.get("/api/v1/server", headers=THROUGH_TUNNEL)
        other = client.get("/api/v1/server", headers=OTHER_THROUGH_TUNNEL)

        assert (first.status_code, second.status_code) == (200, 429)
        assert other.status_code == 200

    def test_two_clients_behind_one_proxy_hold_their_jobs_apart(
        self, client, held_jobs
    ):
        first = [
            client.post(JOBS, json=HYDROGRAPH_JOB, headers=THROUGH_TUNNEL).status_code
            for _ in "ab"
        ]

        third = client.post(JOBS, json=HYDROGRAPH_JOB, headers=THROUGH_TUNNEL)
        other = client.post(JOBS, json=HYDROGRAPH_JOB, headers=OTHER_THROUGH_TUNNEL)

        assert first == [202, 202]
        assert third.status_code == 429
        assert third.json()["code"] == "rate_limited"
        assert third.json()["details"]["reason"] == "job_limit"
        assert other.status_code == 202

    def test_health_checks_are_not_limited(self, traffic, client):
        traffic(limit=1)
        app.dependency_overrides[get_db] = lambda: MagicMock()
        try:
            statuses = {client.get("/health").status_code for _ in range(3)}
        finally:
            app.dependency_overrides.clear()

        assert statuses == {200}
        assert client.get("/api/v1/server", headers=THROUGH_TUNNEL).status_code == 200

    def test_the_admin_panel_stays_under_the_limit(self, traffic, client):
        traffic(limit=1)
        page = client.get("/admin/", headers=THROUGH_TUNNEL)

        response = client.get("/api/admin/resources", headers=THROUGH_TUNNEL)

        assert page.status_code == 200
        assert response.status_code == 429
        assert response.json()["code"] == "rate_limited"
        assert response.headers["cache-control"] == "no-store"

    def test_map_tiles_have_a_limit_of_their_own(self, traffic):
        state = traffic(limit=1)
        tile = "/ogcapi/collections/x/tiles/WebMercatorQuad/12/1370/2240"

        assert all(state.check(tile, VISITOR) is None for _ in range(10))
        refusal = state.check(tile, VISITOR)

        assert refusal is not None
        assert (refusal.reason, refusal.limit.limit) == ("tile_limit", 10)
        assert state.check("/api/v1/server", VISITOR) is None


def test_no_log_holds_the_client_address(traffic, client, log_records, caplog):
    traffic(limit=3)

    with caplog.at_level(logging.DEBUG):
        for path in ("/api/v1/server", "/admin/", "/api/v1/nothing", "/api/v1/server"):
            client.get(path, headers={**THROUGH_TUNNEL, "User-Agent": "Firefox/1"})

    records = log_records()
    # The refusal of the limit is logged too: the access log is outermost
    assert [r["status"] for r in records if r["kind"] == "access"] == [
        200,
        200,
        404,
        429,
    ]
    for text in [json.dumps(r) for r in records] + [
        r.getMessage() for r in caplog.records
    ]:
        assert CLIENT not in text
        assert "172.18.0" not in text


@pytest.mark.parametrize(
    ("path", "tile"),
    [
        ("/ogcapi/collections/x/tiles/WebMercatorQuad/10/330/560", True),
        ("/ogcapi/collections/x/map/tiles/WebMercatorQuad/10/330/560", True),
        ("/ogcapi/collections/x/tiles/WebMercatorQuad", False),
        ("/ogcapi/collections", False),
    ],
)
def test_the_tiles_have_the_limit_of_tiles(path, tile):
    traffic = Traffic(Settings(hydrograf_request_limit=1))

    traffic.check(path, VISITOR)
    second = traffic.check(path, VISITOR)

    assert (second is None) == tile
