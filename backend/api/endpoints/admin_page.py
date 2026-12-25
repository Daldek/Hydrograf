"""
The operator's page at ``/admin/``, the one page Hydrograf serves (ADR-104).

Its files are ``api/admin_page/``: the sections by which an operator runs the instance
(resources, DEM processing, cleanup, boundaries and the sewer network), over the routes
of ``/api/admin/`` (ADR-102). Every address in them is relative, so the page reads right
behind a proxy's prefix. The page itself needs no admin key: it asks for one.
"""

from pathlib import Path
from typing import Any, Final

from fastapi import APIRouter, Response
from fastapi.staticfiles import StaticFiles

FILES: Final = Path(__file__).resolve().parents[1] / "admin_page"
# The page's own files, and the tiles of the area map (admin_page/processing.js)
POLICY: Final = (
    "default-src 'self'; img-src 'self' https://mapy.geoportal.gov.pl; "
    "connect-src 'self' https://mapy.geoportal.gov.pl; worker-src 'self'; "
    "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)

router = APIRouter(include_in_schema=False)


class AdminPage(StaticFiles):
    """The files of the page, each under the page's own policy."""

    def file_response(self, *args: Any, **kwargs: Any) -> Response:
        """Answer a file with the policy (``Cache-Control`` is of ``api.traffic``)."""
        response = super().file_response(*args, **kwargs)
        response.headers["Content-Security-Policy"] = POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        return response


@router.api_route("/admin", methods=["GET", "HEAD"])
def folder() -> Response:
    """Redirect the page's address without its slash to the folder, relatively."""
    return Response(status_code=308, headers={"Location": "admin/"})
