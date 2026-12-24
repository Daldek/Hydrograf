"""What every request passes before the routes: the request limit and the daily totals.

Nogat DEV-15.9 to DEV-15.11, ADR-084. Hydrograf runs as one process, so its limits and
totals live in that process's memory (``app.state.traffic``):

- Limit (``core.request_limit``): pages and API routes, 300 requests in 60 s per client
  address by default (HYDROGRAF_REQUEST_LIMIT, HYDROGRAF_REQUEST_WINDOW); map tiles
  (``/api/tiles/``) ten times that in the same window instead; „Zgłoś uwagę”
  (``POST /api/v1/feedback``) besides at most 5 reports in 5 minutes; and at most 2
  active jobs per client (``JobSlots``, AGI-6.10, ADR-091). nginx serves the static
  files itself, so they are not counted; ``/health`` is not either. Over a limit a
  page answers 429 with a Polish page and an API route with the problem
  ``rate_limited``, both with ``Retry-After`` in seconds.
- Totals (``core.usage``): a visitor for every counted request, and the page views,
  analyses and downloads of ``count``; stored every 10 minutes, at 00:00 UTC and at
  shutdown in ``<data_dir>/hydrograf/stats.jsonl``.
- Admin panel (Nogat DEV-15.13, ADR-086): its page under ``/admin/`` and its API at
  ``/api/v1/admin`` and under ``/api/v1/admin/`` are limited like any page or route but
  count in no total, and each of their answers, a refusal included, is
  ``Cache-Control: no-store``.

The client's address (Nogat AGI-6.9, ADR-091): nginx passes ``X-Forwarded-For`` with
the address of its own peer appended (``$proxy_add_x_forwarded_for``). Behind the
Cloudflare Tunnel, or behind Latarnik, that peer is the proxy on the host, which nginx
sees from the Docker network, and the proxy has put the client's address before it.
The API believes the header only from a hop on a loopback or private network (nginx,
a proxy on the host) and takes its right-most address that is no such hop, as
Archiwista takes the right-most that is no trusted proxy: a client cannot forge the
addresses on the right, which each proxy writes. A public hop is the client itself.
The address stays in memory, for the limit's window, the visitor's hash and an active
job's place only; no log, file or table holds it (DEV-15.10).
"""

import asyncio
import datetime
import ipaddress
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from fastapi import Request, Response
from fastapi.responses import HTMLResponse
from starlette.middleware.base import RequestResponseEndpoint

from api.errors import problem_response
from core.config import Settings
from core.request_limit import RequestLimit
from core.usage import DailyUsage, StatsFile, utc_today

logger = logging.getLogger(__name__)

# Requests no limit and no total counts: the health checks of Docker and nginx
UNCOUNTED = frozenset({"/health"})
# The admin panel and its API: limited, never counted, never cached (DEV-15.13); the
# bare base of the admin API is an admin route too (DEV-15.20)
ADMIN = ("/admin/", "/api/v1/admin/")
ADMIN_API = "/api/v1/admin"
# The map's tiles, and the same ones of the OGC API (api/endpoints/ogcapi.py)
TILES = re.compile(r"/api/tiles/|/ogcapi/collections/[^/]+/tiles/[^/]+/\d+/")
FEEDBACK = ("POST", "/api/v1/feedback")
# Map tiles have their own limit: this many times the general one, in its window
TILE_FACTOR = 10
# „Zgłoś uwagę” besides the general limit: reports per address and window [s]
FEEDBACK_LIMIT = 5
FEEDBACK_WINDOW_S = 300
# Active jobs per client address (AGI-6.10), and the wait a refusal names [s]
JOBS_PER_CLIENT = 2
JOB_RETRY_AFTER_S = 10
# What the totals count besides visitors (docs/USAGE.md "Statistics"): successful
# answers of the routes that compute (a job of the hydrograph or the network when it
# starts), and the files the interface reports it saved
ANALYSES = frozenset(
    {
        ("GET", "/api/v1/watershed/delineate"),
        ("POST", "/api/v1/terrain/profile"),
        ("POST", "/api/v1/jobs"),
    }
)
DOWNLOADS = frozenset({("POST", "/api/v1/downloads")})
# Housekeeping: windows that ended are forgotten within this many seconds [s]
FORGET_EVERY_S = 5.0
# The day's totals are stored this often [s]
STORE_EVERY_S = 600.0
# Where a hop whose header is believed may be: loopback, the private networks of
# RFC 1918 and RFC 4193 (Docker's among them) and link-local addresses
PROXY_NETWORKS = tuple(
    ipaddress.ip_network(network)
    for network in (
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "169.254.0.0/16",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
    )
)

