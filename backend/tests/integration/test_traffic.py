"""
The request limit and the daily totals of every request (api/traffic.py; ADR-084).

Nogat AGI-6.9, AGI-6.10, DEV-15.11: on a server without its clients' keys pages and API
routes are limited per client address, the right-most address of `X-Forwarded-For` that
is not on the network of nginx, believed only from that network; over the limit a page
answers a Polish page and a route the problem `rate_limited`, both with `Retry-After`;
a client holds at most 2 active jobs; no log holds the address; the day's totals count
visitors, pages, analyses and downloads and are stored at shutdown. The limits per key
are in `test_front_key.py`.
"""

import dataclasses
import datetime
import json
import logging
import threading
from collections.abc import Iterator
from contextlib import nullcontext
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from tuga import Client

import api.endpoints.site
import api.traffic
from api import catalog
from api.envelope import Outcome
from api.jobs import JobStore
from api.main import app
from api.traffic import Traffic
from core.config import Settings
from core.database import get_db
from core.usage import DailyUsage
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
def traffic(tmp_path):
    """Install the traffic of a new process with the given limit and return it."""

    def install(limit: int = 2) -> Traffic:
        state = Traffic(
            Settings(
                hydrograf_request_limit=limit,
                hydrograf_request_window=60,
                hydrograf_data_dir=str(tmp_path),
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
        client.get("/api/v1/gui", headers=THROUGH_TUNNEL)

        response = TestClient(app, client=peer).get(
            "/api/v1/gui", headers={"X-Forwarded-For": forwarded}
        )

        assert response.status_code == (429 if same_client else 200)


class TestRequestLimit:
    def test_over_the_limit_a_route_answers_the_problem_rate_limited(
        self, traffic, client
    ):
        traffic(limit=2)
        headers = {**THROUGH_TUNNEL, "Accept-Language": "pl"}
        first = [client.get("/api/v1/gui", headers=headers).status_code for _ in "ab"]

        response = client.get("/api/v1/gui", headers=headers)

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

    def test_over_the_limit_a_page_answers_a_polish_page(self, traffic, client):
        traffic(limit=1)
        first = client.get("/index.html", headers=THROUGH_TUNNEL)

        response = client.get("/index.html", headers=THROUGH_TUNNEL)

        assert first.status_code == 200
        assert response.status_code == 429
        assert response.headers["content-type"].startswith("text/html")
        wait = response.headers["Retry-After"]
        assert f"Zbyt wiele żądań. Spróbuj ponownie za {wait} s." in response.text
        assert "X-Accel-Redirect" not in response.headers

    def test_two_clients_behind_one_proxy_are_limited_apart(self, traffic, client):
        traffic(limit=1)
        first = client.get("/api/v1/gui", headers=THROUGH_TUNNEL)

        second = client.get("/api/v1/gui", headers=THROUGH_TUNNEL)
        other = client.get("/api/v1/gui", headers=OTHER_THROUGH_TUNNEL)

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

    def test_health_checks_are_neither_limited_nor_counted(self, traffic, client):
        state = traffic(limit=1)
        app.dependency_overrides[get_db] = lambda: MagicMock()
        try:
            statuses = {client.get("/health").status_code for _ in range(3)}
        finally:
            app.dependency_overrides.clear()

        assert statuses == {200}
        assert state.usage.totals()["visitors"] == 0
        assert client.get("/api/v1/gui", headers=THROUGH_TUNNEL).status_code == 200

    def test_the_admin_panel_stays_under_the_limit(self, traffic, client):
        traffic(limit=1)
        page = client.get("/admin/index.html", headers=THROUGH_TUNNEL)

        response = client.get("/api/v1/admin/status", headers=THROUGH_TUNNEL)

        assert page.status_code == 200
        assert response.status_code == 429
        assert response.json()["code"] == "rate_limited"
        assert response.headers["cache-control"] == "no-store"

    def test_map_tiles_have_a_limit_of_their_own(self, traffic):
        state = traffic(limit=1)
        tile = "/api/tiles/streams/12/2240/1370.pbf"

        assert all(state.check("GET", tile, VISITOR) is None for _ in range(10))
        refusal = state.check("GET", tile, VISITOR)

        assert refusal is not None
        assert (refusal.reason, refusal.limit.limit) == ("tile_limit", 10)
        assert state.check("GET", "/api/v1/gui", VISITOR) is None

    def test_feedback_has_a_stricter_limit_besides(self, traffic):
        state = traffic(limit=300)

        for _ in range(5):
            assert state.check("POST", "/api/v1/feedback", VISITOR) is None
        refusal = state.check("POST", "/api/v1/feedback", VISITOR)

        assert refusal is not None
        assert refusal.reason == "feedback_limit"
        assert 290 < refusal.wait_s <= 300
        assert state.check("GET", "/api/v1/gui", VISITOR) is None


def test_no_log_holds_the_client_address(traffic, client, log_records, caplog):
    traffic(limit=3)

    with caplog.at_level(logging.DEBUG):
        for path in ("/api/v1/gui", "/index.html", "/api/v1/nothing", "/api/v1/gui"):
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


class TestTotals:
    def test_pages_downloads_and_visitors_are_counted(
        self, traffic, client, monkeypatch
    ):
        state = traffic(limit=10)
        monkeypatch.setattr(api.endpoints.site, "current_terms", lambda: None)

        assert client.get("/index.html", headers=THROUGH_TUNNEL).status_code == 200
        assert client.head("/index.html", headers=THROUGH_TUNNEL).status_code == 200
        assert client.get("/terms.html", headers=THROUGH_TUNNEL).status_code == 404
        # A former address answers 308 and serves no page (ADR-093)
        former = client.get(
            "/regulamin.html", headers=THROUGH_TUNNEL, follow_redirects=False
        )
        assert former.status_code == 308
        assert (
            client.post("/api/v1/downloads", headers=THROUGH_TUNNEL).status_code == 204
        )

        assert state.usage.totals() == {
            "visitors": 1,
            "page_views": 1,
            "stations_opened": 0,
            "analyses_run": 0,
            "downloads": 1,
        }

    def test_the_admin_panel_counts_in_no_total(self, traffic, client):
        state = traffic(limit=10)

        page = client.get("/admin/index.html", headers=THROUGH_TUNNEL)
        refused = client.get("/api/v1/admin/stats", headers=THROUGH_TUNNEL)

        assert (page.status_code, refused.status_code) == (200, 401)
        assert set(state.usage.totals().values()) == {0}

    def test_an_analysis_counts_when_it_succeeds(self, traffic):
        state = traffic()

        state.count("GET", "/api/v1/watershed/delineate", 200)
        state.count("POST", "/api/v1/terrain/profile", 200)
        # A job of the hydrograph or the network counts when it starts
        state.count("POST", "/api/v1/jobs", 202)
        state.count("GET", "/api/v1/watershed/delineate", 400)
        state.count("POST", "/api/v1/jobs", 429)
        state.count("GET", "/api/v1/watershed/preview", 200)

        assert state.usage.totals()["analyses_run"] == 3

    def test_a_new_utc_day_stores_the_finished_one(self, traffic, monkeypatch):
        state = traffic()
        day = datetime.date(2026, 11, 13)
        state.usage = DailyUsage(day)
        state.usage.visit(CLIENT, "Firefox/1")
        next_day = day + datetime.timedelta(days=1)
        monkeypatch.setattr(api.traffic, "utc_today", lambda: next_day)

        state.new_day()

        line = json.loads(state.stats.path.read_text(encoding="utf-8"))
        assert (line["date"], line["visitors"]) == ("2026-11-13", 1)
        assert state.usage.day == next_day

    def test_the_day_is_stored_at_shutdown(self, traffic):
        state = traffic()

        with TestClient(app, client=NGINX) as lifespan_client:
            lifespan_client.get("/api/v1/gui", headers=THROUGH_TUNNEL)

        line = json.loads(state.stats.path.read_text(encoding="utf-8"))
        assert line["date"] == state.usage.day.isoformat()
        assert line["visitors"] == 1


@pytest.mark.parametrize(
    ("path", "tile"),
    [
        ("/api/tiles/streams/10/560/330.pbf", True),
        ("/ogcapi/collections/x/tiles/WebMercatorQuad/10/330/560", True),
        ("/ogcapi/collections/x/map/tiles/WebMercatorQuad/10/330/560", True),
        ("/ogcapi/collections/x/tiles/WebMercatorQuad", False),
        ("/ogcapi/collections", False),
    ],
)
def test_the_tiles_of_both_addresses_have_the_limit_of_tiles(tmp_path, path, tile):
    traffic = Traffic(
        Settings(hydrograf_request_limit=1, hydrograf_data_dir=str(tmp_path))
    )

    traffic.check("GET", path, VISITOR)
    second = traffic.check("GET", path, VISITOR)

    assert (second is None) == tile
