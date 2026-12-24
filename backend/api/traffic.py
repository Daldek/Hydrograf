"""What every request passes before the routes: the request limit and the daily totals.

Nogat AGI-6.9, DEV-15.11, ADR-084, ADR-101. Hydrograf runs as one process, so its limits
and totals live in that process's memory (``app.state.traffic``):

- Limits, each counted per client (``api.front``: the client's key, or on a server
  without its clients' keys the client's address): pages and API routes, 300 requests in
  60 s by default (HYDROGRAF_REQUEST_LIMIT, HYDROGRAF_REQUEST_WINDOW); map tiles
  (``/api/tiles/``) ten times that in the same window instead; „Zgłoś uwagę”
  (``POST /api/v1/feedback``) besides at most 5 reports in 5 minutes
  (HYDROGRAF_FEEDBACK_LIMIT); and at most 2 active jobs (HYDROGRAF_JOB_LIMIT, AGI-6.10,
  ADR-091), which Tuga's layer counts. nginx serves the static files itself, so they are
  not counted; ``/health`` is not either. Over a limit a page answers 429 with a Polish
  page and an API route with the problem ``rate_limited``, both with ``Retry-After`` in
  seconds.
- Totals (``core.usage``): a visitor for every counted request of a client known by its
  address, and the page views, analyses and downloads of ``count``; stored every 10
  minutes, at 00:00 UTC and at shutdown in ``<data_dir>/hydrograf/stats.jsonl``. A
  server with its clients' keys knows no visitor: its front counts them.
- Admin panel (ADR-086): its page under ``/admin/`` and its API at ``/api/v1/admin`` and
  under ``/api/v1/admin/`` are limited like any page or route but count in no total, and
  each of their answers, a refusal included, is ``Cache-Control: no-store``.

A client's address stays in memory, for the limit's window, the visitor's hash and an
active job's place only; no log, file or table holds it (DEV-12.5).
"""

import asyncio
import datetime
import logging
import re
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from fastapi import Request, Response
from fastapi.responses import HTMLResponse
from starlette.middleware.base import RequestResponseEndpoint
from tuga import Client, RateLimiter, caller

from api.errors import problem_response
from api.front import front_keys
from core.config import Settings, get_settings
from core.usage import DailyUsage, StatsFile, utc_today

logger = logging.getLogger(__name__)

# Requests no limit and no total counts: the health checks of Docker and nginx
UNCOUNTED = frozenset({"/health"})
# The admin panel and its API: limited, never counted, never cached (ADR-086); the
# bare base of the admin API is an admin route too (DEV-15.20)
ADMIN = ("/admin/", "/api/v1/admin/")
ADMIN_API = "/api/v1/admin"
# The map's tiles, and the same ones of the OGC API (api/endpoints/ogcapi.py)
TILES = re.compile(r"/api/tiles/|/ogcapi/collections/[^/]+/tiles/[^/]+/\d+/")
FEEDBACK = ("POST", "/api/v1/feedback")
# Map tiles have their own limit: this many times the general one, in its window
TILE_FACTOR = 10
# The window of the limit of reports [s]
FEEDBACK_WINDOW_S = 300
# The wait the refusal of a job names [s]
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
# How often the totals look for a new UTC day, and how often they are stored [s]
TICK_S = 5.0
STORE_EVERY_S = 600.0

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
        Seconds until the client may ask again (``Retry-After``).
    limit : RateLimiter
        The limit the request is over.
    """

    reason: str
    wait_s: int
    limit: RateLimiter


class Traffic:
    """The limits and the day's totals of this process.

    Parameters
    ----------
    settings : Settings
        The limits, their window and the data directory of the statistics.
    clock : callable, optional
        The clock of the limits, in seconds; it never goes back.
    """

    def __init__(
        self, settings: Settings, clock: Callable[[], float] = time.monotonic
    ) -> None:
        limit = settings.hydrograf_request_limit
        window_s = settings.hydrograf_request_window
        self.general = RateLimiter(limit, window_s, clock)
        self.tiles = RateLimiter(TILE_FACTOR * limit, window_s, clock)
        self.feedback = RateLimiter(
            settings.hydrograf_feedback_limit, FEEDBACK_WINDOW_S, clock
        )
        self.usage = DailyUsage(utc_today())
        self.stats = StatsFile(
            Path(settings.hydrograf_data_dir) / "hydrograf" / "stats.jsonl"
        )

    def check(self, method: str, path: str, client: Client) -> Refusal | None:
        """Count a request of ``client`` against its limits; the refusal, if any."""
        if TILES.match(path):
            limits = [("tile_limit", self.tiles)]
        else:
            limits = [("request_limit", self.general)]
            if (method, path) == FEEDBACK:
                limits.append(("feedback_limit", self.feedback))
        for reason, limit in limits:
            wait = limit.wait(client)
            if wait:
                return Refusal(reason, wait, limit)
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

    def _store(self, day: datetime.date, totals: dict[str, int]) -> None:
        try:
            self.stats.write(day, totals)
        except OSError as error:
            logger.warning(
                "The daily statistics cannot be stored in %s: %s",
                self.stats.path,
                error,
            )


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
            "window_s": refusal.limit.window,
        },
        headers=headers,
    )


def too_many_jobs(request: Request) -> Response:
    """Answer a job over the client's limit of active jobs (429, ``job_limit``)."""
    return problem_response(
        request,
        "rate_limited",
        message_id="job_limit",
        details={
            "reason": "job_limit",
            "retry_after_s": JOB_RETRY_AFTER_S,
            "limit": get_settings().hydrograf_job_limit,
        },
        headers={"Retry-After": str(JOB_RETRY_AFTER_S)},
    )


async def limit_and_count(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    """Limit a request per client and count it in the day's totals."""
    path = request.url.path
    if path in UNCOUNTED:
        return await call_next(request)
    traffic: Traffic = request.app.state.traffic
    traffic.new_day()
    admin = path == ADMIN_API or path.startswith(ADMIN)
    if not admin and front_keys() is None:
        address = request.client.host if request.client else ""
        traffic.usage.visit(address, request.headers.get("user-agent", ""))
    refusal = traffic.check(request.method, path, caller(request.scope).client)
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
    """Start each UTC day and store the totals until cancelled."""
    stored = time.monotonic()
    while True:
        await asyncio.sleep(TICK_S)
        traffic.new_day()
        now = time.monotonic()
        if now - stored >= STORE_EVERY_S:
            traffic.store()
            stored = now