PAGE_429 = """<!doctype html>
<html lang="pl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Zbyt wiele żądań · Hydrograf</title>
<link rel="stylesheet" href="/css/tokens.css">
<link rel="stylesheet" href="/nogat/nogat-terms.css">
</head>
<body>
<main class="nogat-terms">
<h1>Hydrograf</h1>
<p>Zbyt wiele żądań. Spróbuj ponownie za {seconds} s.</p>
</main>
</body>
</html>
"""


@dataclass(frozen=True)
class Refusal:
    """A request over a limit: which limit and how long to wait.

    Attributes
    ----------
    reason : str
        ``request_limit``, ``tile_limit`` or ``feedback_limit``.
    wait_s : int
        Seconds until the window of the address ends (``Retry-After``).
    limit : RequestLimit
        The limit the request is over.
    """

    reason: str
    wait_s: int
    limit: RequestLimit


@dataclass(eq=False)
class JobSlot:
    """One active job's place in its client's limit (``JobSlots``)."""

    owner: "JobSlots" = field(repr=False)
    address: str = field(repr=False)
    released: bool = False

    def release(self) -> None:
        """Give the place back to its client; a second call does nothing."""
        self.owner.give_back(self)


class JobSlots:
    """The active jobs of each client address, at most ``limit`` (AGI-6.10).

    Parameters
    ----------
    limit : int
        Active jobs per address.
    """

    def __init__(self, limit: int) -> None:
        self.limit = limit
        self._active: dict[str, int] = {}
        self._lock = threading.Lock()

    def take(self, address: str) -> JobSlot | None:
        """Return a place for a new job of ``address``, None when it has ``limit``."""
        with self._lock:
            active = self._active.get(address, 0)
            if active >= self.limit:
                return None
            self._active[address] = active + 1
        return JobSlot(self, address)

    def give_back(self, slot: JobSlot) -> None:
        """Free the place of ``slot`` once."""
        with self._lock:
            if slot.released:
                return
            slot.released = True
            active = self._active.get(slot.address, 0) - 1
            if active > 0:
                self._active[slot.address] = active
            else:
                self._active.pop(slot.address, None)


class Traffic:
    """The limits and the day's totals of this process.

    Parameters
    ----------
    settings : Settings
        The limit, its window and the data directory of the statistics.
    """

    def __init__(self, settings: Settings) -> None:
        limit = settings.hydrograf_request_limit
        window_s = settings.hydrograf_request_window
        self.general = RequestLimit(limit, window_s)
        self.tiles = RequestLimit(TILE_FACTOR * limit, window_s)
        self.feedback = RequestLimit(FEEDBACK_LIMIT, FEEDBACK_WINDOW_S)
        self.usage = DailyUsage(utc_today())
        self.stats = StatsFile(
            Path(settings.hydrograf_data_dir) / "hydrograf" / "stats.jsonl"
        )
        self.jobs = JobSlots(JOBS_PER_CLIENT)

    def check(self, method: str, path: str, address: str, now: float) -> Refusal | None:
        """Count a request of ``address`` against its limits; the refusal, if any."""
        if TILES.match(path):
            wait = self.tiles.hit(address, now)
            return None if wait is None else Refusal("tile_limit", wait, self.tiles)
        wait = self.general.hit(address, now)
        if wait is not None:
            return Refusal("request_limit", wait, self.general)
        if (method, path) == FEEDBACK:
            wait = self.feedback.hit(address, now)
            if wait is not None:
                return Refusal("feedback_limit", wait, self.feedback)
        return None

    def count(self, method: str, path: str, status: int) -> None:
        """Add a successful answer to the day's totals (USAGE.md "Statistics")."""
        # Neither a refusal nor a redirect: a former address's 308 serves no page, and
        # its page counts when the browser follows it (ADR-093)
        if status >= 300:
            return
        if method == "GET" and path.endswith(".html"):
            self.usage.add("page_views")
        elif (method, path) in ANALYSES:
            self.usage.add("analyses_run")
        elif (method, path) in DOWNLOADS:
            self.usage.add("downloads")

    def new_day(self) -> None:
        """At the first moment of a UTC day: store the last day, start the new one."""
        finished = self.usage.roll(utc_today())
        if finished is not None:
            self._store(*finished)

    def store(self) -> None:
        """Store this process's totals of the current day."""
        self._store(self.usage.day, self.usage.totals())

    def forget_expired(self, now: float) -> None:
        """Forget the addresses whose windows have ended."""
        for limit in (self.general, self.tiles, self.feedback):
            limit.forget_expired(now)

    def _store(self, day: datetime.date, totals: dict[str, int]) -> None:
        try:
            self.stats.write(day, totals)
        except OSError as error:
            logger.warning(
                "The daily statistics cannot be stored in %s: %s",
                self.stats.path,
                error,
            )


