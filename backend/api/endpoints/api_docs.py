"""
The API page of Nogat AGI-6.12 (standard 1.11): the kit's page of the OpenAPI document.

Nogat's `design/kit/nogat-api-docs.html`, `nogat-api-docs.js` and `nogat-api-docs.css`
(kit 1.6.0) are copied byte for byte (DEV-15.6) into `api/nogat/`, read once and
answered from memory at `/api/v1/docs/` and beside it, each with no-cache, its ETag and
a CSP that names no other origin. The page reaches its files and `../openapi.json` by
relative addresses, so it reads right behind nginx and under any prefix; `/api/v1/docs`
answers 308 to `docs/`. The page needs no key and is no operation of the document.
FastAPI's own pages are off (`docs_url` and `redoc_url` are None in api/main.py); no
release served them through nginx, so they have no former address to redirect.
"""

import hashlib
from dataclasses import dataclass
from importlib.resources import files
from typing import Final

from fastapi import APIRouter, Request, Response

router = APIRouter(include_in_schema=False)

# The page's own sources only: no inline script or style, no image, no font
POLICY: Final = (
    "default-src 'self'; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)


@dataclass(frozen=True)
class KitFile:
    """A file of the page as the kit ships it, with its type and its opaque tag."""

    body: bytes
    media_type: str
    tag: str

    @property
    def etag(self) -> str:
        """Weak, as GZipMiddleware may send the same file compressed."""
        return f'W/"{self.tag}"'


def _kit_file(name: str, media_type: str) -> KitFile:
    body = (files("api") / "nogat" / name).read_bytes()
    return KitFile(body, media_type, hashlib.sha256(body).hexdigest()[:32])


PAGE: Final = _kit_file("nogat-api-docs.html", "text/html; charset=utf-8")
SCRIPT: Final = _kit_file("nogat-api-docs.js", "text/javascript; charset=utf-8")
STYLE: Final = _kit_file("nogat-api-docs.css", "text/css; charset=utf-8")


def _answer(request: Request, kit_file: KitFile) -> Response:
    """Answer the file, or 304 when the browser holds it (its ETag in If-None-Match)."""
    headers = {
        "Cache-Control": "no-cache",
        "ETag": kit_file.etag,
        "Content-Security-Policy": POLICY,
        "X-Content-Type-Options": "nosniff",
    }
    held = request.headers.get("if-none-match", "")
    tags = {tag.strip().removeprefix("W/") for tag in held.split(",")}
    if f'"{kit_file.tag}"' in tags:
        return Response(status_code=304, headers=headers)
    return Response(kit_file.body, media_type=kit_file.media_type, headers=headers)


@router.api_route("/docs", methods=["GET", "HEAD"])
def docs_folder() -> Response:
    """Redirect the page's address without its slash to the folder, relatively."""
    return Response(status_code=308, headers={"Location": "docs/"})


@router.api_route("/docs/", methods=["GET", "HEAD"])
def docs_page(request: Request) -> Response:
    """Answer the kit's API page."""
    return _answer(request, PAGE)


@router.api_route("/docs/nogat-api-docs.js", methods=["GET", "HEAD"])
def docs_script(request: Request) -> Response:
    """Answer the page's script, a module."""
    return _answer(request, SCRIPT)


@router.api_route("/docs/nogat-api-docs.css", methods=["GET", "HEAD"])
def docs_style(request: Request) -> Response:
    """Answer the page's style sheet."""
    return _answer(request, STYLE)
