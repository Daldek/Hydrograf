"""
Health check endpoint (Nogat AGI-6.11).

``200`` with ``status: "ok"`` while PostGIS answers a query; ``503`` with
``status: "failed"`` and the ``reason`` ``database_unavailable`` when it does not,
since the API owns its database and cannot answer without it. The error itself goes
to the application log, never into the answer. Uptime monitors check this path only
(Nogat DEV-15.21): GET and HEAD, never cached, outside the request limit and the
daily totals (``api/traffic.py``).
"""

import logging
from typing import Literal

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.orm import Session

from api.envelope import TOOL
from api.routing import DbRoute
from core.database import get_db
from core.version import get_version

logger = logging.getLogger(__name__)

router = APIRouter(route_class=DbRoute)


class HealthResponse(BaseModel):
    """The answer of ``/health`` (Nogat AGI-6.11)."""

    status: Literal["ok", "failed"]
    app: str
    version: str
    reason: str | None = None


@router.api_route(
    "/health",
    methods=["GET", "HEAD"],
    response_model=HealthResponse,
    response_model_exclude_none=True,
)
def health_check(response: Response, db: Session = Depends(get_db)) -> HealthResponse:
    """
    Check that the API can answer: whether PostGIS answers ``SELECT 1``.

    Returns
    -------
    HealthResponse
        ``ok``; or ``failed`` with the reason ``database_unavailable`` and the
        status 503 when the database does not answer
    """
    response.headers["Cache-Control"] = "no-store"
    try:
        db.execute(text("SELECT 1"))
    except Exception as error:
        cause = (str(error).splitlines() or [type(error).__name__])[0]
        logger.error("The database does not answer the health check: %s", cause)
        response.status_code = 503
        return HealthResponse(
            status="failed",
            app=TOOL,
            version=get_version(),
            reason="database_unavailable",
        )
    return HealthResponse(status="ok", app=TOOL, version=get_version())