def client_address(request: Request) -> str:
    """Return the address of the client of ``request`` (see the module)."""
    peer = request.client.host if request.client else ""
    nearest = _address(peer) or peer
    if not is_proxy(peer):
        return nearest
    forwarded = [
        item.strip()
        for value in request.headers.getlist("x-forwarded-for")
        for item in value.split(",")
        if item.strip()
    ]
    for item in reversed(forwarded):
        address = _address(item)
        if address is None:
            break
        if not is_proxy(address):
            return address
        nearest = address
    return nearest


def _address(text: str | None) -> str | None:
    """Return ``text`` as an IP address in its normal form, or None."""
    if not text:
        return None
    try:
        address = ipaddress.ip_address(text.strip())
    except ValueError:
        return None
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        return str(address.ipv4_mapped)
    return str(address)


def is_proxy(text: str) -> bool:
    """Whether a hop at ``text`` is on a network of ``PROXY_NETWORKS``."""
    normal = _address(text)
    if normal is None:
        return False
    address = ipaddress.ip_address(normal)
    return any(address in network for network in PROXY_NETWORKS)


def too_many_requests(request: Request, refusal: Refusal) -> Response:
    """Answer a request over a limit: a Polish page for a page, else a problem."""
    headers = {"Retry-After": str(refusal.wait_s)}
    if request.url.path.endswith(".html"):
        return HTMLResponse(
            PAGE_429.format(seconds=refusal.wait_s),
            status_code=429,
            headers={**headers, "Cache-Control": "no-store"},
        )
    return problem_response(
        request,
        "rate_limited",
        message_id="request_limit",
        details={
            "reason": refusal.reason,
            "retry_after_s": refusal.wait_s,
            "limit": refusal.limit.limit,
            "window_s": refusal.limit.window_s,
        },
        headers=headers,
    )


def too_many_jobs(request: Request, slots: JobSlots) -> Response:
    """Answer a job over the client's limit of active jobs (429, ``job_limit``)."""
    return problem_response(
        request,
        "rate_limited",
        message_id="job_limit",
        details={
            "reason": "job_limit",
            "retry_after_s": JOB_RETRY_AFTER_S,
            "limit": slots.limit,
        },
        headers={"Retry-After": str(JOB_RETRY_AFTER_S)},
    )


async def limit_and_count(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    """Limit a request per client address and count it in the day's totals."""
    path = request.url.path
    if path in UNCOUNTED:
        return await call_next(request)
    traffic: Traffic = request.app.state.traffic
    traffic.new_day()
    address = client_address(request)
    admin = path == ADMIN_API or path.startswith(ADMIN)
    if not admin:
        traffic.usage.visit(address, request.headers.get("user-agent", ""))
    refusal = traffic.check(request.method, path, address, time.monotonic())
    if refusal is not None:
        response = too_many_requests(request, refusal)
    else:
        response = await call_next(request)
        if not admin:
            traffic.count(request.method, path, response.status_code)
    if admin:
        response.headers["Cache-Control"] = "no-store"
    return response


async def keep_traffic(traffic: Traffic) -> None:
    """Forget ended windows, start each UTC day and store the totals until cancelled."""
    stored = time.monotonic()
    while True:
        await asyncio.sleep(FORGET_EVERY_S)
        now = time.monotonic()
        traffic.forget_expired(now)
        traffic.new_day()
        if now - stored >= STORE_EVERY_S:
            traffic.store()
            stored = now
