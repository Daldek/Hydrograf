"""
The pages of the public service and what the front end needs to know of it (ADR-084).

nginx passes every page (`/`, `*.html`, `/admin/`, `/guide/`) to the API, so that
pages count against the request limit and in the day's totals like the API routes
(Nogat DEV-15.9, DEV-15.11; api/traffic.py), the admin page against the limit only
(DEV-15.13). The API then lets nginx send the page's file itself: the answer names it
in `X-Accel-Redirect` under nginx's internal location `/_site/`. Two pages are sent from
memory: the start page `/index.html` (nginx's `index` sends `/` there; an unknown path
is nginx's 404, Nogat DEV-15.20), whose marker line becomes the Open Graph tags that
name Hydrograf's own address of `[nogat] gui` (Nogat DEV-15.18, ECO-102; ADR-094), and
the regulamin (DEV-15.7), filled by the API (core/terms.py) at `/terms.html`.
The former addresses of Hydrograf 0.8.0 answer 308 (Nogat DEV-2.6, ADR-093): the
regulamin's `/regulamin.html` here, the guide's folder `/instrukcja/` in nginx itself.
"""

import html
import logging

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from core.attribution import (
    CATCHMENT,
    LAYER_KINDS,
    NO_PROVIDER,
    PMAXTP,
    ProviderLines,
    data_lines,
    merge,
)
from core.config import KIT_DIR, deployment_gui, get_settings
from core.data_sources import read_data_sources
from core.database import get_db
from core.errors import NotFoundError
from core.precipitation import has_pmaxtp
from core.terms import FORMER_URL, URL, current_terms
from models.schemas import LayerLines, TermsInfo

logger = logging.getLogger(__name__)

# nginx's internal location of the front end's files
SITE = "/_site/"

# The start page: frontend/index.html beside the kit (mounted at /frontend in Docker)
START_PAGE = KIT_DIR.parent / "index.html"
# The line of the start page the API replaces with ``preview_tags``
PREVIEW_MARKER = "<!-- og:address -->"
# The social preview image below Hydrograf's address: Nogat's
# design/social/hydrograf/og-image.png, listed in frontend/nogat/nogat.json
PREVIEW_IMAGE = "nogat/og-image.png"
# The image's tagline, which the start page's description repeats (DEV-15.18)
PREVIEW_TAGLINE = "Watershed delineation and design hydrographs on the web"

pages_router = APIRouter(include_in_schema=False)
router = APIRouter()


def preview_tags(address: str, query: str) -> str:
    """Return the start page's Open Graph tags that name its address (DEV-15.18).

    ``og:url`` is ``address``, Hydrograf's entry of ``[nogat] gui``, with the
    request's ``query``: the start page is the address itself, which nginx's `index`
    answers with `/index.html`. ``og:image`` is
    ``PREVIEW_IMAGE`` under the address, with its type, size and alt. Every value is
    HTML-escaped. Without the entry the result is empty, so a page never names an
    address the deployment did not give, nor the request's `Host`.
    """
    if not address:
        return ""
    base = address if address.endswith("/") else f"{address}/"
    tags = (
        ("og:url", f"{base}?{query}" if query else base),
        ("og:image", f"{base}{PREVIEW_IMAGE}"),
        ("og:image:type", "image/png"),
        ("og:image:width", "1200"),
        ("og:image:height", "630"),
        ("og:image:alt", f"Hydrograf, Nogat ecosystem: {PREVIEW_TAGLINE}"),
    )
    return "\n    ".join(
        f'<meta property="{name}" content="{html.escape(value)}">'
        for name, value in tags
    )


@pages_router.api_route("/admin/index.html", methods=["GET", "HEAD"])
@pages_router.api_route("/guide/index.html", methods=["GET", "HEAD"])
def page(request: Request) -> Response:
    """Let nginx send the file of a page of the front end (X-Accel-Redirect)."""
    return Response(headers={"X-Accel-Redirect": SITE + request.url.path[1:]})


