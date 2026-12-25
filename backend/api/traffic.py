"""What every request passes before the routes: the request limits.

Nogat AGI-6.9, ADR-084, ADR-101. Hydrograf runs as one process, so its limits live in
that process's memory (``app.state.traffic``), each counted per client (``api.front``:
the client's key, or on a server without its clients' keys the client's address):

- 300 requests in 60 s by default (HYDROGRAF_REQUEST_LIMIT, HYDROGRAF_REQUEST_WINDOW);
- the tiles of ``/ogcapi/`` ten times that in the same window instead;
- at most 2 active jobs (HYDROGRAF_JOB_LIMIT, AGI-6.10, ADR-091), which Tuga's layer
  counts.

``/health`` is not counted. Over a limit the answer is 429, the problem
``rate_limited``, with ``Retry-After`` in seconds. The operator's page and its API are
limited like the rest, and each of their answers, a refusal included, is
``Cache-Control: no-store``.

A client's address stays in memory, for the limit's window and an active job's place
only; no log, file or table holds it (DEV-12.5).
"""

import re
import time
from collections.abc import Callable
from dataclasses import dataclass

from fastapi import Request, Response
from starlette.middleware.base import RequestResponseEndpoint
from tuga import Client, RateLimiter, caller

from api.errors import problem_response
from core.config import Settings, get_settings

# Requests no limit counts: the health checks of Docker and nginx
UNCOUNTED = frozenset({"/health"})
# The operator's page and API, never cached (ADR-086); the bare base of the API is an
# admin route too (DEV-15.20)
ADMIN = re.compile(r"/admin/|/api/admin(/|$)")
# The tiles of the map's layers (api/endpoints/ogcapi.py)
TILES = re.compile(r"/ogcapi/collections/[^/]+/(map/)?tiles/[^/]+/\d+/")
# Map tiles have their own limit: this many times the general one, in its window
TILE_FACTOR = 10
# The wait the refusal of a job names [s]
JOB_RETRY_AFTER_S = 10


@dataclass(frozen=True)
class Refusal:
    """A request over a limit: which limit and how long to wait.

    Attributes
    ----------
    reason : str
        ``request_limit`` or ``tile_limit``.
    wait_s : int
        Seconds until the client may ask again (``Retry-After``).
    limit : RateLimiter
        The limit the request is over.
    """

    reason: str
    wait_s: int
    limit: RateLimiter


class Traffic:
    """The limits of this process.

    Parameters
    ----------
    settings : Settings
        The limits and their window.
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

    def check(self, path: str, client: Client) -> Refusal | None:
        """Count a request of ``client`` against its limit; the refusal, if any."""
        if TILES.match(path):
            reason, limit = "tile_limit", self.tiles
        else:
            reason, limit = "request_limit", self.general
        wait = limit.wait(client)
        return Refusal(reason, wait, limit) if wait else None


def too_many_requests(request: Request, refusal: Refusal) -> Response:
    """Answer a request over a limit with a problem."""
    headers = {"Retry-After": str(refusal.wait_s)}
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


async def limit(request: Request, call_next: RequestResponseEndpoint) -> Response:
    """Limit a request per client."""
    path = request.url.path
    if path in UNCOUNTED:
        return await call_next(request)
    traffic: Traffic = request.app.state.traffic
    refusal = traffic.check(path, caller(request.scope).client)
    if refusal is not None:
        response = too_many_requests(request, refusal)
    else:
        response = await call_next(request)
    if ADMIN.match(path):
        response.headers["Cache-Control"] = "no-store"
    return response
