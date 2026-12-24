"""A recording browser tab of the operator's page.

``open_tab`` opens a fresh Chromium context (Polish locale, Warsaw time). Its ``Tab``
records the Content-Security-Policy violations (``securitypolicyviolation``, from a
script the page's policy does not cover), the page errors and the console errors. A
request to another origin is answered from ``recorded/`` (the tiles of GUGiK's
OpenStreetMap by one tile of 2026-11-25); anything else outside is refused and noted
in ``Tab.refused``. Colours are read as the nearest of given colours (``nearest``),
never as exact pixels: antialiasing moves a pixel's value.
"""

import io
import math
import re
import time
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image
from playwright.sync_api import (
    Browser,
    ConsoleMessage,
    FloatRect,
    Frame,
    Locator,
    Page,
    Request,
    Route,
)

RECORDED = Path(__file__).resolve().parent / "recorded"
# How long an expectation waits for the page, the API or the map: a bound for what
# never arrives, not a speed the page must keep
EXPECT_TIMEOUT_MS = 30_000
BASEMAP_TILE = re.compile(
    r"https://mapy\.geoportal\.gov\.pl/wss/ext/OSM/BaseMap/wmts/osm_3857/"
    r"GLOBAL_WEBMERCATOR/\d+/\d+/\d+\.png"
)
# Installed before any script of the page; the page's CSP does not cover it
CSP_WATCH = """
window.__cspViolations = [];
document.addEventListener("securitypolicyviolation", (event) => {
  window.__cspViolations.push({
    directive: event.violatedDirective,
    blocked: event.blockedURI,
    sample: event.sample,
  });
});
"""
# Chromium logs every 4xx and 5xx answer so; the tests assert the answers they expect
FAILED_RESOURCE = "Failed to load resource"
# How long the page has had no request in flight when it counts as settled
QUIET_S = 0.5
SETTLE_TIMEOUT_S = 30.0
STILL_TIMEOUT_S = 30.0

Rgb = tuple[int, int, int]


@dataclass
class Tab:
    """A browser page and what happened on it."""

    page: Page
    base: str
    page_errors: list[str] = field(default_factory=list)
    console_errors: list[str] = field(default_factory=list)
    refused: list[str] = field(default_factory=list)
    in_flight: set[Request] = field(default_factory=set)
    document: Request | None = field(default=None, repr=False)

    def watch(self) -> None:
        """Start recording; called once, before the first navigation."""
        self.page.on("pageerror", lambda error: self.page_errors.append(str(error)))
        self.page.on("console", self._console)
        self.page.on("request", self._request)
        # Answered is done: a page that never reads a body (the admin key's check)
        # never ends its request
        self.page.on("response", lambda response: self._ended(response.request))
        self.page.on("requestfinished", self._ended)
        self.page.on("requestfailed", self._ended)
        self.page.on("framenavigated", self._navigated)

    def settle(self) -> None:
        """Wait until the page has had no request in flight for ``QUIET_S``."""
        deadline = time.monotonic() + SETTLE_TIMEOUT_S
        quiet_since = time.monotonic()
        while time.monotonic() - quiet_since < QUIET_S:
            pending = sorted(request.url for request in self.in_flight)
            assert time.monotonic() < deadline, f"the page did not settle: {pending}"
            self.page.wait_for_timeout(50)
            if self.in_flight:
                quiet_since = time.monotonic()

    def csp_violations(self) -> list[dict[str, str]]:
        """The CSP violations of the current document."""
        violations: list[dict[str, str]] = self.page.evaluate(
            "window.__cspViolations || []"
        )
        return violations

    def problems(self) -> list[str]:
        """CSP violations, page errors, console errors and refused outside requests."""
        return (
            [f"CSP: {v}" for v in self.csp_violations()]
            + [f"page error: {e}" for e in self.page_errors]
            + [f"console error: {e}" for e in self.console_errors]
            + [f"refused outside request: {u}" for u in self.refused]
        )

    def _console(self, message: ConsoleMessage) -> None:
        if message.type == "error" and not message.text.startswith(FAILED_RESOURCE):
            self.console_errors.append(message.text)

    def _request(self, request: Request) -> None:
        self.in_flight.add(request)
        if request.is_navigation_request() and request.frame == self.page.main_frame:
            self.document = request

    def _ended(self, request: Request) -> None:
        self.in_flight.discard(request)

    def _navigated(self, frame: Frame) -> None:
        """Forget the requests of the document a new one replaced (never answered)."""
        if frame == self.page.main_frame and self.document is not None:
            self.in_flight &= {self.document}
            self.document = None


def _answer_outside(tab: Tab, route: Route) -> None:
    """Answer a tile of the base map from recorded/, or refuse the request."""
    if BASEMAP_TILE.fullmatch(route.request.url):
        route.fulfill(
            status=200,
            content_type="image/png",
            headers={"Access-Control-Allow-Origin": "*"},
            body=(RECORDED / "gugik-osm-14-9124-5386.png").read_bytes(),
        )
        return
    tab.refused.append(route.request.url)
    route.abort()


@contextmanager
def open_tab(browser: Browser, base: str) -> Iterator[Tab]:
    """A recording tab in a fresh context, before any navigation."""
    context = browser.new_context(
        viewport={"width": 1440, "height": 900},
        locale="pl-PL",
        timezone_id="Europe/Warsaw",
        color_scheme="light",
    )
    try:
        tab = Tab(context.new_page(), base)
        tab.watch()
        tab.page.add_init_script(CSP_WATCH)
        context.route(
            re.compile(r"^(?!https?://127\.0\.0\.1[:/]).+"),
            lambda route: _answer_outside(tab, route),
        )
        yield tab
    finally:
        context.close()


def wait_still(page: Page, element: Locator) -> None:
    """Wait until two screenshots of the element a short poll apart are the same.

    The map is still then: no move, no tile loading or fading in.
    """
    deadline = time.monotonic() + STILL_TIMEOUT_S
    previous = element.screenshot()
    while True:
        page.wait_for_timeout(300)
        current = element.screenshot()
        if current == previous:
            return
        assert time.monotonic() < deadline, "the map did not stop moving"
        previous = current


def pixels(page: Page, x: float, y: float, radius: int = 2) -> list[Rgb]:
    """The colours of the page's pixels within ``radius`` of a point."""
    side = 2 * radius + 1
    clip: FloatRect = {
        "x": max(0, round(x) - radius),
        "y": max(0, round(y) - radius),
        "width": side,
        "height": side,
    }
    image = Image.open(io.BytesIO(page.screenshot(clip=clip))).convert("RGB")
    packed = image.tobytes()
    return [(packed[k], packed[k + 1], packed[k + 2]) for k in range(0, len(packed), 3)]


def distance(a: Rgb, b: Rgb) -> float:
    return math.dist(a, b)


def nearest(color: Rgb, candidates: Mapping[str, Rgb]) -> str:
    """The name of the candidate colour nearest to ``color``."""
    return min(candidates, key=lambda name: distance(color, candidates[name]))