@pages_router.api_route("/index.html", methods=["GET", "HEAD"])
def start_page(request: Request) -> Response:
    """Send the start page with its address tags filled (``preview_tags``).

    The file is read on every request, so a deployed front end is served at once, as
    nginx would. When the API cannot read it, nginx sends the file (X-Accel-Redirect):
    the page then carries the fixed tags and the marker, a plain comment.
    """
    try:
        start = START_PAGE.read_text(encoding="utf-8")
    except OSError as error:
        logger.warning("The start page cannot be read, nginx sends it: %s", error)
        return page(request)
    address = deployment_gui(get_settings()).get("hydrograf", "")
    tags = preview_tags(address, request.url.query)
    return HTMLResponse(
        start.replace(PREVIEW_MARKER, tags, 1), headers={"Cache-Control": "no-cache"}
    )


@pages_router.api_route(URL, methods=["GET", "HEAD"])
def terms_page() -> HTMLResponse:
    """Send the regulamin of the deployment; 404 without `[nogat.operator]`."""
    terms = current_terms()
    if terms is None:
        raise NotFoundError("terms_not_configured", reason="terms_not_configured")
    return HTMLResponse(terms.page, headers={"Cache-Control": "no-cache"})


@pages_router.api_route(FORMER_URL, methods=["GET", "HEAD"])
def former_terms_page() -> RedirectResponse:
    """Answer the regulamin's former address with 308 to its address, relative."""
    return RedirectResponse(URL, status_code=308)


def _pmaxtp_lines(db: Session) -> ProviderLines:
    """PMAXTP's lines when the instance holds PMAXTP data (``has_pmaxtp``).

    When the database cannot tell, the lines stay: a product of PMAXTP data must
    carry them, and ``GET /api/v1/terms`` answers without the database otherwise.
    """
    try:
        return PMAXTP if has_pmaxtp(db) else NO_PROVIDER
    except SQLAlchemyError as e:
        logger.warning("Cannot tell whether the instance holds PMAXTP data: %s", e)
        return PMAXTP


def service_lines(db: Session) -> ProviderLines:
    """Return every line of the service's data (core/attribution.py, DEV-20.5).

    Those of the PMAXTP data every design storm is made with, when the instance holds
    them, then G and SG of the GUGiK and SoilGrids data of the instance.
    """
    dates = read_data_sources(get_settings().frontend_data_dir)
    return merge([_pmaxtp_lines(db), data_lines(CATCHMENT, dates)])


@router.get("/terms", response_model=TermsInfo)
def terms_info(db: Session = Depends(get_db)) -> TermsInfo:
    """
    Return the address of the regulamin, the operator's e-mail and the service's lines.

    The address and the e-mail are null when the deployment names no operator
    (`[nogat.operator]` of the nogat.toml of NOGAT_CONFIG): the front end then shows no
    link „Regulamin” and no e-mail under „Zgłoś uwagę”. `attribution` and `terms_notice`
    are every line of the service's data (core/attribution.py): those of the PMAXTP
    data every design storm is made with, when the instance holds them, then G and SG
    of the GUGiK and SoilGrids data of the instance, which the welcome window shows in
    full (Nogat DEV-20.5). `layers` gives the lines of each kind of data of the map's
    layers, which the strip of the view shows while a layer of the kind is on the map.
    """
    terms = current_terms()
    dates = read_data_sources(get_settings().frontend_data_dir)
    lines = service_lines(db)
    layers = {}
    for kind, uses in LAYER_KINDS.items():
        layer = data_lines(uses, dates)
        layers[kind] = LayerLines(
            attribution=list(layer.attribution), terms_notice=list(layer.terms_notice)
        )
    return TermsInfo(
        url=URL if terms else None,
        operator_email=terms.operator_email if terms else None,
        attribution=list(lines.attribution),
        terms_notice=list(lines.terms_notice),
        layers=layers,
    )


@router.post("/downloads", status_code=204)
def count_download() -> Response:
    """
    Count one file the interface saved (the daily total `downloads`, DEV-15.11).

    The interface builds its files (hyetograph CSV and JSON, PMAXTP points, hand-off)
    in the browser and reports each one here; api/traffic.py adds the answer to the
    day's totals. Nothing else is stored.
    """
    return Response(status_code=204)
